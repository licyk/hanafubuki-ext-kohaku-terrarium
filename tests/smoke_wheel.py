"""Check an installed wheel on a busy port with an isolated, empty config."""

import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen


def smoke():
    with tempfile.TemporaryDirectory() as home, socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        port = busy.getsockname()[1]
        env = dict(os.environ, KT_CONFIG_DIR=home)
        channel = Path(home) / "url"
        web = Path(__file__).resolve().parents[1] / "launcher/web.py"
        child = subprocess.Popen([sys.executable, "-u", str(web), str(port), str(channel)], env=env)
        try:
            for _ in range(600):
                if channel.is_file():
                    url = channel.read_text(encoding="utf-8")
                    assert url.startswith("http://127.0.0.1:") and url.split(":")[-1].strip("/") != str(port)
                    with urlopen(url, timeout=15) as page:
                        assert page.status == 200 and b"<html" in page.read().lower()
                    print("Web UI ready", url)
                    return
                if child.poll() is not None:
                    raise RuntimeError(f"Web server exited before listening ({child.returncode})")
                time.sleep(0.1)
            raise TimeoutError("No listening callback")
        finally:
            if os.name == "nt" and child.poll() is None:
                subprocess.run(["taskkill", "/pid", str(child.pid), "/t", "/f"], check=True)
            else:
                child.terminate()
            child.wait(timeout=15)


if __name__ == "__main__":
    smoke()
