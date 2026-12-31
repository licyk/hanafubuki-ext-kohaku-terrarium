"""V2 provider wire adapter for the released native HTTP contract.

The host does not attach Authorization to provider calls in 0.5.0. Register a
random capability URL, accept JSON only from non-browser loopback clients,
and leave ordinary RPC on a separate authenticated endpoint. Hooks only plan
host-owned operations; they never execute install steps or write instances.
"""

from __future__ import annotations

import hmac
import json
import secrets
import urllib.request
from pathlib import Path
from threading import Event, Lock, Thread
from urllib.parse import urlsplit

from hanafubuki_sdk import ExtensionApp

INVALID_PARAMS = -32602
REQUEST_FAILED = -32000
MAX_BODY = 128 * 1024


class RpcError(RuntimeError):
    def __init__(self, _code, message):
        super().__init__(message)


def fetch_catalog(host, url):
    # The catalogue has a single fixed origin. Do not select a different package
    # source or silently bypass a user's explicitly configured proxy.
    mode = host.host_info().get("preferences", {}).get("network", {}).get("proxyMode", "system")
    if mode == "disabled":
        proxy = urllib.request.ProxyHandler({})
    elif mode == "manual":
        settings = host.call("host.settings.get")
        address = settings.get("proxyAddress") or settings.get("proxy_address")
        if not address:
            raise OSError("Manual proxy is unavailable")
        if "://" not in address:
            address = "http://" + address
        if urlsplit(address).scheme not in {"http", "https"}:
            raise OSError("Unsupported manual proxy")
        proxy = urllib.request.ProxyHandler({"http": address, "https": address})
    else:
        proxy = urllib.request.ProxyHandler()
    opener = urllib.request.build_opener(proxy)
    with opener.open(url, timeout=30) as response:
        raw = response.read(16 * 1024 * 1024 + 1)
    if len(raw) > 16 * 1024 * 1024:
        raise ValueError("PyPI catalogue too large")
    return json.loads(raw)


def descriptor(isolated):
    value = json.loads(Path(__file__).with_name("descriptor.json").read_text(encoding="utf-8"))
    if not isolated:
        value.pop("environment", None)
    return value


class ProviderApp(ExtensionApp):
    def __init__(self, host, backend, type_id):
        super().__init__(host)
        if not host.host_token:
            raise RuntimeError("Host authentication is unavailable")
        self.backend = backend
        self.type_id = type_id
        self.capability = secrets.token_urlsafe(32)
        self.port = 0
        self.isolated = None
        self.registration_lock = Lock()
        self.stopping = Event()

    def register(self):
        with self.registration_lock:
            isolated = self.host.get_settings().get("useInstanceHome", True) is not False
            if self.isolated != isolated:
                self.host.register_instance_type(
                    {
                        "id": self.type_id.split(":")[-1],
                        "descriptor": descriptor(isolated),
                        "preview": "images/preview.png",
                        "providerUrl": f"http://127.0.0.1:{self.port}/{self.capability}",
                    }
                )
                self.isolated = isolated

    def watch(self):
        while not self.stopping.wait(2):
            try:
                self.register()
            except (RuntimeError, OSError, ValueError):
                # The host may be shutting down/restarting. Never expose the
                # capability or Host Bridge credentials to logs.
                pass

    def provider(self, hook, data):
        if not isinstance(data, dict) or data.get("typeId") != self.type_id:
            raise ValueError("Unknown instance type")
        backend = self.backend
        host = self.host
        instance = data.get("instance")
        values = data.get("values", {})
        if not isinstance(values, dict):
            raise TypeError("Invalid provider values")
        if instance is not None:
            if not isinstance(instance, dict) or not isinstance(instance.get("components"), dict):
                raise ValueError("Invalid instance location")
            for key in ("core", "python"):
                path = instance["components"].get(key, {}).get("path")
                if not isinstance(path, str) or not Path(path).is_absolute():
                    raise ValueError("Invalid component location")
        if hook == "validate_spec":
            return backend.validate_spec(host, self.type_id, values, instance)
        if hook == "install_options":
            return backend.install_options(
                host, self.type_id, data["source"], values, instance, data.get("refresh", False)
            )
        if instance is None:
            raise ValueError("Missing instance location")
        if hook == "install_plan":
            if data["kind"] not in ("install", "update", "reinstall"):
                raise ValueError("Unknown installation operation")
            return backend.install_plan(
                host,
                self.type_id,
                data["kind"],
                values,
                instance,
                recreate_components=data.get("recreateComponents"),
            )
        if hook == "launch_check":
            # The host's no-explicit-check preflight is a no-op; named checks
            # still run independently and retain their original repair steps.
            if data.get("check") is None:
                return None
            return backend.launch_check(
                host, self.type_id, data["check"], values, data.get("launchValues", {}), instance
            )
        if hook == "launch_options":
            return {}
        if hook == "argument_profile":
            return {"catalog": {}, "defaults": [], "issues": {}}
        if hook == "launch_plan":
            return backend.launch_plan(
                host,
                self.type_id,
                data["role"],
                data["port"],
                values,
                instance,
                launch_values=data.get("launchValues", {}),
            )
        if hook == "check_update":
            return backend.check_update(host, self.type_id, values, instance)
        raise ValueError("Unknown provider hook")

    def ordinary_rpc(self, data):
        if not isinstance(data, dict) or not isinstance(data.get("payload"), dict):
            raise TypeError("Invalid request")
        method = data.get("method")
        payload = data["payload"]
        host = self.host
        if method == "settings.apply":
            # Settings were written through the host's public settings API.
            # Register immediately so new terminals and launches use them.
            self.register()
            return {"isolated": self.isolated}
        instance_id = payload.get("instanceId")
        if not isinstance(instance_id, str) or not instance_id:
            raise ValueError("Missing instance identity")
        if method in ("status", "versions"):
            return self.backend.frame_call(host, "versions", method, payload, {"instanceId": instance_id})
        if method == "overview":
            return self.backend.panel_query(host, "overview", "runtime", {"instanceId": instance_id})
        raise ValueError("Unknown request")

    def create_server(self, port=None):
        server = super().create_server(port)
        self.port = server.server_address[1]
        app = self
        base = server.RequestHandlerClass

        class Handler(base):
            def reply(self, status, value, cors=False):
                raw = json.dumps(value, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(raw)))
                if cors:
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.send_header("Access-Control-Allow-Headers", "authorization, content-type")
                    self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
                self.end_headers()
                self.wfile.write(raw)

            def valid_host(self):
                return self.headers.get("Host") == f"127.0.0.1:{app.port}"

            def do_OPTIONS(self):
                if self.valid_host() and self.path == "/rpc":
                    self.reply(200, {"ok": True}, cors=True)
                else:
                    self.reply(404, {"error": "Not found"})

            def do_GET(self):
                if self.valid_host() and self.path == "/health":
                    self.reply(200, {"ok": True, "extensionId": app.host.ext_id})
                else:
                    self.reply(404, {"error": "Not found"})

            def do_POST(self):
                prefix = "/" + app.capability + "/provider/"
                is_provider = self.path.startswith(prefix)
                rpc = self.path == "/rpc"
                if not self.valid_host() or not (rpc or is_provider):
                    self.reply(404, {"error": "Not found"})
                    return
                if rpc:
                    if not hmac.compare_digest(
                        self.headers.get("Authorization", ""), "Bearer " + app.host.host_token
                    ):
                        self.reply(401, {"error": "Unauthorized"}, cors=True)
                        return
                elif self.headers.get("Origin") or any(
                    key.startswith("sec-fetch-") for key in (k.lower() for k in self.headers)
                ):
                    self.reply(403, {"error": "Provider calls require a native host client"})
                    return
                try:
                    if self.headers.get_content_type() != "application/json":
                        raise ValueError("JSON request required")
                    length = int(self.headers.get("Content-Length", "0"))
                    if not 0 < length <= MAX_BODY:
                        raise ValueError("Invalid request length")
                    self.connection.settimeout(15)
                    data = json.loads(self.rfile.read(length))
                    if rpc:
                        result = {"result": app.ordinary_rpc(data)}
                    else:
                        result = app.provider(self.path[len(prefix) :], data)
                except (ValueError, KeyError, TypeError):
                    self.reply(400, {"error": "Invalid request"}, cors=rpc)
                    return
                except RpcError as exc:
                    self.reply(400, {"error": str(exc)}, cors=rpc)
                    return
                except Exception:  # noqa: BLE001 - prevent leaking credentials, paths or capability in unexpected errors.
                    self.reply(500, {"error": "KohakuTerrarium provider unavailable"}, cors=rpc)
                    return
                self.reply(200, result, cors=rpc)

            def log_message(self, _format, *args):
                pass

        server.RequestHandlerClass = Handler
        return server

    def run(self, port=None):
        server = self.create_server(port)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        watcher = None
        try:
            self.register()
            watcher = Thread(target=self.watch, daemon=True)
            watcher.start()
            while thread.is_alive():
                thread.join(1)
        finally:
            self.stopping.set()
            server.shutdown()
            server.server_close()
            if watcher:
                watcher.join(3)
            thread.join(3)
