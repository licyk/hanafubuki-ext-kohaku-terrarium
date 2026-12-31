import json
import locale
import subprocess
import sys
from functools import lru_cache
from importlib.metadata import distributions
from pathlib import Path

from hanafubuki_sdk import HostClient
from packaging.version import InvalidVersion, Version
from releases import MINIMUM, Catalog, plan, report
from transport import INVALID_PARAMS, REQUEST_FAILED, RpcError


@lru_cache(maxsize=2)
def strings(locale):
    folder = Path(__file__).resolve().parents[1] / "locales"
    return json.loads((folder / f"{locale}.json").read_text(encoding="utf-8"))


def messages(host):
    language = host.host_info().get("preferences", {}).get("locale", "auto")
    if language == "auto":
        language = locale.getlocale()[0] or ""
    return strings("zh" if language.lower().startswith(("zh", "chinese")) else "en")


def instance_for(host, instance_id):
    snapshot = host.instances_get(instance_id)
    if snapshot.get("install", {}).get("type") != TYPE_ID:
        raise RpcError(REQUEST_FAILED, "KohakuTerrarium instance unavailable")
    instance = snapshot["instance"]
    return {
        "id": instance["id"],
        "path": snapshot["installDir"],
        "components": instance["componentPaths"],
        "running": snapshot.get("reinstallAction", {}).get("state") != "available",
    }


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


def missing_dependencies(instance):
    import sd_webui_all_in_one

    library = Path(sd_webui_all_in_one.__file__).resolve().parent.parent
    probe = (
        "import json,sys;sys.path.insert(0,sys.argv[1]);"
        "from sd_webui_all_in_one.package_analyzer import get_missing_package_metadata_dependencies;"
        "print(json.dumps(get_missing_package_metadata_dependencies('kohakuterrarium')))"
    )
    result = subprocess.run(
        [python_root(instance) / PYTHON, "-I", "-c", probe, library],
        check=True,
        capture_output=True,
        timeout=20,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return json.loads(result.stdout)


def recorded_version(instance):
    pin = Path(instance["components"]["core"]["path"]) / "requirements.txt"
    if not pin.is_file():
        return None
    name, _, version = pin.read_text(encoding="utf-8").strip().partition("==")
    if name.lower() == "kohakuterrarium":
        try:
            return str(Version(version))
        except InvalidVersion:
            return None


TYPE_ID = "io.github.licyk.kohaku-terrarium:kohaku-terrarium"


class Backend:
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
        rows = self.catalog.read(host, values["pythonVersion"], refresh=refresh)
        return [{"value": name, "label": name, "disabled": False} for _, name, usable in rows if usable]

    def install_plan(self, host, type_id, kind, values, instance, *, recreate_components=None):
        prepare = (
            kind == "install"
            or "python" in (recreate_components or [])
            or not (python_root(instance) / PYTHON).is_file()
        )
        python = values["pythonVersion"] if prepare else python_version(instance)
        if python == "—":
            python = values["pythonVersion"]
        return plan(
            self.catalog.read(host, python, refresh=True),
            values.get("version"),
            installed(instance),
            kind,
            prepare,
            messages(host),
        )

    def launch_check(self, host, type_id, check, values, launch_values, instance):
        current = installed(instance)
        if check == "package":
            if current:
                return None
            target = recorded_version(instance)
            missing = []
        elif check == "dependencies":
            try:
                missing = missing_dependencies(instance)
            except subprocess.TimeoutExpired:
                text = messages(host)["checks"]
                return {
                    "title": text["timeout"],
                    "message": text["timeoutHelp"],
                    "choices": [{"action": "retry", "label": text["retry"]}],
                }
            if not missing:
                return None
            target = current
        else:
            raise RpcError(INVALID_PARAMS, "Unknown launch check")
        text = messages(host)["checks"]
        choices = [{"action": "retry", "label": text["retry"]}]
        message = text["restore"]
        if target:
            message = text["complete" if missing else "install"].format(target)
            if missing:
                message += "\n" + "\n".join(missing)
            choices.insert(
                0,
                {
                    "action": "repair",
                    "label": text["repair" if missing else "package"],
                    "step": {
                        "kind": "python-script",
                        "entry": "launcher/install.py",
                        "args": ["repair-package" if check == "package" else "repair-dependencies", target],
                        "cwd": "{component.core}",
                    },
                },
            )
        return {
            "title": text["dependencies" if missing else "missing"],
            "message": message,
            "choices": choices,
        }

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
        return report(self.catalog.read(host, python_version(instance)), installed(instance))

    def frame_call(self, host, frame, method, params, context):
        if frame != "versions" or method not in ("status", "versions"):
            raise RpcError(INVALID_PARAMS, "Unknown version request")
        instance = instance_for(host, context["instanceId"])
        current = installed(instance)
        if method == "status":
            return {"installed": current, "running": instance["running"]}
        rows = self.catalog.read(
            host, python_version(instance), isinstance(params, dict) and params.get("refresh") is True
        )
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
        text = messages(host)
        isolated = host.get_settings().get("useInstanceHome", True) is not False
        home = Path(instance["path"]) / "kt-home"
        return {
            "rows": [
                {"label": "KohakuTerrarium", "value": installed(instance) or "—"},
                {"label": "Python", "value": python_version(instance)},
                {"label": text["home"], "value": str(home) if isolated else text["inheritedHome"]},
                {
                    "label": text["sessionHome"],
                    "value": str(home / "sessions") if isolated else text["inheritedHome"],
                },
            ]
        }


if __name__ == "__main__":
    from transport import ProviderApp

    ProviderApp(HostClient.from_env(), Backend(), TYPE_ID).run()
