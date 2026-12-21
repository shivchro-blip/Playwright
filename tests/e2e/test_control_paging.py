"""Control tab, Tests table: the rows per page picked is kept (after ticking, after a reload), and the table opens on
the page of the first ticked test."""
from __future__ import annotations

from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from tests.e2e.test_html_page_and_lists import smoke_test, write
from tests.e2e.test_ui import running_app


def test_rows_per_page_stays_and_the_table_opens_on_the_first_ticked_test(workspace: Path, tmp_path: Path):
    suite = workspace / "Tests" / "SMOKE" / "MasterRegressionSuite"
    # after the fixture workspace's 2 smoke tests (SmokeTests.json): 27 rows
    write(suite / "paging.json", {"testCases": [smoke_test(f"TC_PAGE_{n:02d}") for n in range(1, 26)]})
    with running_app(tmp_path) as url, sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1100})
        page.goto(url, wait_until="networkidle")
        pager = page.locator(".any-pager").first
        rows = page.locator(".any-pager-select").first
        expect(pager).to_contain_text("1–10 of 27")

        page.get_by_label("Select all tests matching the tags").uncheck()  # nothing ticked
        page.locator(".any-pager-btn[aria-label='Next page']").first.click()
        page.get_by_label("Not selected: TC_PAGE_14").check()
        expect(pager).to_contain_text("11–20 of 27")  # stays on the page of TC_PAGE_14
        expect(page.get_by_label("Selected: TC_PAGE_14")).to_be_visible()

        rows.select_option("20")
        expect(pager).to_contain_text("1–20 of 27")
        page.locator(".any-pager-btn[aria-label='Next page']").first.click()
        page.get_by_label("Not selected: TC_PAGE_22").check()
        expect(rows).to_have_value("20")  # ticking keeps the page size
        expect(pager).to_contain_text("1–20 of 27")  # TC_PAGE_14, the first ticked, is on page 1

        page.get_by_label("Selected: TC_PAGE_14").uncheck()
        expect(pager).to_contain_text("21–27 of 27")  # now TC_PAGE_22 is the first ticked
        expect(rows).to_have_value("20")

        page.reload(wait_until="networkidle")
        expect(page.locator(".any-pager-select").first).to_have_value("20")  # kept by this browser
        browser.close()
