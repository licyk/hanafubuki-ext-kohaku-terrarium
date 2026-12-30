"""Shared PyPI catalogue for the wizard, version page and update checks."""

import json
import time
from pathlib import Path
from threading import Lock

from hanafubuki_extension import REQUEST_FAILED, RpcError
from packaging.version import InvalidVersion, Version
from sd_webui_all_in_one.base_manager.version_manager import parse_pypi_versions

URL = "https://pypi.org/pypi/kohakuterrarium/json"
MINIMUM = Version("3.0.0rc1")


def releases(payload, python):
    rows = []
    for item in parse_pypi_versions(payload, python_version=python):
        try:
            version = Version(item.version)
        except InvalidVersion:
            continue
        rows.append((version, item.version, version >= MINIMUM and item.selectable))
    return rows


class Catalog:
    def __init__(self):
        self.lock = Lock()
        self.payload = None
        self.expires = 0

    def read(self, host, python, refresh=False):
        if python == "—":
            raise RpcError(REQUEST_FAILED, "Unable to determine the instance Python version")
        previous = self.payload
        with self.lock:
            if (refresh and self.payload is previous) or time.monotonic() >= self.expires:
                target = Path(host.call("storage.path")["path"]) / "releases.json"
                host.call("download.fetch", {"url": URL, "destination": str(target)})
                try:
                    payload = json.loads(target.read_text(encoding="utf-8"))
                    rows = releases(payload, python)
                except (OSError, ValueError, KeyError, TypeError) as error:
                    raise RpcError(REQUEST_FAILED, f"PyPI: {error}") from error
                self.payload = payload
                self.expires = time.monotonic() + 300
                return rows
            return releases(self.payload, python)


def latest(rows):
    return next((name for version, name, usable in rows if usable and not version.is_prerelease), None)


def report(rows, current):
    stable = latest(rows)
    return {
        "current": current,
        "latest": stable,
        "hasUpdate": bool(current and stable and Version(stable) > Version(current)),
        "notes": None,
    }


def plan(rows, selected, current, kind, prepare, text):
    if kind == "update" and (not selected or selected == current):
        if not report(rows, current)["hasUpdate"]:
            raise RpcError(REQUEST_FAILED, text["current"] if current else text["unavailable"])
        selected = ""
    target = selected or latest(rows)
    if not target:
        raise RpcError(REQUEST_FAILED, text["unavailable"])
    if not any(name == target and usable for _, name, usable in rows):
        raise RpcError(REQUEST_FAILED, text["unsupported"])
    steps = [{"kind": "python-env"}] if prepare else []
    # The host creates core on the first write. Keep the requested pin separate from installed metadata.
    steps.append(
        {
            "kind": "write-file",
            "path": "{component.core}/requirements.txt",
            "content": f"kohakuterrarium=={target}\n",
        }
    )
    steps.extend(
        [
            {
                "kind": "python-script",
                "entry": "launcher/install.py",
                "args": ["install", "{component.core}/requirements.txt"],
                "cwd": "{component.core}",
            },
            {
                "kind": "run",
                "command": ["python", "{extension.root}/launcher/verify.py", target],
                "cwd": "{component.core}",
            },
        ]
    )
    return steps
