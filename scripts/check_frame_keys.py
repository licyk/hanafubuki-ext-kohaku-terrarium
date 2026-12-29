"""Check the keys used by the Vue frame and its manager."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check():
    used = set()
    for path in (ROOT / "web/src").rglob("*"):
        if path.suffix in {".ts", ".vue"}:
            used.update(re.findall(r"""\bt\(\s*["'](\w+)["']""", path.read_text(encoding="utf-8")))
    for locale in ("en", "zh"):
        data = json.loads((ROOT / "locales" / f"{locale}.json").read_text(encoding="utf-8"))
        difference = used ^ data["frame"].keys()
        if difference:
            raise ValueError(f"{locale}: inconsistent frame keys {sorted(difference)}")


if __name__ == "__main__":
    check()
