import pytest
from main import Backend, strings


def test_isolation_setting_owns_both_variables():
    from transport import descriptor

    assert descriptor(True)["environment"]["vars"] == {
        "KT_CONFIG_DIR": "{instance.root}/kt-home",
        "KT_SESSION_DIR": "{instance.root}/kt-home/sessions",
    }
    assert "environment" not in descriptor(False)
    for language in ("en", "zh"):
        assert all(
            term in strings(language)["settings"]["useInstanceHomeHelp"]
            for term in ("kt-home", "kt-home/sessions")
        )


@pytest.mark.parametrize(
    "settings, isolated", [({}, True), ({"useInstanceHome": True}, True), ({"useInstanceHome": False}, False)]
)
def test_overview_shows_default_directories_or_inheritance(settings, isolated, tmp_path, monkeypatch):
    monkeypatch.setattr("main.installed", lambda instance: "3.0.2")
    monkeypatch.setattr("main.python_version", lambda instance: "3.12.0")

    class Host:
        def instances_get(self, instance_id):
            return {
                "install": {"type": "io.github.licyk.kohaku-terrarium:kohaku-terrarium"},
                "instance": {"id": instance_id, "componentPaths": {}},
                "installDir": str(tmp_path),
            }

        def host_info(self):
            return {"preferences": {"locale": "en"}}

        def get_settings(self):
            return settings

    result = Backend().panel_query(Host(), "overview", "runtime", {"instanceId": "instance"})
    rows = {r["label"]: r["value"] for r in result["rows"]}
    text = strings("en")
    default_home = tmp_path / "kt-home"
    assert rows[text["home"]] == (str(default_home) if isolated else text["inheritedHome"])
    assert rows[text["sessionHome"]] == (
        str(default_home / "sessions") if isolated else text["inheritedHome"]
    )
    assert not default_home.exists()
