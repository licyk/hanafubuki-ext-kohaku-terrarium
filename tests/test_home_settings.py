import json
import tomllib
from pathlib import Path

import pytest
from main import Backend, strings

ROOT = Path(__file__).parents[1]


def test_isolation_setting_owns_both_variables_and_sidebar_order():
    manifest = tomllib.loads((ROOT / "hanafubuki-extension.toml").read_text(encoding="utf-8"))
    contributes = manifest["contributes"]
    overview = contributes["settingsOverview"]
    assert overview["icon"] == {"lucide": "settings-2"}
    assert overview["order"] == 10
    assert set(overview["help"]) == {"en", "zh"}
    for language in ("en", "zh"):
        assert all(term in overview["help"][language] for term in ("kt-home", "kt-home/sessions"))
    assert not contributes.get("hideSettingsOverview", False)
    (setting,) = json.loads((ROOT / contributes["settings"]).read_text(encoding="utf-8"))
    assert setting["key"] == "useInstanceHome"
    assert setting["kind"] == "boolean" and setting["default"] is True
    descriptor = tomllib.loads((ROOT / "types/kohaku-terrarium.toml").read_text(encoding="utf-8"))
    assert descriptor["environment"]["vars"] == {
        "KT_CONFIG_DIR": {"value": "{instance.root}/kt-home", "whenSetting": setting["key"]},
        "KT_SESSION_DIR": {"value": "{instance.root}/kt-home/sessions", "whenSetting": setting["key"]},
    }
    for language in ("en", "zh"):
        for field in ("label", "help"):
            key = setting[field]["key"].rsplit(".", 1)[-1]
            assert strings(language)["settings"][key]


@pytest.mark.parametrize(
    "settings, isolated", [({}, True), ({"useInstanceHome": True}, True), ({"useInstanceHome": False}, False)]
)
def test_overview_shows_default_directories_or_inheritance(settings, isolated, tmp_path, monkeypatch):
    monkeypatch.setattr("main.installed", lambda instance: "3.0.2")
    monkeypatch.setattr("main.python_version", lambda instance: "3.12.0")

    class Host:
        def call(self, method, params=None):
            if method == "instances.ofType":
                return {"instances": [{"id": "instance", "path": str(tmp_path)}]}
            if method == "host.info":
                return {"locale": "en"}
            assert method == "settings.get"
            return {"values": settings}

    result = Backend().panel_query(Host(), "overview", "runtime", {"instanceId": "instance"})
    rows = {r["label"]: r["value"] for r in result["rows"]}
    text = strings("en")
    default_home = tmp_path / "kt-home"
    assert rows[text["home"]] == (str(default_home) if isolated else text["inheritedHome"])
    assert rows[text["sessionHome"]] == (
        str(default_home / "sessions") if isolated else text["inheritedHome"]
    )
    assert not default_home.exists()
