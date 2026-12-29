"""Shared PyPI catalogue for the wizard, version page and update checks."""

import json
import time
from pathlib import Path
from threading import Lock

from hanafubuki_extension import REQUEST_FAILED, RpcError
from packaging.specifiers import InvalidSpecifier, SpecifierSet
from packaging.version import InvalidVersion, Version

URL = "https://pypi.org/pypi/kohakuterrarium/json"
MINIMUM = Version("3.0.0rc1")


def compatible(file):
    if file.get("yanked") or file.get("packagetype") not in {"bdist_wheel", "sdist"}:
        return False
    try:
        return SpecifierSet(file.get("requires_python") or "").contains("3.12")
    except InvalidSpecifier:
        return False


def releases(payload):
    rows = []
    for name, files in payload["releases"].items():
        try:
            version = Version(name)
        except InvalidVersion:
            continue
        usable = version >= MINIMUM and any(compatible(file) for file in files)
        rows.append((version, name, usable))
    return sorted(rows, reverse=True)


class Catalog:
    def __init__(self):
        self.lock = Lock()
        self.rows = []
        self.expires = 0

    def read(self, host, refresh=False):
        with self.lock:
            if refresh or time.monotonic() >= self.expires:
                # The generic version API drops per-file yanked and requires_python fields.
                target = Path(host.call("storage.path")["path"]) / "releases.json"
                host.call("download.fetch", {"url": URL, "destination": str(target)})
                try:
                    self.rows = releases(json.loads(target.read_text(encoding="utf-8")))
                except (OSError, ValueError, KeyError, TypeError) as error:
                    raise RpcError(REQUEST_FAILED, f"PyPI: {error}") from error
                self.expires = time.monotonic() + 300
            return self.rows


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
                "kind": "run",
                "command": ["python", "-m", "pip", "install", "--upgrade", "-r", "requirements.txt"],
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
