import hashlib
import json
import tomllib
import zipfile

from check_frame_keys import check
from package import build


def test_frame_keys():
    check()


def test_archive_and_update_metadata(tmp_path):
    archive = build(tmp_path)
    (entry,) = json.loads((tmp_path / "latest-0.4.77.json").read_text(encoding="utf-8"))
    assert entry["sha256"] == hashlib.sha256(archive.read_bytes()).hexdigest()
    with zipfile.ZipFile(archive) as bundle:
        assert bundle.testzip() is None
        names = set(bundle.namelist())
        assert not any(name.startswith(("tests/", "web/", ".git/")) for name in names)
        manifest = tomllib.loads(bundle.read("hanafubuki-extension.toml").decode())
        assert manifest["engines"]["hanafubuki"] == ">=0.4.77, <0.5"
        assert manifest["update"]["url"].endswith("/latest-0.4.77.json")
        assert not (tmp_path / "latest.json").exists()
        assert manifest["backend"]["useBundledSdk"]
        assert b"hanafubuki-extension" not in bundle.read("requirements.txt")
        assert entry["version"] == manifest["version"]
        assert entry["download_url"].endswith(f"/v{entry['version']}/{archive.name}")
        assert {
            manifest["backend"]["python"],
            manifest["backend"]["requirements"],
            "launcher/launch.py",
            "launcher/web.py",
            "launcher/verify.py",
            "types/kohaku-terrarium.toml",
            manifest["contributes"]["settings"],
            "images/preview.png",
            "locales/en.json",
            "locales/zh.json",
            "ui/versions/index.js",
            "ui/versions/index.css",
        } <= names
        for ui in manifest["contributes"]["ui"]:
            assert (ui.get("entry") or ui["source"]) in names
