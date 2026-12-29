import json
from functools import lru_cache
from importlib.metadata import distributions
from pathlib import Path

from hanafubuki_extension import INVALID_PARAMS, REQUEST_FAILED, Handler, RpcError, run_guest


@lru_cache(maxsize=2)
def strings(locale):
    folder = Path(__file__).resolve().parents[1] / "locales"
    return json.loads((folder / f"{locale}.json").read_text(encoding="utf-8"))


def messages(host):
    return strings("zh" if host.call("host.info").get("locale", "").startswith("zh") else "en")


def instance_for(host, instance_id):
    for instance in host.call("instances.ofType", {})["instances"]:
        if instance["id"] == instance_id:
            return instance
    raise RpcError(REQUEST_FAILED, "KohakuTerrarium instance unavailable")


def python_root(instance):
    return Path(instance["components"]["python"]["path"])


def python_version(instance):
    for record in (python_root(instance) / "conda-meta").glob("python-[0-9]*.json"):
        return record.name.split("-")[1]
    return "—"


def installed(instance):
    root = python_root(instance)
    sites = [root / "Lib/site-packages", *root.glob("lib/python*/site-packages")]
    return next((d.version for d in distributions(name="kohakuterrarium", path=sites)), None)


class Backend(Handler):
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
