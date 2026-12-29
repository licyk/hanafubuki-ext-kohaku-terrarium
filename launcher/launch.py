"""Run on the host interpreter, keeping the desktop session out of the instance."""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread


def environment():
    return {
        name: value
        for name, value in os.environ.items()
        if not name.upper().startswith("SD_WEBUI_ALL_IN_ONE_")
        and name.upper() not in ("PYTHONPATH", "PYTHONHOME", "PYTHONUSERBASE")
    }


def publish(channel, client, stop):
    while not stop.wait(0.1):
        if channel.is_file():
            url = channel.read_text(encoding="utf-8")
            if not client.emit_event("browser.open", {"url": url}):
                print("Failed to report the Web UI to Hanafubuki", file=sys.stderr, flush=True)
            return


def main(python, core, port):
    from sd_webui_all_in_one.process_tree import run_process_tree
    from sd_webui_all_in_one_hotpatcher.runtime.desktop_broker import DesktopBrokerClient

    with TemporaryDirectory(prefix="hfx-kt-") as work:
        channel = Path(work) / "url"
        command = [python, "-s", "-u", str(Path(__file__).with_name("web.py")), port, str(channel)]
        client = DesktopBrokerClient.from_env().start()
        stop = Event()
        worker = Thread(target=publish, args=(channel, client, stop), daemon=True)
        worker.start()
        try:
            return run_process_tree(command, custom_env=environment(), cwd=Path(core), check=False)
        except (KeyboardInterrupt, SystemExit):
            return 0
        finally:
            stop.set()
            worker.join()
            client.close()


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
