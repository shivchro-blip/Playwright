"""From HTML against the existing page objects: reuse what a page has, add only what is new, from Pages or a test."""
from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from tests.e2e.test_debug_tools import click_until
from tests.e2e.test_html_page_and_lists import open_generator, smoke_test, write
from tests.e2e.test_ui import running_app

HTML = """<h1 class="page-header">Applicant Info Questions</h1>
<label class="required" for="Q.AppInfoQuestion1">Ever convicted?</label>
<select id="Q.AppInfoQuestion1" name="Q.AppInfoQuestion1" required>
  <option value="">Select a value</option><option value="1">No</option><option value="3">Yes</option></select>
<label class="required">Do you have an interest in the industry?</label>
<div class="radioyesno-container">
  <div class="custom-radio"><input type="radio" id="Q.AppInfoQuestion3_yes" name="Q.AppInfoQuestion3" value="Yes">
    <label for="Q.AppInfoQuestion3_yes">Yes</label></div>
  <div class="custom-radio"><input type="radio" id="Q.AppInfoQuestion3_no" name="Q.AppInfoQuestion3" value="No">
    <label for="Q.AppInfoQuestion3_no">No</label></div>
</div>
<button id="backBtn" type="button">Back</button>
<button id="saveAndContinueBtn" type="submit">Save &amp; Continue</button>"""

FIELDS = {
    "appInfoQuestion1": {"locator": "select[name='Q.AppInfoQuestion1']", "type": "select",
                         "autoGen": "convictedOfFelony"},
    "interestNo": {"locator": "body > div > div:nth-child(2) > label", "type": "button", "autoGen": "click"},
    "saveAndContinue": {"locator": "id=saveAndContinueBtn", "type": "button", "autoGen": "click"},
}


def pages_dir(workspace: Path) -> Path:
    return workspace / "Pages" / "SMOKE"


def test_from_pages_it_finds_the_page_reuses_its_fields_and_replaces_a_positional_locator(workspace, tmp_path):
    write(pages_dir(workspace) / "Apply" / "applicantInfoPage.json",
          {"titleLocator": "h1.page-header", "titleContains": "Applicant Info Questions", "fields": FIELDS})
    write(pages_dir(workspace) / "blankPage.json", {"fields": {}})
    with running_app(tmp_path) as url, sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1100})
        page.goto(url, wait_until="networkidle")
        open_generator(page, "Pages")
        page.get_by_text("blankPage", exact=True).first.click()
        expect(page.get_by_role("heading", name="blankPage", level=2)).to_be_visible()
        dialog = page.get_by_role("dialog", name="Add fields from pasted HTML")
        click_until(page.get_by_test_id("html-open"), lambda ms: expect(dialog).to_be_visible(timeout=ms), 60)
        dialog.get_by_test_id("html-input").fill(HTML)
        dialog.get_by_test_id("html-build").click()
        expect(dialog.get_by_test_id("html-match")).to_contain_text("looks like page applicantInfoPage")
        dialog.get_by_test_id("html-open-best").click()
        expect(page.get_by_role("heading", name="applicantInfoPage", level=2)).to_be_visible()
        expect(dialog.get_by_test_id("html-match")).to_contain_text("This is applicantInfoPage", timeout=30_000)
        rows = dialog.get_by_test_id("html-fields")
        expect(rows).to_contain_text("on applicantInfoPage as appInfoQuestion1")
        expect(rows).to_contain_text("on applicantInfoPage as interestNo")
        steps = dialog.get_by_test_id("html-steps").first
        expect(steps).to_contain_text('"appInfoQuestion1": null')
        expect(steps).to_contain_text('"interestNo": "click"')
        expect(steps).to_contain_text('"saveAndContinue": "click"')
        expect(steps).not_to_contain_text("commonAction")  # the page's own Save & Continue moves on
        dialog.get_by_label("Replace the locator of interestNo").click()
        dialog.get_by_test_id("html-add").click()
        expect(dialog).to_be_hidden()
        editor = page.get_by_role("region", name="Page editor")
        editor.get_by_role("button", name="Save").click()
        expect(editor.get_by_text("unsaved")).to_be_hidden()
        browser.close()
    fields = json.loads((pages_dir(workspace) / "Apply" / "applicantInfoPage.json").read_text(encoding="utf-8"))[
        "fields"]
    assert fields["interestNo"] == {"locator": "label[for='Q.AppInfoQuestion3_no']", "type": "button",
                                    "autoGen": "click"}
    assert fields["appInfoQuestion1"] == FIELDS["appInfoQuestion1"]
    new = [name for name in fields if name not in FIELDS]
    assert len(new) == 1 and fields[new[0]]["locator"] == "label[for='Q.AppInfoQuestion3_yes']"


def test_from_a_test_case_the_step_uses_the_existing_fields_and_new_ones_go_on_the_page(workspace, tmp_path):
    fields = {k: v for k, v in FIELDS.items() if k != "interestNo"}
    write(pages_dir(workspace) / "applicantInfoPage.json",
          {"titleLocator": "h1.page-header", "titleContains": "Applicant Info Questions", "fields": fields})
    suite = workspace / "Tests" / "SMOKE" / "MasterRegressionSuite" / "Apply.json"
    write(suite, {"testCases": [smoke_test("TC-APPLY-1")]})
    with running_app(tmp_path) as url, sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1100})
        page.goto(url, wait_until="networkidle")
        open_generator(page, "Test cases")
        page.get_by_text("TC-APPLY-1").first.click()
        editor = page.get_by_role("region", name="Test case editor")
        dialog = page.get_by_role("dialog", name="Add fields from pasted HTML")
        click_until(editor.get_by_test_id("html-open-test"), lambda ms: expect(dialog).to_be_visible(timeout=ms), 60)
        dialog.get_by_test_id("html-input").fill(HTML)
        dialog.get_by_test_id("html-build").click()
        expect(dialog.get_by_test_id("html-target")).to_contain_text("applicantInfoPage", timeout=30_000)
        steps = dialog.get_by_test_id("html-steps").first
        expect(steps).to_contain_text('"screen": "applicantInfoPage"')
        expect(steps).to_contain_text('"appInfoQuestion1": null')
        dialog.get_by_test_id("html-add-step").click()
        expect(dialog).to_be_hidden()
        expect(page.get_by_text("Save it in Pages, then Save the test")).to_be_visible()
        page.get_by_role("toolbar", name="Test case actions").get_by_role("button", name="Save").click()
        expect(editor.get_by_text("unsaved")).to_be_hidden()
        open_generator(page, "Pages")
        pages = page.get_by_role("region", name="Page editor")
        expect(pages.get_by_text("unsaved")).to_be_visible()
        pages.get_by_role("button", name="Save").click()
        expect(pages.get_by_text("unsaved")).to_be_hidden()
        browser.close()
    step = json.loads(suite.read_text(encoding="utf-8"))["testCases"][0]["steps"][1]
    assert step["screen"] == "applicantInfoPage"
    new = [name for name in step["formData"] if name not in fields]
    assert step["formData"]["appInfoQuestion1"] is None and step["formData"]["saveAndContinue"] == "click"
    assert len(new) == 1 and new[0].endswith("_No") and list(step["formData"])[-1] == "saveAndContinue"
    saved = json.loads((pages_dir(workspace) / "applicantInfoPage.json").read_text(encoding="utf-8"))["fields"]
    assert saved[new[0]] == {"locator": "label[for='Q.AppInfoQuestion3_no']", "type": "click"}
