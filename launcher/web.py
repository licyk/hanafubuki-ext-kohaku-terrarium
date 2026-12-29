"""Run inside the instance. Publish only after Uvicorn has bound the actual port."""

import sys
from pathlib import Path


class WebTerminal:
    def __init__(self, channel: Path):
        self.channel = channel

    def listening(self, url, notes):
        staging = self.channel.with_suffix(".tmp")
        staging.write_text(url, encoding="utf-8")
        staging.replace(self.channel)
        print("KohakuTerrarium Web UI ready", flush=True)

    def creatures(self, news, status, whose):
        pass

    def ending(self):
        print("Stopping KohakuTerrarium", flush=True)


if __name__ == "__main__":
    from kohakuterrarium.serving.web import run_web_server

    run_web_server(
        host="127.0.0.1",
        port=int(sys.argv[1]),
        mode="standalone",
        terminal=WebTerminal(Path(sys.argv[2])),
    )
