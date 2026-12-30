import json
import os
from contextlib import contextmanager
from pathlib import Path

from package_environment import POLICY, isolated_packages


def test_task_policy_isolates_package_configuration_and_restores_environment(monkeypatch, tmp_path):
    import sd_webui_all_in_one.base_manager.base.mirrors as mirror_module

    choices = []

    def resolve(**values):
        choices.append(values)
        return {"use_pypi_mirror": values["use_pypi_mirror"]}

    monkeypatch.setattr(mirror_module, "resolve_auto_mirror_settings", resolve)
    monkeypatch.setenv(
        POLICY,
        json.dumps(
            {
                "mirrors": {"automatic": False, "pypi": {"enabled": False}},
                "environmentTools": {"enableUv": True},
            }
        ),
    )
    monkeypatch.setenv("PIP_TARGET", str(tmp_path / "outside"))
    monkeypatch.setenv("PIP_EXTRA_INDEX_URL", "https://example.invalid")
    monkeypatch.setenv("UV_CONFIG_FILE", str(tmp_path / "outside.toml"))
    monkeypatch.setenv("UV_INDEX_URL", "https://example.invalid")
    monkeypatch.setenv("UV_NO_CONFIG", "1")
    with isolated_packages() as packages:
        assert packages.use_uv and not packages.use_pypi_mirror
        assert os.environ["PIP_CONFIG_FILE"] == os.devnull
        assert "PIP_TARGET" not in os.environ and "PIP_EXTRA_INDEX_URL" not in os.environ
        assert "UV_INDEX_URL" not in os.environ and "UV_NO_CONFIG" not in os.environ
        uv = Path(os.environ["UV_CONFIG_FILE"])
        pip = uv.with_name("pip.ini")
        assert uv.is_file() and pip.is_file()
        assert "unsafe-best-match" in uv.read_text(encoding="utf-8")
    assert choices == [{"auto_mirror": False, "use_pypi_mirror": False}]
    assert not uv.exists() and not pip.exists()
    assert os.environ["PIP_TARGET"] == str(tmp_path / "outside")
    assert os.environ["UV_NO_CONFIG"] == "1"


def test_repair_uses_pinned_package_and_checks_only_after_dependency_repair(monkeypatch):
    from types import SimpleNamespace

    from install import execute

    actions = []

    class Packages:
        def install(self, *args, **kwargs):
            actions.append((args, kwargs))

        def metadata(self, name):
            return SimpleNamespace(version="3.0.2")

        def check(self, name):
            actions.append(name)

    @contextmanager
    def environment():
        yield Packages()

    monkeypatch.setattr("install.isolated_packages", environment)
    execute("repair-package", "3.0.2")
    execute("repair-dependencies", "3.0.2")
    assert actions == [
        (("kohakuterrarium==3.0.2",), {"no_deps": True}),
        (("kohakuterrarium==3.0.2",), {"no_deps": False}),
        "kohakuterrarium",
    ]


def test_real_pip_loads_no_external_configuration(monkeypatch, tmp_path):
    import subprocess
    import sys

    home = tmp_path / "home"
    for folder in (home / ".pip", home / ".config" / "pip", home / "pip"):
        folder.mkdir(parents=True, exist_ok=True)
        for name in ("pip.conf", "pip.ini"):
            (folder / name).write_text(
                "[global]\\nindex-url = https://example.invalid/simple\\ntarget = forbidden\\n".replace(
                    "\\n", "\n"
                ),
                encoding="utf-8",
            )
    for name in ("HOME", "USERPROFILE", "APPDATA", "XDG_CONFIG_HOME"):
        monkeypatch.setenv(name, str(home))
    monkeypatch.setenv("PIP_INDEX_URL", "https://example.invalid/simple")
    monkeypatch.setenv("PIP_TARGET", "forbidden")
    monkeypatch.setenv(
        POLICY,
        json.dumps(
            {
                "mirrors": {"automatic": False, "pypi": {"enabled": False}},
                "environmentTools": {"enableUv": False},
            }
        ),
    )
    with isolated_packages():
        result = subprocess.run(
            [sys.executable, "-m", "pip", "config", "list"],
            check=True,
            capture_output=True,
            text=True,
        )
        assert "example.invalid" not in result.stdout
        assert "forbidden" not in result.stdout


def test_tool_updater_mirror_does_not_replace_business_package_policy(monkeypatch, tmp_path):
    from sd_webui_all_in_one import pkg_manager, updater

    tool_calls = []
    package_calls = []
    monkeypatch.setattr(updater, "get_package_version_from_library", lambda _name: "0.0.1")
    monkeypatch.setattr(
        updater,
        "get_auto_pypi_mirror_config",
        lambda env: {**env, "PIP_INDEX_URL": "https://auto-tool.example/simple"},
    )
    monkeypatch.setattr(
        updater,
        "run_cmd",
        lambda command, custom_env=None, **_kwargs: tool_calls.append(
            (command, custom_env.get("PIP_INDEX_URL"))
        ),
    )
    monkeypatch.setattr(
        pkg_manager,
        "run_cmd",
        lambda command, custom_env=None, **_kwargs: package_calls.append(
            (command, custom_env.get("PIP_INDEX_URL"))
        ),
    )
    monkeypatch.setattr(pkg_manager.shutil, "which", lambda _name: None)
    constraints = tmp_path / "constraints.txt"
    constraints.write_text("demo==1\\n".replace("\\n", "\n"), encoding="utf-8")

    for use_uv in (False, True):
        monkeypatch.setenv(
            POLICY,
            json.dumps(
                {
                    "mirrors": {"automatic": False, "pypi": {"enabled": False}},
                    "environmentTools": {"enableUv": use_uv},
                }
            ),
        )
        with isolated_packages() as packages:
            packages.install("demo==1", no_deps=True, upgrade=True, constraints=constraints)

    assert len(tool_calls) == 3  # pip twice; uv once
    assert {index for _, index in tool_calls} == {"https://auto-tool.example/simple"}
    assert len(package_calls) == 2
    for command, index in package_calls:
        assert index != "https://auto-tool.example/simple"
        assert "--no-deps" in command and "--upgrade" in command
        assert "--constraint" in command and str(constraints) in command
