"""End-to-end fixtures: a local web page and a SMOKE workspace, so real runs need no external site.

Needs Playwright's Chromium (`python -m playwright install chromium`). Run with: python -m pytest tests/e2e
"""
from __future__ import annotations

import functools
import os
import random
import shutil
import socket
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

FIXTURES = Path(__file__).resolve().parent / "fixtures"


class _QuietHandler(SimpleHTTPRequestHandler):
    hits: dict[str, int] = {}  # /flaky/<token>.html -> requests so far

    def log_message(self, *args) -> None:
        pass

    def do_GET(self) -> None:
        if self.path.startswith("/flaky/"):  # a page whose field is missing the first time it is loaded
            token = self.path.split("?")[0]
            self.hits[token] = self.hits.get(token, 0) + 1
            field = '<input id="flaky-field">' if self.hits[token] > 1 else ""
            body = ("<!doctype html><html lang='en'><head><title>Flaky</title></head>"
                    f"<body><h1>Flaky</h1>{field}</body></html>")
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body.encode())))
            self.end_headers()
            self.wfile.write(body.encode())
            return
        super().do_GET()


PORTS_PER_WORKER = 400


def free_port() -> int:
    """A free port for a web app a test starts. The port is only reserved again when the app binds it, so each
    pytest-xdist worker draws from its own range, below the ports the OS hands out for port 0 (which the other
    servers here use): two workers can't pick the same port in that moment. Room is left at the top of the range
    for the ports after it (the control plane gives its tenants first, first + 1, ...)."""
    worker = os.environ.get("PYTEST_XDIST_WORKER", "gw0")
    n = int(worker[2:]) if worker[2:].isdigit() else 0
    base = 20000 + (n % 30) * PORTS_PER_WORKER
    for port in random.sample(range(base, base + PORTS_PER_WORKER - 20), PORTS_PER_WORKER - 20):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
            except OSError:
                continue  # something else has it
            return port
    raise RuntimeError(f"no free port in {base}-{base + PORTS_PER_WORKER}")


@pytest.fixture(scope="session")
def site_url():
    """The smoke page, served on 127.0.0.1 for the whole session."""
    handler = functools.partial(_QuietHandler, directory=str(FIXTURES / "site"))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


@pytest.fixture
def workspace(tmp_path: Path, site_url: str, monkeypatch) -> Path:
    """Fresh copy of the SMOKE workspace pointing at the local page; no repo .env is read."""
    ws = tmp_path / "workspace"
    shutil.copytree(FIXTURES / "workspace", ws)
    system_data = ws / "Data" / "systemData.json"
    system_data.write_text(system_data.read_text(encoding="utf-8").replace("http://127.0.0.1:{PORT}", site_url),
                           encoding="utf-8")
    empty_env = tmp_path / "empty.env"
    empty_env.write_text("", encoding="utf-8")
    monkeypatch.setenv("AUTOPLAY_WORKSPACE", str(ws))
    monkeypatch.setenv("AUTOPLAY_DOTENV_PATH", str(empty_env))
    return ws
