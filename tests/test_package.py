import hashlib
import json
import zipfile
from pathlib import Path

from jsonschema import validate
from package import build


def test_official_schema():
    root = Path(__file__).parents[1]
    schema = json.loads(
        (root / "web/node_modules/@hanafubuki/extension-sdk/schemas/extension.schema.json").read_text(
            encoding="utf-8"
        )
    )
    validate(json.loads((root / "extension.json").read_text(encoding="utf-8")), schema)


def test_archive_and_update_metadata(tmp_path):
    archive = build(tmp_path)
    (entry,) = json.loads((tmp_path / "latest.json").read_text(encoding="utf-8"))
    assert entry["sha256"] == hashlib.sha256(archive.read_bytes()).hexdigest()
    with zipfile.ZipFile(archive) as bundle:
        assert bundle.testzip() is None
        names = set(bundle.namelist())
        assert not any(name.startswith(("tests/", "web/", ".git/")) for name in names)
        manifest = json.loads(bundle.read("extension.json").decode())
        assert manifest["engines"]["hanafubuki"] == ">=0.5.0"
        assert manifest["update"]["url"].endswith("/latest.json")
        assert not (tmp_path / "latest-0.4.77.json").exists()
        assert manifest["backend"]["sdWebuiAllInOne"]
        assert b"hanafubuki-extension==0.5.0" in bundle.read("requirements.txt")
        assert entry["version"] == manifest["version"]
        assert entry["download_url"].endswith(f"/v{entry['version']}/{archive.name}")
        assert {
            manifest["backend"]["entry"],
            manifest["backend"]["requirements"],
            "launcher/launch.py",
            "launcher/web.py",
            "launcher/verify.py",
            "backend/descriptor.json",
            "images/preview.png",
            "locales/en.json",
            "locales/zh.json",
            "dist/index.js",
            "dist/style.css",
        } <= names
        assert not any(
            name.startswith(("ui/", "schemas/", "types/")) or name.endswith((".zip", ".map", ".pyc"))
            for name in names
        )
