"""Check an installed wheel on a busy port with an isolated, empty config."""

import os
import socket
import subprocess
import sys
import tempfile

from urllib.request import urlopen


def smoke():
    with tempfile.TemporaryDirectory() as home, socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        port = busy.getsockname()[1]
        env = dict(os.environ, KT_CONFIG_DIR=home)
        child = subprocess.Popen(
            [sys.executable, "-u", __file__, str(port)],
            env=env,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        try:
            for line in child.stdout:
                if line.startswith("READY "):
                    url = line.split()[1]
                    assert url.startswith("http://127.0.0.1:") and url.split(":")[-1].strip("/") != str(port)
                    with urlopen(url, timeout=15) as page:
                        assert page.status == 200 and b"<html" in page.read().lower()
                    print("Web UI ready", url)
                    return
            raise RuntimeError(f"Web server exited before listening ({child.wait()})")
        finally:
            if os.name == "nt" and child.poll() is None:
                subprocess.run(["taskkill", "/pid", str(child.pid), "/t", "/f"], check=True)
            else:
                child.terminate()
            child.wait(timeout=15)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        smoke()
    else:
        from kohakuterrarium.serving.web import run_web_server

        class Terminal:
            def listening(self, url, notes):
                print("READY", url, flush=True)

            def creatures(self, news, status, whose):
                pass

            def ending(self):
                pass

        run_web_server(port=int(sys.argv[1]), terminal=Terminal())
