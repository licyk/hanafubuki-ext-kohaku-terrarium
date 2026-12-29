import pytest
from hanafubuki_extension import RpcError
from main import installed, strings
from releases import latest, plan, releases, report


@pytest.fixture
def rows():
    file = {"packagetype": "bdist_wheel"}
    return releases(
        {
            "releases": {
                "3.2": [dict(file, requires_python=">=3.13")],
                "3.1": [dict(file, yanked=True)],
                "3.0.2.dev1": [file],
                "3.0.0": [file],
                "3.0.0rc1": [file],
                "2.2.7": [file],
                "invalid": [file],
                "3.3": [],
            }
        }
    )


def test_update_and_downgrade(rows):
    assert latest(rows) == "3.0.0"
    assert report(rows, "3.0.0rc1")["hasUpdate"]
    assert not report(rows, "3.0.2.dev1")["hasUpdate"]
    for selected in ("", "3.0.0rc1"):
        steps = plan(rows, selected, "3.0.0rc1", "update", False, strings("en"))
        assert steps[0]["content"] == "kohakuterrarium==3.0.0\n"
    switch = plan(rows, "3.0.0rc1", "3.0.0", "update", False, strings("en"))
    assert switch[-1]["command"][-1] == "3.0.0rc1"
    assert all(step["kind"] != "python-env" for step in switch)


def test_install_and_rejection(rows):
    steps = plan(rows, "", None, "install", True, strings("en"))
    assert [s["kind"] for s in steps] == ["python-env", "write-file", "run", "run"]
    for selection in ("2.2.7", "3.1", "3.2", "3.3", "missing"):
        with pytest.raises(RpcError):
            plan(rows, selection, None, "install", True, strings("zh"))


def test_scoped_metadata(tmp_path):
    instance = {"components": {"python": {"path": str(tmp_path)}}}
    assert installed(instance) is None
    dist = tmp_path / "Lib/site-packages/kohakuterrarium-3.0.0.dist-info"
    dist.mkdir(parents=True)
    (dist / "METADATA").write_text("Name: KohakuTerrarium\nVersion: 3.0.0\n")
    assert installed(instance) == "3.0.0"
