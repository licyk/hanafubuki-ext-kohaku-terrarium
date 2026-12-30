import subprocess

from main import Backend


class Host:
    def call(self, method):
        assert method == "host.info"
        return {"locale": "zh"}


def test_package_repair_uses_recorded_pin_only(tmp_path):
    instance = {"components": {key: {"path": str(tmp_path)} for key in ("python", "core")}}
    backend = Backend()

    def check():
        return backend.launch_check(Host(), "kt", "package", {}, {}, instance)

    assert [c["action"] for c in check()["choices"]] == ["retry"]
    pin = tmp_path / "requirements.txt"
    pin.write_text("kohakuterrarium==3.0.2\nother")
    assert [c["action"] for c in check()["choices"]] == ["retry"]
    pin.write_text("kohakuterrarium==3.0.2\n")
    repair, retry = check()["choices"]
    assert repair["step"]["kind"] == "python-script"
    assert repair["step"]["entry"] == "launcher/install.py"
    assert repair["step"]["args"] == ["repair-package", "3.0.2"]
    assert retry["action"] == "retry"
    dist = tmp_path / "Lib/site-packages/kohakuterrarium-3.0.1.dist-info"
    dist.mkdir(parents=True)
    (dist / "METADATA").write_text("Name: KohakuTerrarium\nVersion: 3.0.1\n")
    assert check() is None


def test_dependencies_preserve_installed_version(tmp_path, monkeypatch):
    instance = {"components": {"python": {"path": str(tmp_path)}}}
    dist = tmp_path / "Lib/site-packages/kohakuterrarium-3.0.1.dist-info"
    dist.mkdir(parents=True)
    (dist / "METADATA").write_text("Name: KohakuTerrarium\nVersion: 3.0.1\n")
    pending = ["textual>=1"]
    monkeypatch.setattr("main.missing_dependencies", lambda instance: pending)
    backend = Backend()

    def check():
        return backend.launch_check(Host(), "kt", "dependencies", {}, {}, instance)

    issue = check()
    assert pending[0] in issue["message"]
    repair = issue["choices"][0]["step"]
    assert repair["kind"] == "python-script"
    assert repair["entry"] == "launcher/install.py"
    assert repair["args"] == ["repair-dependencies", "3.0.1"]
    pending.clear()
    assert check() is None


def test_probe_timeout_only_allows_retry(monkeypatch, tmp_path):
    def timeout(instance):
        raise subprocess.TimeoutExpired("probe", 20)

    monkeypatch.setattr("main.missing_dependencies", timeout)
    instance = {"components": {"python": {"path": str(tmp_path)}}}
    issue = Backend().launch_check(Host(), "kt", "dependencies", {}, {}, instance)
    assert [choice["action"] for choice in issue["choices"]] == ["retry"]
