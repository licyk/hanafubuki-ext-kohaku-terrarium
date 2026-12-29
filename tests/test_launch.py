from threading import Event

from launch import environment, publish

from web import WebTerminal


def test_broker_keeps_full_address(tmp_path):
    url = "http://127.0.0.1:8137/path?q=1#view"
    channel = tmp_path / "url"
    WebTerminal(channel).listening(url, [])
    events = []

    class Client:
        def emit_event(self, name, data):
            events.append((name, data))
            return True

    publish(channel, Client(), Event())
    assert events == [("browser.open", {"url": url})]


def test_child_environment(monkeypatch):
    monkeypatch.setenv("SD_WEBUI_ALL_IN_ONE_RUNTIME_TOKEN", "test")
    monkeypatch.setenv("PYTHONPATH", "host")
    monkeypatch.setenv("KT_CONFIG_DIR", "per-instance")
    child = environment()
    assert "PYTHONPATH" not in child
    assert "SD_WEBUI_ALL_IN_ONE_RUNTIME_TOKEN" not in child
    assert child["KT_CONFIG_DIR"] == "per-instance"
