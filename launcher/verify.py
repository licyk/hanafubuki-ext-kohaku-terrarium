"""Post-install probe, executed by the instance interpreter."""

import inspect
import sys
from importlib.metadata import version

from kohakuterrarium.serving.web import WEB_DIST_DIR, run_web_server
from packaging.version import Version

if __name__ == "__main__":
    actual = version("KohakuTerrarium")
    if Version(actual) != Version(sys.argv[1]):
        sys.exit(f"Expected {sys.argv[1]}, found {actual}")
    if "terminal" not in inspect.signature(run_web_server).parameters:
        sys.exit("Missing Web listening callback")
    if not (WEB_DIST_DIR / "index.html").is_file():
        sys.exit("Missing KohakuTerrarium Web UI")
    print(f"KohakuTerrarium {actual} Web UI installed")
