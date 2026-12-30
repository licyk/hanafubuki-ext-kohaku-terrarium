"""Choose the business package source and isolate tools inside one managed task."""

import configparser
import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

POLICY = "HANAFUBUKI_INSTANCE_PYTHON_POLICY"


def read_policy():
    value = json.loads(os.environ[POLICY])
    mirrors = value["mirrors"]
    tools = value["environmentTools"]
    if not all(
        isinstance(item, bool)
        for item in (mirrors["automatic"], mirrors["pypi"]["enabled"], tools["enableUv"])
    ):
        raise ValueError("Invalid host Python package preferences")
    return mirrors, tools


@contextmanager
def isolated_packages():
    """Only the script's process and children see its temporary configuration."""
    mirrors, tools = read_policy()
    previous = os.environ.copy()
    try:
        # Inherited tool options can redirect the installation or override the
        # user's source. The desktop's own cache, TLS and proxy remain usable.
        for key in list(os.environ):
            if key.upper().startswith(("PIP_", "UV_")):
                os.environ.pop(key)
        os.environ["SD_WEBUI_ALL_IN_ONE_LOGGER_LEVEL"] = "20"
        os.environ["SD_WEBUI_ALL_IN_ONE_EXTRA_PYPI_MIRROR"] = "false"
        from sd_webui_all_in_one.base_manager.base.mirrors import resolve_auto_mirror_settings
        from sd_webui_all_in_one.env_manager import (
            generate_cache_path_env_vars,
            generate_config_file_env_vars,
        )
        from sd_webui_all_in_one.instance_packages import InstancePackages

        with TemporaryDirectory(prefix="kt-packages-") as directory:
            paths = generate_config_file_env_vars(Path(directory))
            pip_config = Path(paths["PIP_CONFIG_FILE"])
            uv_config = Path(paths["UV_CONFIG_FILE"])
            # A custom pip.ini alone is loaded on top of global/site files.
            # Read our own temporary configuration here and use the null device
            # for pip itself, disabling all external configuration files.
            parser = configparser.ConfigParser(interpolation=None)
            parser["global"] = {
                "disable-pip-version-check": "1",
                "no-input": "1",
                "prefer-binary": "1",
                "timeout": "30",
                "retries": "5",
            }
            with pip_config.open("w", encoding="utf-8") as file:
                parser.write(file)
            selected = configparser.ConfigParser(interpolation=None)
            selected.read(pip_config, encoding="utf-8")
            os.environ.update(
                {"PIP_" + key.upper().replace("-", "_"): value for key, value in selected["global"].items()}
            )
            os.environ["PIP_CONFIG_FILE"] = os.devnull
            uv_config.write_text('[pip]\nindex-strategy = "unsafe-best-match"\n', encoding="utf-8")
            os.environ["UV_CONFIG_FILE"] = str(uv_config)
            os.environ["UV_PYTHON"] = sys.executable
            os.environ["UV_HTTP_TIMEOUT"] = "30"
            os.environ["UV_NO_PROGRESS"] = "1"
            cache = previous.get("SD_WEBUI_ALL_IN_ONE_CACHE_PATH")
            if cache:
                cache_env = generate_cache_path_env_vars(Path(cache))
                for key in ("PIP_CACHE_DIR", "UV_CACHE_DIR"):
                    os.environ[key] = cache_env[key]
            if "PIP_CERT" in previous:
                os.environ["PIP_CERT"] = previous["PIP_CERT"]
            if "UV_NATIVE_TLS" in previous:
                os.environ["UV_NATIVE_TLS"] = previous["UV_NATIVE_TLS"]
            selected_mirrors = resolve_auto_mirror_settings(
                auto_mirror=mirrors["automatic"], use_pypi_mirror=mirrors["pypi"]["enabled"]
            )
            # AIO's own pip/uv bootstrap still chooses its automatic mirror
            # independently; only the business package policy is fixed here.
            yield InstancePackages(tools["enableUv"], selected_mirrors["use_pypi_mirror"])
    finally:
        os.environ.clear()
        os.environ.update(previous)
