from playwright.sync_api import expect, sync_playwright

from tests.e2e.test_ui import running_app


def test_read_only_workspace(workspace, tmp_path):
    with running_app(tmp_path) as url, sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        page.goto(url, wait_until="networkidle")

        def click(label):
            page.get_by_role("button", name=label, exact=True).click(timeout=6000)

        click("Presets")
        page.get_by_label("Preset name").fill("Pilot")
        click("Save as preset")
        click("Presets")
        click("Star")
        click("Quick repeat")
        click("Check scope")
        expect(page.get_by_text("Added · None", exact=True)).to_be_visible()
        click("Load and check readiness")
        expect(page.get_by_text("2 planned", exact=False)).to_be_visible()
        click("Close")
        click("Work queue")
        expect(page.get_by_text("No active runs.", exact=True)).to_be_visible()
        click("Close")
        page.get_by_role("tab", name="Generator").click()
        page.get_by_role("tab", name="Test cases").click()
        page.get_by_text("TC-SMOKE-002").first.click()
        expect(page.locator("#tc-id")).to_have_value("TC-SMOKE-002-NotesAutoGen")
        click("Preview run")
        expect(page.get_by_text("1 planned", exact=False)).to_be_visible()
        click("Close")
        click("Review draft")
        expect(page.get_by_text("Potentially affected", exact=False)).to_be_visible()
        click("Close")
        click("Workspace guide")
        click("Practice a repair")
        click("Assume QA")
        expect(page.get_by_text("Try again.", exact=False)).to_be_visible()
        for choice in ["Use dev for the review", "Compare evidence", "Review group retry"]:
            click(choice)
            click("Continue practice")
        expect(page.get_by_text("Practice complete", exact=False)).to_be_visible()
        browser.close()
