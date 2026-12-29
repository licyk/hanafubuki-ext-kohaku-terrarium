import json
import locale
import subprocess
import sys
from functools import lru_cache
from importlib.metadata import distributions
from pathlib import Path

from hanafubuki_extension import INVALID_PARAMS, REQUEST_FAILED, Handler, RpcError, run_guest
from packaging.version import InvalidVersion, Version
from releases import MINIMUM, Catalog, latest, plan, report


@lru_cache(maxsize=2)
def strings(locale):
    folder = Path(__file__).resolve().parents[1] / "locales"
    return json.loads((folder / f"{locale}.json").read_text(encoding="utf-8"))


def messages(host):
    language = host.call("host.info").get("locale", "auto")
    if language == "auto":
        language = locale.getlocale()[0] or ""
    return strings("zh" if language.lower().startswith(("zh", "chinese")) else "en")


def instance_for(host, instance_id):
    for instance in host.call("instances.ofType", {})["instances"]:
        if instance["id"] == instance_id:
            return instance
    raise RpcError(REQUEST_FAILED, "KohakuTerrarium instance unavailable")


def python_root(instance):
    return Path(instance["components"]["python"]["path"])


PYTHON = "python.exe" if sys.platform == "win32" else "bin/python"


def python_version(instance):
    try:
        result = subprocess.run(
            [python_root(instance) / PYTHON, "--version"],
            check=True,
            text=True,
            capture_output=True,
            timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return result.stdout.strip().removeprefix("Python ")
    except (OSError, subprocess.SubprocessError):
        return "—"


def installed(instance):
    root = python_root(instance)
    sites = [root / "Lib/site-packages", *root.glob("lib/python*/site-packages")]
    return next((d.version for d in distributions(name="kohakuterrarium", path=sites)), None)


class Backend(Handler):
    def __init__(self):
        self.catalog = Catalog()

    def validate_spec(self, host, type_id, values, instance=None):
        value = values.get("version")
        if value:
            try:
                if Version(value) >= MINIMUM:
                    return {}
            except InvalidVersion:
                pass
            return {"version": messages(host)["unsupported"]}
        return {}

    def install_options(self, host, type_id, source, values, instance, refresh):
        if source != "kohakuVersions":
            raise RpcError(INVALID_PARAMS, "Unknown version source")
        rows = self.catalog.read(host, refresh)
        text = messages(host)
        stable = latest(rows)
        return [
            {
                "value": "",
                "label": f"{text['latest']} · {stable}" if stable else text["unavailable"],
                "disabled": not stable,
            }
        ] + [{"value": name, "label": name, "disabled": not usable} for _, name, usable in rows]

    def install_plan(self, host, type_id, kind, values, instance, *, recreate_components=None):
        prepare = (
            kind == "install"
            or "python" in (recreate_components or [])
            or not (python_root(instance) / PYTHON).is_file()
        )
        return plan(
            self.catalog.read(host), values.get("version"), installed(instance), kind, prepare, messages(host)
        )

    def launch_plan(self, host, type_id, role, port, values, instance, *, launch_values=None):
        if role != "web":
            raise RpcError(INVALID_PARAMS, "Unknown server role")
        return {
            "argv": [
                "{host.python}",
                "{extension.root}/launcher/launch.py",
                "{component.python}/" + PYTHON,
                "{component.core}",
                "{port}",
            ],
            "env": {},
        }

    def check_update(self, host, type_id, values, instance):
        return report(self.catalog.read(host), installed(instance))

    def frame_call(self, host, frame, method, params, context):
        if frame != "versions" or method not in ("status", "versions"):
            raise RpcError(INVALID_PARAMS, "Unknown version request")
        instance = instance_for(host, context["instanceId"])
        current = installed(instance)
        if method == "status":
            return {"installed": current, "running": instance["running"]}
        rows = self.catalog.read(host, isinstance(params, dict) and params.get("refresh") is True)
        text = messages(host)
        return {
            **report(rows, current),
            "rows": [
                {
                    "version": name,
                    "preview": version.is_prerelease,
                    "disabled": "" if usable else text["unsupported"],
                }
                for version, name, usable in rows
            ],
        }

    def panel_query(self, host, panel, block, context):
        if (panel, block) != ("overview", "runtime"):
            raise RpcError(INVALID_PARAMS, "Unknown overview block")
        instance = instance_for(host, context["instanceId"])
        return {
            "rows": [
                {"label": "KohakuTerrarium", "value": installed(instance) or "—"},
                {"label": "Python", "value": python_version(instance)},
                {"label": messages(host)["home"], "value": str(Path(instance["path"]) / "kt-home")},
            ]
        }


if __name__ == "__main__":
    run_guest(Backend())
