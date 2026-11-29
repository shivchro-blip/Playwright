"""Security audit findings, each pinned by a test that fails without its fix."""
from __future__ import annotations

import http.server
import ipaddress
import stat
import sys
import threading
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from webapp.auth import _safe_next
from webapp.security import install_security
from webapp.services import outbound
from webapp.settings import Settings

posix_only = pytest.mark.skipif(sys.platform == "win32", reason="POSIX permission bits")


def client() -> TestClient:
    app = FastAPI()
    install_security(app, Settings())

    @app.get("/runs/{rest:path}")
    def runs(rest: str) -> dict:
        return {"rest": rest}

    @app.get("/")
    def home() -> dict:
        return {}

    return TestClient(app, base_url="http://127.0.0.1:8080")


# ───────────── H1: run artifacts are sandboxed whatever the spelling of their path ─────────────

@pytest.mark.parametrize("path", [
    "/runs/r1/allure-report/data/attachments/x-attachment.html",
    "/runs/r1/allure-report/data/Attachments/x-attachment.html",  # one file on Windows and macOS
    "/runs/r1/Allure-Results/x-attachment.html",
    "/runs/r1/allure-results\\x-attachment.html",                 # a folder separator on Windows
    "/runs/r1/REPORT.HTML",
    "/runs/r1/debug/paused.png",
    "/runs/r1/Allure-Report/index.html",                         # only the exact page may run scripts
])
def test_every_run_artifact_is_sandboxed(path: str):
    r = client().get(path)
    assert r.headers.get("content-security-policy") == "sandbox", path  # before: none for the other spellings


def test_the_allure_report_page_still_runs_its_scripts():
    c = client()
    for path in ("/runs/r1/allure-report/index.html", "/runs/r1/allure-report/"):
        assert "content-security-policy" not in c.get(path).headers


# ───────────── L1: no framing by other sites (clickjacking) ─────────────

def test_pages_cannot_be_framed_by_another_site():
    c = client()
    assert c.get("/").headers["x-frame-options"] == "DENY"
    report = c.get("/runs/r1/allure-report/index.html")
    assert report.headers["x-frame-options"] == "SAMEORIGIN"  # the Allure report frames its own attachments


# ───────────── M1: no open redirect after signing in ─────────────

@pytest.mark.parametrize("target", ["/\\evil.example", "/\t/evil.example", "/\n/evil.example", "//evil.example",
                                    "https://evil.example", "javascript:alert(1)", "/ok\\..\\x", "/\x00"])
def test_next_never_leaves_the_app(target: str):
    assert _safe_next(target) == "/"  # before: "/\\evil.example" came back as is, and browsers go to evil.example


@pytest.mark.parametrize("target", ["/", "/runs", "/generator#tests", "/history?run=20261129-1&x=%5C"])
def test_next_keeps_paths_of_the_app(target: str):
    assert _safe_next(target) == target


# ───────────── M2: secret files stay private ─────────────

@posix_only
def test_a_private_env_file_stays_private_after_a_settings_save(tmp_path: Path):
    from webapp.services.env_config import EnvConfigService
    env = tmp_path / ".env"
    env.write_text("ANTHROPIC_API_KEY=sk-ant-x\nheadlessMode=true\n", encoding="utf-8")
    env.chmod(0o600)
    EnvConfigService(env).save({"headlessMode": False})
    assert stat.S_IMODE(env.stat().st_mode) == 0o600  # before: 0o644, readable by every account
    assert "ANTHROPIC_API_KEY=sk-ant-x" in env.read_text(encoding="utf-8")


@posix_only
def test_users_runner_tokens_and_the_session_key_are_this_accounts_only(tmp_path: Path):
    from webapp.services.runners import RunnerStore
    from webapp.services.users import UserStore, session_secret
    users = UserStore(tmp_path / "users.json")
    users.add("ann", "correct horse battery staple", "admin")
    RunnerStore(tmp_path / "runners.json").add("lab1")
    secret = session_secret(tmp_path / ".session-secret")
    assert secret and session_secret(tmp_path / ".session-secret") == secret
    for name in ("users.json", "runners.json", ".session-secret"):
        assert stat.S_IMODE((tmp_path / name).stat().st_mode) == 0o600, name  # before: 0o644 for the first two


# ───────────── M3: single sign-on can't take over a password account without a vouched name ─────────────

def test_sso_needs_a_vouched_name_to_use_a_password_account(tmp_path: Path):
    from webapp.services.users import UserStore
    store = UserStore(tmp_path / "users.json")
    store.add("lead@corp.example", "correct horse battery staple", "admin")
    with pytest.raises(PermissionError, match="email_verified"):
        store.sso_user("lead@corp.example", None, None, "viewer", vouched=False)  # before: signed in as the admin
    assert store.sso_user("lead@corp.example", None, None, "viewer", vouched=True).role == "admin"
    assert store.sso_user("new@corp.example", None, None, "viewer", vouched=False).role == "viewer"  # sso-only


# ───────────── H2: the app's own browsers don't show the cloud metadata service ─────────────

def test_metadata_addresses_and_names_that_resolve_to_them(monkeypatch):
    assert outbound.blocked_page("http://169.254.169.254/latest/meta-data/")
    assert outbound.blocked_page("http://[fe80::1]/") and not outbound.blocked_page("http://10.0.0.5/app")
    monkeypatch.setattr(outbound.socket, "getaddrinfo",
                        lambda host, *a, **k: [(2, 1, 6, "", ("169.254.169.254", 0))])
    outbound.is_metadata_host.cache_clear()
    try:
        assert outbound.blocked_page("http://looks-harmless.test/")
    finally:
        outbound.is_metadata_host.cache_clear()


class _Secret(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"<html><head><title>AccessKeyId FAKEKEY</title></head><body>SecretAccessKey FAKE</body></html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def stand_in(monkeypatch):
    """A page on 127.0.0.2 that plays the metadata service, marked so for the test only: no test here ever contacts
    the real one (not even when run against a version without the fix)."""
    secret = http.server.ThreadingHTTPServer(("127.0.0.2", 0), _Secret)
    threading.Thread(target=secret.serve_forever, daemon=True).start()
    monkeypatch.setattr(outbound, "METADATA_NETWORKS",
                        outbound.METADATA_NETWORKS + (ipaddress.ip_network("127.0.0.2/32"),))
    outbound.is_metadata_host.cache_clear()
    yield f"http://127.0.0.2:{secret.server_address[1]}/latest/meta-data/iam/security-credentials/role"
    outbound.is_metadata_host.cache_clear()
    secret.shutdown()


def test_the_locator_check_and_the_scan_refuse_a_typed_metadata_address(stand_in):
    from webapp.services.locator_check import check_locator
    from webapp.services.page_scan import scan_page
    res = check_locator(stand_in, {"locator": "body"}, timeout_ms=10000)
    assert res.error == outbound.BLOCKED_MESSAGE and not res.title  # before: the page was opened and shown
    assert scan_page(stand_in, timeout_ms=10000).error == outbound.BLOCKED_MESSAGE


def test_a_redirect_to_the_metadata_service_shows_nothing_of_it(stand_in):
    from webapp.services.locator_check import check_locator

    class Hop(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(302)
            self.send_header("Location", stand_in)
            self.end_headers()

        def log_message(self, *args):
            pass

    hop = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Hop)
    threading.Thread(target=hop.serve_forever, daemon=True).start()
    try:
        res = check_locator(f"http://127.0.0.1:{hop.server_address[1]}/innocent", {"locator": "body"},
                            timeout_ms=10000)
    finally:
        hop.shutdown()
    assert res.error == outbound.BLOCKED_MESSAGE  # before: the title "AccessKeyId FAKEKEY" and a screenshot came back
    assert not res.title and not res.screenshot
