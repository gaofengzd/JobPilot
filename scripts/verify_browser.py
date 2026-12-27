"""Real production-page acceptance on a loopback port and disposable SQLite database."""

import os
import socket
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep

import uvicorn

from app.api.main import create_app

WEB = Path(__file__).resolve().parents[1] / "frontend"


def main() -> int:
    if not (WEB / "dist/index.html").exists():
        raise SystemExit("Build frontend first: npm --prefix frontend run build")
    with TemporaryDirectory() as tmp, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        app = create_app(library_path=Path(tmp) / "browser.sqlite3")
        server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="warning"))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = monotonic() + 20
            while not server.started:
                if not thread.is_alive() or monotonic() > deadline:
                    raise RuntimeError("Temporary API failed to start")
                sleep(0.1)
            url = f"http://127.0.0.1:{port}"
            print(f"Live acceptance on {url} with disposable data", flush=True)
            result = subprocess.run(
                [
                    "node",
                    "node_modules/@playwright/test/cli.js",
                    "test",
                    "-c",
                    "playwright.live.config.ts",
                    "--reporter=list",
                ],
                cwd=WEB,
                env={**os.environ, "JOBPILOT_LIVE_URL": url},
                check=False,
                timeout=1250,
            )
            return result.returncode
        finally:
            server.should_exit = True
            thread.join(timeout=30)
            print("Temporary API stopped" if not thread.is_alive() else "Shutdown pending")


if __name__ == "__main__":
    raise SystemExit(main())
