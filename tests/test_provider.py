import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

import pytest
from hanafubuki_sdk import HostClient
from main import TYPE_ID, Backend
from releases import MINIMUM
from transport import ProviderApp


def request(url, data, headers=None):
    raw = json.dumps(data).encode()
    opener = build_opener(ProxyHandler({}))
    try:
        with opener.open(
            Request(url, raw, headers={"Content-Type": "application/json", **(headers or {})}), timeout=3
        ) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, json.load(error)


@pytest.fixture
def live(tmp_path, monkeypatch):
    state = {"settings": {}, "registrations": []}
    identity = "fixture"
    snapshot = {
        "install": {"type": TYPE_ID, "instanceIdentity": identity},
        "instance": {
            "id": identity,
            "componentPaths": {key: {"path": str(tmp_path / key)} for key in ("core", "python")},
        },
        "installDir": str(tmp_path),
        "reinstallAction": {"state": "available"},
    }

    class Bridge(BaseHTTPRequestHandler):
        def do_POST(self):
            assert self.path == "/v1/call"
            assert self.headers["Authorization"] == "Bearer fixture-token"
            call = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert call["extensionId"] == TYPE_ID.split(":")[0]
            match call["method"]:
                case "extensions.settings.get":
                    result = state["settings"]
                case "instances.register_type":
                    state["registrations"].append(call["payload"])
                    result = {"typeId": TYPE_ID}
                case "instances.get":
                    assert call["payload"]["instanceId"] == identity
                    result = snapshot
                case "host.info":
                    result = {"preferences": {"locale": "en"}}
                case _:
                    raise AssertionError(call["method"])
            raw = json.dumps({"result": result}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, _format, *args):
            pass

    bridge = ThreadingHTTPServer(("127.0.0.1", 0), Bridge)
    bt = Thread(target=bridge.serve_forever)
    bt.start()
    host = HostClient(
        TYPE_ID.split(":")[0], 0, str(tmp_path), f"http://127.0.0.1:{bridge.server_port}", "fixture-token"
    )
    backend = Backend()
    monkeypatch.setattr(backend.catalog, "read", lambda *_args, **_kw: [(MINIMUM, str(MINIMUM), True)])
    monkeypatch.setattr("main.python_version", lambda _: "3.12")
    app = ProviderApp(host, backend, TYPE_ID)
    server = app.create_server()
    thread = Thread(target=server.serve_forever)
    thread.start()
    app.register()
    try:
        yield state, snapshot, app, f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        bridge.shutdown()
        bridge.server_close()
        thread.join()
        bt.join()


def test_v2_wire_native_hooks_and_settings(live):
    state, snap, _app, base = live
    registered = state["registrations"][0]
    assert registered["descriptor"]["name"] == "kohaku-terrarium"
    assert registered["descriptor"]["defaultName"] == "KohakuTerrarium"
    assert registered["descriptor"]["launch"]["checks"] == ["package", "dependencies"]
    assert registered["descriptor"]["environment"]["vars"]["KT_CONFIG_DIR"] == "{instance.root}/kt-home"
    endpoint = registered["providerUrl"] + "/provider/"
    loc = {"id": "fixture", "root": snap["installDir"], "components": snap["instance"]["componentPaths"]}
    payload = {
        "typeId": TYPE_ID,
        "instance": loc,
        "values": {"pythonVersion": "3.12", "version": str(MINIMUM)},
    }
    assert request(endpoint + "validate_spec", payload) == (200, {})
    status, opts = request(endpoint + "install_options", {**payload, "source": "kohakuVersions"})
    assert status == 200 and opts[0]["value"] == str(MINIMUM)
    status, steps = request(
        endpoint + "install_plan", {**payload, "kind": "install", "recreateComponents": []}
    )
    assert status == 200 and [s["kind"] for s in steps] == [
        "python-env",
        "write-file",
        "python-script",
        "run",
    ]
    assert request(endpoint + "launch_options", payload) == (200, {})
    assert request(endpoint + "launch_check", {**payload, "check": None}) == (200, None)
    status, issue = request(endpoint + "launch_check", {**payload, "check": "package"})
    assert status == 200 and issue["choices"][0]["action"] == "retry"
    status, launch = request(endpoint + "launch_plan", {**payload, "role": "web", "port": 5555})
    assert status == 200 and launch["argv"][1] == "{extension.root}/launcher/launch.py"
    assert request(endpoint + "check_update", payload)[0] == 200
    assert request(base + "/provider/launch_plan", payload)[0] == 404
    assert request(endpoint + "launch_plan", payload, {"Origin": "http://localhost"})[0] == 403
    assert request(endpoint + "launch_plan", payload, {"Sec-Fetch-Site": "same-origin"})[0] == 403
    assert request(endpoint + "launch_plan", {**payload, "typeId": "builtin:comfyui"})[0] == 400
    assert request(base + "/rpc", {"method": "status", "payload": {"instanceId": "fixture"}})[0] == 401
    auth = {"Authorization": "Bearer fixture-token"}
    assert request(base + "/rpc", {"method": "status", "payload": {"instanceId": "fixture"}}, auth) == (
        200,
        {"result": {"installed": None, "running": False}},
    )
    assert request(base + "/rpc", {"method": "settings.apply", "payload": {}}, auth) == (
        200,
        {"result": {"isolated": True}},
    )
    assert len(state["registrations"]) == 1
    state["settings"]["useInstanceHome"] = False
    assert request(base + "/rpc", {"method": "settings.apply", "payload": {}}, auth) == (
        200,
        {"result": {"isolated": False}},
    )
    assert "environment" not in state["registrations"][-1]["descriptor"]
    assert state["registrations"][-1]["providerUrl"] == registered["providerUrl"]
