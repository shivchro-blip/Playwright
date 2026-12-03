"""Control > Tests: a click on a test case lists its steps in a popup, without going to the Generator."""
from __future__ import annotations

from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from tests.e2e.test_ui import running_app


def test_clicking_a_test_case_lists_its_steps_and_the_checkbox_still_only_selects(workspace: Path, tmp_path: Path):
    with running_app(tmp_path) as url, sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        page.goto(url, wait_until="networkidle")
        row = page.locator("tbody tr", has_text="TC-SMOKE-001")
        expect(row).to_be_visible()

        row.locator("input.any-check").click()  # the checkbox selects, it does not open anything
        expect(page.get_by_role("dialog")).to_have_count(0)
        row.locator("input.any-check").click()

        row.get_by_text("TC-SMOKE-001").first.click()
        dialog = page.get_by_role("dialog", name="Test case steps")
        expect(dialog).to_be_visible()
        expect(dialog).to_contain_text("TC-SMOKE-001")
        steps = dialog.get_by_test_id("test-steps").locator("li")
        expect(steps.first).to_contain_text("SmokeHome")
        expect(steps.first).to_contain_text("searchBox")  # the field it fills (not its value)
        expect(dialog.get_by_test_id("steps-count")).to_contain_text("1 step")
        dialog.get_by_role("button", name="Close").click()
        expect(page.get_by_role("dialog")).to_have_count(0)

        row.get_by_role("button", name="Show the 1 steps of").click()  # the keyboard way in
        expect(page.get_by_role("dialog", name="Test case steps")).to_be_visible()
        browser.close()
