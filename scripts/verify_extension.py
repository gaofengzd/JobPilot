import argparse
import os
import socket
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep

import uvicorn

from app.api.main import create_app
from tests.test_api import services

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-url", default="", help="Public HTTPS BOSS job detail URL")
    parser.add_argument("--browser-channel", choices=["msedge"], default="msedge")
    args = parser.parse_args()
    if not (ROOT / "frontend/dist/index.html").is_file():
        raise SystemExit("Build frontend first: npm --prefix frontend run build")
    if not (ROOT / "extension/dist/manifest.json").is_file():
        raise SystemExit("Build extension first: npm --prefix extension run build")
    with (
        TemporaryDirectory(prefix="verify-extension-", dir=ROOT / "log") as tmp,
        socket.socket() as sock,
    ):
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        app = create_app(services(), library_path=Path(tmp) / "synthetic.sqlite3")
        server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="warning"))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = monotonic() + 20
            while not server.started:
                if not thread.is_alive() or monotonic() > deadline:
                    raise RuntimeError("Temporary API failed to start")
                sleep(0.05)
            result = subprocess.run(
                [
                    "node",
                    "tests/live-handoff.e2e.mjs" if args.source_url else "tests/handoff.e2e.mjs",
                ],
                cwd=ROOT / "extension",
                env={
                    **os.environ,
                    "JOBPILOT_TEST_URL": f"http://127.0.0.1:{port}",
                    "JOBPILOT_EXTENSION_DIR": str(ROOT / "extension" / "dist"),
                    "JOBPILOT_PROFILE_TEMP": str(
                        Path(tmp) / ("edge-profile" if args.source_url else "chromium-profile")
                    ),
                    "JOBPILOT_SOURCE_URL": args.source_url,
                    "JOBPILOT_BROWSER_CHANNEL": args.browser_channel,
                },
                check=False,
                timeout=180 if args.source_url else 120,
            )
            return result.returncode
        finally:
            server.should_exit = True
            thread.join(timeout=30)
            if thread.is_alive():
                raise RuntimeError("Temporary API did not stop")


if __name__ == "__main__":
    raise SystemExit(main())
