"""UI smoke: every tab, a run from Control, a test's details, the built-in report, a Generator locator check."""
from __future__ import annotations

import contextlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

from tests.e2e.conftest import free_port
from tests.e2e.fixtures.ai import fake_anthropic

REPO_ROOT = Path(__file__).resolve().parents[2]


PORT_TAKEN = ("address already in use", "10048")  # Linux/macOS, Windows (WSAEADDRINUSE)


def wait_until_serving(proc: subprocess.Popen, url: str, log_path: Path, last_try: bool) -> bool:
    """True once the app answers; False when it stopped because its port was taken (start it again on another);
    any other exit, or no answer in a minute, fails the test with the app's log."""
    for _ in range(120):
        try:
            urllib.request.urlopen(url + "login", timeout=2)  # public, with or without sign-in
            return True
        except OSError:
            if proc.poll() is not None:
                text = log_path.read_text(encoding="utf-8")
                if not last_try and any(sign in text for sign in PORT_TAKEN):
                    return False
                pytest.fail("web app exited:\n" + text)
            time.sleep(0.5)
    pytest.fail("web app did not start")


@contextlib.contextmanager
def running_app(tmp_path: Path, cwd: Path | None = None, **extra_env: str):
    env_file = tmp_path / "ui.env"
    env_file.write_text("systemConfig=SMOKE\nenvConfig=dev\nrunTags=smoke\nbrowsers=chromium\nheadlessMode=true\n",
                        encoding="utf-8")
    # Drop PYTEST_* variables: NiceGUI treats them as its own screen-test mode
    base_env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
    fake_codegen = Path(__file__).resolve().parent / "fixtures" / "recorder" / "fake_codegen.py"
    base_env = {k: v for k, v in base_env.items() if k not in ("ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE")}
    ai_server, ai_url = fake_anthropic.serve()  # AI assist talks to a local fake Messages API
    log = proc = None
    try:
        for attempt in range(1, 4):  # a port something outside the tests took meanwhile: start again on another
            port = free_port()
            env = {**base_env, "AUTOPLAY_PORT": str(port), "AUTOPLAY_RUNS_DIR": str(tmp_path / "runs"),
                   "AUTOPLAY_DOTENV_PATH": str(env_file), "PYTHONUNBUFFERED": "1",
                   "AUTOPLAY_RECORDER_COMMAND": json.dumps([sys.executable, str(fake_codegen)]),
                   "ANTHROPIC_BASE_URL": ai_url, "ANTHROPIC_API_KEY": "sk-ant-test-not-a-real-key", **extra_env}
            log = (tmp_path / "webapp.log").open("w", encoding="utf-8")
            proc = subprocess.Popen([sys.executable, "-m", "webapp"], cwd=cwd or REPO_ROOT, env=env, stdout=log,
                                    stderr=subprocess.STDOUT)
            url = f"http://127.0.0.1:{port}/"
            if wait_until_serving(proc, url, tmp_path / "webapp.log", last_try=attempt == 3):
                break
            log.close()
        yield url
    finally:
        ai_server.shutdown()
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
        if log is not None:
            log.close()
        server_log = (tmp_path / "webapp.log").read_text(encoding="utf-8")
        # Windows' proactor loop logs this when the browser closes a socket first; it is not an app error
        server_log = re.sub(
            r"ERROR asyncio: Exception in callback _ProactorBasePipeTransport\._call_connection_lost\(\).*?"
            r"ConnectionResetError: \[WinError 10054\][^\n]*\n?", "", server_log, flags=re.S)
        assert "Traceback" not in server_log, server_log


@pytest.fixture
def app_url(workspace: Path, tmp_path: Path):
    with running_app(tmp_path) as url:
        yield url


def test_every_tab_loads_and_a_run_passes(app_url: str):
    problems: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("console", lambda m: m.type in ("error", "warning") and problems.append(m.text))
        page.on("pageerror", lambda e: problems.append(str(e)))
        page.goto(app_url, wait_until="networkidle")

        for tab in ("Generator", "History", "Help", "Control"):
            page.get_by_role("tab", name=tab).click()
            expect(page.get_by_role("tab", name=tab)).to_have_attribute("aria-current", "page")
        expect(page.get_by_role("tabpanel").get_by_text("Login credentials")).to_be_visible()

        expect(page.get_by_test_id("run-formula")).to_contain_text("2 tests")
        # the pill counts what the selected tags match (2 of the system's 4 test cases), not every test case
        pill = page.get_by_test_id("tests-pill")
        expect(pill).to_have_text("2 of 2 selected")
        expect(pill).to_have_attribute("title", "2 of the 4 test cases in SMOKE match the selected tags")
        page.get_by_test_id("run-button").click()
        expect(page.locator(".any-headline")).to_have_text("Passed", timeout=180_000)
        run_card = page.locator("[aria-labelledby='current-run-title']")
        expect(run_card.locator("tbody .pill-passed")).to_have_count(2)  # both smoke tests, in the results table
        expect(run_card.get_by_test_id("duration-bar")).to_be_visible()

        run_card.locator("tbody tr").first.click()  # failure details dialog (a passed test still has its log)
        details = page.get_by_role("dialog", name="Test details")
        expect(details.get_by_text("Test log")).to_be_visible()
        details.get_by_role("button", name="Close").click()

        with page.context.expect_page() as report_page:  # built-in report, no Allure CLI needed
            run_card.get_by_test_id("run-report").click()
        expect(report_page.value.get_by_text("AutoPlay run report")).to_be_visible()
        report_page.value.close()

        page.get_by_role("tab", name="Generator").click()  # live locator check on the open page's first field
        page.get_by_role("button", name="Check locator on the live page").first.click()
        check = page.get_by_role("dialog", name="Check locator")
        check.get_by_role("button", name="Check").click()
        expect(check.get_by_test_id("lc-count")).to_have_text("1 match", timeout=60_000)
        expect(check.locator("figure img")).to_be_visible()
        browser.close()
    assert problems == []


def test_recorder_is_off_by_default_and_records_a_test(app_url: str, tmp_path: Path):
    problems: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("pageerror", lambda e: problems.append(str(e)))
        page.goto(app_url, wait_until="networkidle")
        page.get_by_role("tab", name="Generator").click()
        switch = page.get_by_test_id("recorder-switch")
        expect(switch).to_have_attribute("aria-checked", "false")
        expect(page.get_by_test_id("record-button")).to_be_hidden()

        switch.click()
        expect(page.get_by_test_id("record-button")).to_be_visible()
        assert "recorderEnabled=true" in (tmp_path / "ui.env").read_text(encoding="utf-8")

        page.get_by_test_id("record-button").click()
        dialog = page.get_by_role("dialog", name="Record a test")
        dialog.get_by_test_id("rec-mode").click()
        page.get_by_role("option", name=re.compile("Playwright codegen")).click()
        dialog.get_by_test_id("rec-start").click()  # the fake codegen records three fields and exits
        expect(dialog.get_by_text("3 fields")).to_be_visible(timeout=30_000)
        dialog.get_by_label("Test case ID").fill("TC-SMOKE-REC-UI")
        dialog.get_by_test_id("rec-save").click()
        expect(dialog).to_be_hidden()
        expect(page.get_by_role("tab", name="Test cases")).to_have_attribute("aria-selected", "true")
        expect(page.get_by_text("TC-SMOKE-REC-UI").first).to_be_visible()

        switch.click()  # and off again
        expect(page.get_by_test_id("record-button")).to_be_hidden()
        browser.close()
    assert "recorderEnabled=false" in (tmp_path / "ui.env").read_text(encoding="utf-8")
    assert problems == []


def test_wizard_recording_saves_a_page_per_screen(workspace: Path, tmp_path: Path):
    fake = Path(__file__).resolve().parent / "fixtures" / "recorder" / "fake_codegen_wizard.py"
    command = json.dumps([sys.executable, str(fake)])
    with running_app(tmp_path, AUTOPLAY_RECORDER_COMMAND=command) as url, sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(url, wait_until="networkidle")
        page.get_by_role("tab", name="Generator").click()
        page.get_by_test_id("recorder-switch").click()
        page.get_by_test_id("record-button").click()
        dialog = page.get_by_role("dialog", name="Record a test")
        dialog.get_by_text("Multi-screen flows").click()
        dialog.get_by_test_id("rec-wizard").click()
        dialog.get_by_text("Advanced: override what is detected").click()  # codegen cannot detect it itself
        dialog.get_by_label("Element id attribute").fill("data-attribute-id")
        dialog.get_by_label("Leave this prefix out of field names").fill("LSI_DEMO_")
        dialog.get_by_test_id("rec-mode").click()
        page.get_by_role("option", name=re.compile("Playwright codegen")).click()
        dialog.get_by_test_id("rec-start").click()
        expect(dialog.get_by_text("3 screens")).to_be_visible(timeout=30_000)
        expect(dialog.get_by_text("Screen2: 3 fields")).to_be_visible()
        for i in (1, 2, 3):
            expect(dialog.get_by_test_id(f"rec-screen-{i}")).to_be_visible()
        dialog.get_by_test_id("rec-screen-1").fill("Wiz_Business")
        dialog.get_by_label("Test case ID").fill("TC-SMOKE-WIZ-UI")
        dialog.get_by_test_id("rec-save").click()
        expect(dialog).to_be_hidden()
        expect(page.get_by_text("TC-SMOKE-WIZ-UI").first).to_be_visible()
        browser.close()
    pages = sorted(f.name for f in (workspace / "Pages" / "SMOKE").glob("*.json"))
    assert "Wiz_Business.json" in pages and "Home_Screen2.json" in pages and "Home_Screen3.json" in pages, pages


def test_schedule_is_created_and_runs_now(app_url: str):
    problems: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("pageerror", lambda e: problems.append(str(e)))
        page.goto(app_url, wait_until="networkidle")
        page.get_by_role("tab", name="Schedules").click()
        page.get_by_test_id("new-schedule").click()
        dialog = page.get_by_role("dialog", name="New schedule")
        dialog.get_by_label("Name").fill("UI smoke")
        dialog.locator("#sch-tags").click()
        page.keyboard.type("smoke")
        page.keyboard.press("Enter")
        page.keyboard.press("Escape")
        expect(dialog.get_by_text("2 test cases match these tags.")).to_be_visible()
        expect(dialog.get_by_test_id("sch-next")).to_contain_text("On weekdays at 06:30")
        dialog.get_by_test_id("sch-save").click()
        expect(dialog).to_be_hidden()
        row = page.get_by_role("region", name="Schedules").locator("tbody tr").filter(has_text="UI smoke")
        expect(row).to_contain_text("On weekdays at 06:30")
        page.get_by_role("button", name="Calendar & queue").click()
        expect(page.get_by_text("Review history", exact=True)).to_be_visible()
        page.keyboard.press("Escape")
        row.get_by_role("button", name="Run UI smoke now").click()
        expect(page.locator(".any-headline")).to_have_text("Passed", timeout=180_000)
        page.get_by_role("tab", name="History").click()
        expect(page.get_by_role("region", name="Runs").get_by_text("scheduled").first).to_be_visible()
        browser.close()
    assert problems == []


def test_ai_assist_is_opt_in_and_only_suggests(app_url: str, tmp_path: Path):
    problems: list[str] = []
    urllib.request.urlopen(urllib.request.Request(  # a failing run (unknown autoGen rule) to triage
        app_url + "api/runs", method="POST", headers={"Content-Type": "application/json"},
        data=json.dumps({"system": "SMOKE", "env": "dev", "tags": ["fail"], "browsers": ["chromium"],
                         "options": {"headlessMode": True}}).encode()), timeout=10)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("pageerror", lambda e: problems.append(str(e)))
        page.goto(app_url, wait_until="networkidle")
        page.get_by_role("tab", name="Generator").click()
        expect(page.get_by_test_id("ai-draft-open")).to_be_hidden()  # off by default

        page.get_by_test_id("ai-settings").click()
        settings = page.get_by_role("dialog", name="AI assist settings")
        expect(settings.get_by_text("ANTHROPIC_API_KEY is set")).to_be_visible()
        settings.get_by_test_id("ai-switch").click()
        settings.get_by_role("button", name="Close").click()
        assert "aiAssistEnabled=true" in (tmp_path / "ui.env").read_text(encoding="utf-8")

        page.get_by_role("tab", name="History").click()
        runs = page.get_by_role("region", name="Runs")
        expect(runs.locator("tbody .pill-failed")).to_have_count(1, timeout=180_000)
        runs.locator("tbody tr").first.click()
        details = page.get_by_role("region", name="Run details")
        runs.get_by_role("button", name="Run summary").click()
        expect(page.get_by_text("Last 30 days", exact=False).first).to_be_visible()
        page.keyboard.press("Escape")
        details.get_by_role("button", name="Investigate").first.click()
        expect(page.get_by_text("Failure evidence").first).to_be_visible()
        expect(page.get_by_role("button", name="Test timeline", exact=True).first).to_be_visible()
        page.keyboard.press("Escape")
        details.locator("tbody tr").filter(has_text="BadAutoGen").click()
        test_dialog = page.get_by_role("dialog", name="Test details")
        test_dialog.get_by_test_id("ai-triage").click()
        expect(test_dialog.get_by_test_id("ai-category")).to_have_text("Locator changed")
        test_dialog.get_by_role("button", name="Close").click()

        details.get_by_test_id("ai-summary").click()
        summary = page.get_by_role("dialog", name="Run summary")
        expect(summary.get_by_test_id("ai-summary-headline")).to_have_text("All smoke tests passed.")
        summary.get_by_role("button", name="Close").click()

        page.get_by_role("tab", name="Generator").click()
        page.get_by_role("tab", name="Test cases").click()
        page.get_by_test_id("ai-draft-open").click()
        draft = page.get_by_role("dialog", name="Draft a test with AI")
        draft.get_by_test_id("ai-draft-input").fill("Search for shoes")
        draft.get_by_test_id("ai-draft").click()
        expect(draft.get_by_test_id("ai-draft-json")).to_contain_text("TC-SMOKE-AI-Search")
        draft.get_by_test_id("ai-draft-create").click()
        page.get_by_role("button", name="Create", exact=True).click()  # the usual file dialog: nothing saved before
        expect(page.get_by_role("region", name="Test cases").get_by_text("TC-SMOKE-AI-Search").first).to_be_visible()
        browser.close()
    assert problems == []


def test_sign_in_roles_and_activity(workspace: Path, tmp_path: Path):
    from webapp.services.users import UserStore
    users = UserStore(tmp_path / "users.json")
    users.add("ann", "admin password 1", "admin")
    users.add("vic", "viewer password 1", "viewer")
    problems: list[str] = []
    with running_app(tmp_path, AUTOPLAY_AUTH_ENABLED="true", AUTOPLAY_USERS_FILE=str(users.path)) as url:
        assert urllib.request.urlopen(url + "login").status == 200
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.on("pageerror", lambda e: problems.append(str(e)))
            page.goto(url + "history")
            expect(page).to_have_url(url + "login?next=/history")
            page.get_by_label("User name").fill("vic")
            page.get_by_label("Password").fill("wrong password")
            page.get_by_role("button", name="Sign in").click()
            expect(page.get_by_role("alert")).to_have_text("User name or password is wrong.")
            page.get_by_label("User name").fill("vic")
            page.get_by_label("Password").fill("viewer password 1")
            page.get_by_role("button", name="Sign in").click()
            page.goto(url)
            expect(page.get_by_test_id("signed-in")).to_contain_text("vic")
            expect(page.get_by_test_id("activity")).to_have_count(0)  # admins only
            page.get_by_test_id("run-button").click()  # viewers can look, not run
            expect(page.get_by_text("Your role (viewer) can't start or cancel runs.")).to_be_visible()
            page.get_by_text("Sign out").click()
            expect(page).to_have_url(url + "login")

            page.get_by_label("User name").fill("ann")
            page.get_by_label("Password").fill("admin password 1")
            page.get_by_role("button", name="Sign in").click()
            expect(page.get_by_test_id("signed-in")).to_contain_text("admin")
            page.get_by_test_id("activity").click()
            activity = page.get_by_role("dialog", name="Activity")
            expect(activity.get_by_test_id("activity-table")).to_contain_text("login.failed")
            expect(activity.get_by_test_id("activity-table")).to_contain_text("denied")
            browser.close()
    assert problems == []


def test_tags_follow_the_selected_system(workspace: Path, tmp_path: Path):
    """The saved tag (smoke) belongs to SMOKE; picking another system must not keep it selected."""
    (workspace / "Tests" / "OTHER" / "MasterRegressionSuite").mkdir(parents=True)
    (workspace / "Tests" / "OTHER" / "MasterRegressionSuite" / "Other.json").write_text(json.dumps({"testCases": [
        {"testCaseID": "TC-OTHER-001", "system": "OTHER", "tags": ["OTHER", "beta"],
         "steps": [{"screen": "SmokeHome", "formData": {}}]}]}), encoding="utf-8")
    data = json.loads((workspace / "Data" / "systemData.json").read_text(encoding="utf-8"))
    data["systems"]["OTHER"] = {"dev": {"base_url": "http://127.0.0.1:1", "logged_in_check": "h1"}}
    (workspace / "Data" / "systemData.json").write_text(json.dumps(data), encoding="utf-8")
    with running_app(tmp_path) as url:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.goto(url, wait_until="networkidle")
            tags = page.locator(".q-field", has=page.locator("#sel-tags"))
            expect(tags).to_contain_text("smoke")  # from .env: runTags=smoke

            def pick(system: str) -> None:
                page.locator("#sel-system").click()
                page.locator(".any-menu .q-item", has_text=system).first.click()

            pick("OTHER")
            expect(tags).to_contain_text("OTHER")
            expect(tags).not_to_contain_text("smoke")
            expect(page.get_by_test_id("run-formula")).to_contain_text("1 test")
            pick("SMOKE")
            expect(tags).to_contain_text("smoke")
            expect(tags).not_to_contain_text("OTHER")
            browser.close()


def test_login_credentials_can_be_typed_when_not_in_env(workspace: Path, tmp_path: Path):
    system_data = workspace / "Data" / "systemData.json"
    data = json.loads(system_data.read_text(encoding="utf-8"))
    data["systems"]["SMOKE"]["dev"].update(username_env="E2E_CRED_USER", password_env="E2E_CRED_PASS")
    system_data.write_text(json.dumps(data), encoding="utf-8")
    with running_app(tmp_path, E2E_CRED_USER="from-the-environment") as url, sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(url, wait_until="networkidle")
        expect(page.get_by_test_id("cred-E2E_CRED_USER")).to_have_count(0)  # already set: nothing to type
        box = page.get_by_test_id("cred-E2E_CRED_PASS")
        expect(box).to_be_visible()
        expect(box).to_have_attribute("type", "password")
        box.fill("typed-secret-1")
        page.get_by_test_id("run-button").click()
        expect(page.get_by_text("Missing credentials")).to_have_count(0)
        expect(page.locator(".any-headline")).to_have_text(re.compile("Passed|Failed|Running|Queued"),
                                                         timeout=180_000)
        expect(page.get_by_text("typed-secret-1")).to_have_count(0)  # never echoed back
        browser.close()


def test_responsive_workspaces_and_system_theme(app_url: str):
    """Tables can scroll within their cards. The whole page must fit the viewport."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 375, "height": 812}, reduced_motion="reduce", color_scheme="light")
        page.goto(app_url, wait_until="networkidle")
        expect(page.locator("html")).to_have_attribute("lang", "en-US")
        header = page.locator(".any-nav")
        panel = page.locator("#any-main .q-tab-panel.any-app:visible")
        expect(panel).to_have_count(1)
        light = panel.evaluate("el => getComputedStyle(el).backgroundColor")
        page.emulate_media(color_scheme="dark")
        page.wait_for_function(
            "color => getComputedStyle(document.querySelector('.any-app')).backgroundColor !== color", arg=light)
        for tab in ("Control", "Generator", "History", "Help"):
            header.get_by_role("tab", name=tab, exact=True).click()
            expect(header.get_by_role("tab", name=tab, exact=True)).to_have_attribute("aria-current", "page")
            expect(panel).to_have_count(1)
            for region in (header, panel):
                assert region.evaluate("el => el.scrollWidth <= el.clientWidth + 1"), tab
        browser.close()


def test_presets_and_readiness(app_url: str):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        page.goto(app_url, wait_until="networkidle")

        def click(name):
            page.get_by_role("button", name=name, exact=True).click()

        click("Presets")
        page.get_by_label("Preset name").fill("Quick check")
        click("Save as preset")
        click("Presets")
        expect(page.get_by_text("Quick check", exact=False).first).to_be_visible()
        click("Load")
        click("Readiness")
        expect(page.get_by_text("2 executions", exact=False)).to_be_visible()
        click("Close")
        expect(page.get_by_test_id("tests-pill")).to_have_text("2 of 2 selected")
        browser.close()


def test_library_inserts_draft_only(app_url: str):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        page.goto(app_url + "#generator", wait_until="networkidle")
        page.get_by_role("tab", name="Pages", exact=True).click()
        page.get_by_role("button", name="Workspace guide").click()
        download = page.get_by_role("button", name="Download handover")
        expect(download).to_be_enabled()
        with page.expect_download() as pending:
            download.click()
        handover = pending.value.path().read_text(encoding="utf-8")
        assert "Workspace guide · SMOKE" in handover and "Latest completed run" in handover
        assert "Test dependencies" in handover and "Journeys · owner" in handover
        page.keyboard.press("Escape")
        page.get_by_role("button", name="Locator library").click()
        page.get_by_label("New field name").fill("existingFieldCopy")
        page.get_by_role("button", name="Insert into draft").click()
        expect(page.get_by_role("button", name="Insert into draft")).to_have_count(0)
        assert page.locator(".any-field-grid input").evaluate_all(
            "items=>items.some(i=>i.value==='existingFieldCopy')")
        browser.close()
