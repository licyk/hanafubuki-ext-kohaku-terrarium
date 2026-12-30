import pytest
from hanafubuki_extension import RpcError
from main import installed, strings
from releases import latest, plan, releases, report


@pytest.fixture
def rows():
    file = {"packagetype": "bdist_wheel"}
    return releases(
        {
            "releases": {
                "3.2": [dict(file, requires_python=">=3.13")],
                "3.1": [dict(file, yanked=True)],
                "3.0.2.dev1": [file],
                "3.0.0": [file],
                "3.0.0rc1": [file],
                "2.2.7": [file],
                "invalid": [file],
                "3.3": [],
            }
        },
        "3.12",
    )


def test_update_and_downgrade(rows):
    assert latest(rows) == "3.0.0"
    assert report(rows, "3.0.0rc1")["hasUpdate"]
    assert not report(rows, "3.0.2.dev1")["hasUpdate"]
    for selected in ("", "3.0.0rc1"):
        steps = plan(rows, selected, "3.0.0rc1", "update", False, strings("en"))
        assert steps[0]["content"] == "kohakuterrarium==3.0.0\n"
    switch = plan(rows, "3.0.0rc1", "3.0.0", "update", False, strings("en"))
    assert switch[-1]["command"][-1] == "3.0.0rc1"
    assert all(step["kind"] != "python-env" for step in switch)


def test_install_and_rejection(rows):
    steps = plan(rows, "", None, "install", True, strings("en"))
    assert [s["kind"] for s in steps] == ["python-env", "write-file", "python-script", "run"]
    assert steps[2]["entry"] == "launcher/install.py"
    assert steps[2]["args"] == ["install", "{component.core}/requirements.txt"]
    for selection in ("2.2.7", "3.1", "3.2", "3.3", "missing"):
        with pytest.raises(RpcError):
            plan(rows, selection, None, "install", True, strings("zh"))


def test_scoped_metadata(tmp_path):
    instance = {"components": {"python": {"path": str(tmp_path)}}}
    assert installed(instance) is None
    dist = tmp_path / "Lib/site-packages/kohakuterrarium-3.0.0.dist-info"
    dist.mkdir(parents=True)
    (dist / "METADATA").write_text("Name: KohakuTerrarium\nVersion: 3.0.0\n")
    assert installed(instance) == "3.0.0"


def test_reinstall_reuses_python_unless_selected(tmp_path):
    from main import PYTHON, Backend
    from releases import MINIMUM

    class Host:
        def call(self, method):
            assert method == "host.info"
            return {"locale": "en"}

    backend = Backend()
    backend.catalog.read = lambda host, python, refresh: [(MINIMUM, str(MINIMUM), True)]
    executable = tmp_path / PYTHON
    executable.parent.mkdir(exist_ok=True)
    executable.touch()
    instance = {"components": {"python": {"path": str(tmp_path)}}}
    for components in ([], ["core"], ["python"]):
        steps = backend.install_plan(
            Host(),
            "kt",
            "reinstall",
            {"version": str(MINIMUM), "pythonVersion": "3.12"},
            instance,
            recreate_components=components,
        )
        assert (steps[0]["kind"] == "python-env") == ("python" in components)


def test_update_never_auto_downgrades(rows):
    with pytest.raises(RpcError):
        plan(rows, "", "3.0.2.dev1", "update", False, strings("en"))


def test_install_versions_have_one_static_latest_and_use_target_python(tmp_path):
    import json
    import tomllib
    from pathlib import Path

    from main import Backend

    downloads = []

    class Host:
        def call(self, method, params=None):
            if method == "storage.path":
                return {"path": str(tmp_path)}
            assert method == "download.fetch"
            downloads.append(params["url"])
            wheel = {"packagetype": "bdist_wheel"}
            payload = {"releases": {"3.0": [wheel], "3.1": [dict(wheel, requires_python=">=3.13")]}}
            Path(params["destination"]).write_text(json.dumps(payload), encoding="utf-8")

    root = Path(__file__).parents[1]
    descriptor = tomllib.loads((root / "types/kohaku-terrarium.toml").read_text(encoding="utf-8"))
    field = descriptor["install"]["parameters"][0]
    assert field["options"] == [
        {"value": "", "label": {"key": "ext.io.github.licyk.kohaku-terrarium.latest"}}
    ]
    assert strings("zh")["latest"] == "最新"
    backend = Backend()
    for python, expected in [("3.12", ["3.0"]), ("3.13", ["3.1", "3.0"])]:
        options = backend.install_options(
            Host(), "kt", field["optionsSource"], {"pythonVersion": python}, None, False
        )
        assert [row["value"] for row in options] == expected
    assert len(downloads) == 1
    backend.install_options(Host(), "kt", field["optionsSource"], {"pythonVersion": "3.12"}, None, True)
    assert len(downloads) == 2
    with pytest.raises(RpcError):
        backend.catalog.read(Host(), "—")
