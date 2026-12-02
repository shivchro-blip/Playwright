"""tools/capture_pages.py: pages captured from a live browser become page objects and generic test steps."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("capture_pages", ROOT / "tools" / "capture_pages.py")
capture_pages = importlib.util.module_from_spec(spec)
sys.modules["capture_pages"] = capture_pages  # dataclasses look the module up
spec.loader.exec_module(capture_pages)


@pytest.fixture
def settings(tmp_path: Path) -> "capture_pages.Settings":
    return capture_pages.Settings(tmp_path / "workspace", "ACME", "Forms", "ACM100", "TC_ACME_ACM100_001")


@pytest.fixture
def page(site_url: str):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(f"{site_url}/capture_form.html")
        yield page
        browser.close()


def test_a_page_becomes_a_page_object_and_generic_steps(page, settings):
    page.get_by_label("Yes").check(force=True)  # answered the way the test should
    page.get_by_text("I attest").click()
    result = capture_pages.capture(page, settings)
    assert result.name == "Forms_CompanyProfile"
    assert result.steps == [
        {"screen": "Forms_CompanyProfile", "formData": {
            "HasParent_Yes": "click", "FirstName": None, "Staff": None, "Region": "index=2",
            "BookAddr": "Other", "ContactID": "click", "Attest": "click"}},
        {"commonAction": "Validate address"},
        {"commonAction": "Save and continue"}]
    pom = settings.workspace / "Pages/ACME/Forms/Forms_CompanyProfile.json"
    fields = json.loads(pom.read_text(encoding="utf-8"))["fields"]
    assert fields["Staff"]["autoGen"] == "getIntBetween(1, 6)"  # no rule fits "Number of staff": a guess, reported
    assert fields["ContactID"]["locator"].endswith("tbody tr:first-child label.radio_label")  # first row, no data
    assert fields["UsePhysicalAddress"] == {"locator": "button:text-is('Use Physical Address')", "type": "click"}
    assert "Locked" not in fields and "LockedValue" not in fields and "ParentName" not in fields  # disabled / hidden
    assert any("Staff" in n and "getIntBetween(1, 6)" in n for n in result.notes)


def test_an_unticked_box_and_an_unanswered_question_default_sensibly(page, settings):
    result = capture_pages.capture(page, settings)
    form = result.steps[0]["formData"]
    assert form["HasParent_No"] == "click" and "Attest" not in form  # no answer given: No; the box stays untouched


def test_the_steps_go_into_the_test_case_and_can_be_undone(page, settings):
    capture_pages.capture(page, settings)
    first = json.loads(settings.test_path.read_text(encoding="utf-8"))["testCases"][0]
    assert first["testCaseID"] == "TC_ACME_ACM100_001"
    assert first["tags"] == ["ACME", "ACM100", "smoke", "TC_ACME_ACM100_001"]
    assert len(first["steps"]) == 3
    capture_pages.capture(page, settings)  # a second capture appends after the first
    assert len(json.loads(settings.test_path.read_text(encoding="utf-8"))["testCases"][0]["steps"]) == 6
    capture_pages.drop_steps(settings, 3)
    assert len(json.loads(settings.test_path.read_text(encoding="utf-8"))["testCases"][0]["steps"]) == 3


def test_an_existing_page_object_is_never_overwritten(page, settings):
    pom = settings.workspace / "Pages" / "ACME" / "Other" / "Forms_CompanyProfile.json"
    pom.parent.mkdir(parents=True)
    pom.write_text(json.dumps({"fields": {"FirstName": {"locator": "#mine", "type": "text"}}}), encoding="utf-8")
    result = capture_pages.capture(page, settings)
    fields = json.loads(pom.read_text(encoding="utf-8"))["fields"]
    assert fields["FirstName"]["locator"] == "#mine" and "Region" in fields  # kept, and the new ones added
    assert result.pom_path == pom and not (settings.workspace / "Pages/ACME/Forms/Forms_CompanyProfile.json").exists()
    assert any("FirstName" in n and "kept the existing" in n for n in result.notes)


def test_fill_puts_generated_values_on_the_page_but_never_moves_on(page, settings):
    from utils.rand_gen import RandGen
    rules = ROOT / "workspace" / "Data" / "rand_gen_rules.json"
    settings.fill = True
    result = capture_pages.capture(page, settings, rand=RandGen(str(rules), str(rules.parent)))
    assert page.locator("#fn").input_value() and page.locator("#sf").input_value().isdigit()
    assert page.locator("#rg").input_value() == "N" and page.locator("#ba").input_value() == "0"
    assert page.locator("#boolRadioN_hp").is_checked() and page.locator("#radio_label_input_select_1_a").is_checked()
    assert page.url.endswith("capture_form.html") and result.steps  # still on the page: no Save & Continue clicked


def test_a_page_with_no_heading_needs_a_name(page, settings):
    page.evaluate("document.querySelector('.page-header').remove()")
    result = capture_pages.capture(page, settings)
    assert result.steps == [] and any("no heading" in n for n in result.notes)
    named = capture_pages.capture(page, settings, name="MyPage")
    assert named.steps and (settings.workspace / "Pages/ACME/Forms/Forms_MyPage.json").exists()


def test_more_shown_on_the_same_page_joins_its_step(page, settings):
    first = capture_pages.capture(page, settings)
    assert "ParentName" not in first.steps[0]["formData"]  # hidden until the answer reveals it
    page.evaluate("document.querySelector('[data-opaid=g9]').style.display = 'block'")  # the person answered Yes
    more = capture_pages.capture(page, settings, merge=(first.name, len(first.steps)))
    assert more.steps[0]["formData"]["ParentName"] is None and list(more.steps[0]["formData"])[-1] == "ParentName"
    steps = json.loads(settings.test_path.read_text(encoding="utf-8"))["testCases"][0]["steps"]
    assert len(steps) == 3  # still one screen step, the address validation and the common action
    pom = settings.workspace / "Pages/ACME/Forms/Forms_CompanyProfile.json"
    assert "ParentName" in json.loads(pom.read_text(encoding="utf-8"))["fields"]


def test_the_prompt_loop_captures_undoes_and_quits(site_url, settings, monkeypatch, capsys):
    monkeypatch.setenv("CAPTURE_PAGES_HEADLESS", "1")
    answers = iter(["", "u", "", "m", "q"])  # capture, undo it, capture again, "more shown" (nothing new), quit
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    assert capture_pages.run(settings, f"{site_url}/capture_form.html") == 0
    steps = json.loads(settings.test_path.read_text(encoding="utf-8"))["testCases"][0]["steps"]
    assert [s.get("screen") or s["commonAction"] for s in steps] == [
        "Forms_CompanyProfile", "Validate address", "Save and continue"]
    out = capsys.readouterr().out
    assert "removed the steps of the last capture" in out and "check_pom.py" in out


def test_page_names_start_with_the_folder_unless_told_not_to(page, settings):
    assert capture_pages.screen_name(settings, "Heading") == "Forms_Heading"
    assert capture_pages.screen_name(settings, "Forms_Heading") == "Forms_Heading"  # never twice
    settings.prefix = False
    assert capture_pages.capture(page, settings).name == "CompanyProfile"
