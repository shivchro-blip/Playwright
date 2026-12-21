"""tools/html_to_step.py: from a page's HTML to a test step with the fields that are on it."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("html_to_step", ROOT / "tools" / "html_to_step.py")
html_to_step = importlib.util.module_from_spec(spec)
spec.loader.exec_module(html_to_step)

HTML = """<h1 class="page-header">Applicant Info Questions</h1>
<select name="Q1"><option value="">Select</option><option value="1">No</option></select>
<input type="radio" id="Q3_yes" name="Q3" value="Yes"><label for="Q3_yes">Yes</label>
<input type="radio" id="Q3_no" name="Q3" value="No"><label for="Q3_no">No</label>
<div data-hidden="1"><input name="License"></div>
<input name="Notes" aria-label="Notes">
<input name="Extra" aria-label="Something new">
<button id="backBtn" type="button">Back</button>
<button id="saveBtn" type="submit">Save &amp; Continue</button>"""


def write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def test_the_step_lists_the_fields_on_the_html_and_the_report_says_what_was_left_out(tmp_path, capsys):
    pages = tmp_path / "Pages" / "SYS"
    write(pages / "Apply" / "questionsPage.json", {"titleLocator": ".page-header", "titleContains": "Applicant Info",
          "fields": {
              "q1": {"locator": "select[name='Q1']", "type": "select", "autoGen": "convictedOfFelony"},
              "q3No": {"locator": "label[for='Q3_no']", "type": "button", "autoGen": "click"},
              "q3Yes": {"locator": "label[for='Q3_yes']", "type": "button", "autoGen": "click"},
              "license": {"locator": "input[name='License']", "type": "fill", "autoGen": "recordnum"},
              "notes": {"locator": "input[name='Notes']", "type": "fill", "autoGen": None},
              "gone": {"locator": "#nowhere", "type": "fill", "autoGen": "x"},
              "save": {"locator": "id=saveBtn", "type": "button", "autoGen": "click"}}})
    write(pages / "otherPage.json", {"titleLocator": ".page-header", "titleContains": "Something Else",
                                     "fields": {"q1": {"locator": "select[name='Q1']", "type": "select"}}})
    (tmp_path / "in.html").write_text(HTML, encoding="utf-8")

    code = html_to_step.main([str(tmp_path / "in.html"), "--system", "SYS", "--workspace", str(tmp_path)])
    out, err = capsys.readouterr()
    assert code == 0
    assert out.strip() == ('{ "screen": "questionsPage", "formData": '
                           '{ "q1": null, "q3No": null, "notes": null, "save": "click" } }')
    assert "Page: questionsPage (its title matches" in err
    assert "q3Yes and q3No answer the same question (Q3); kept q3No" in err
    assert "hidden (shown after another answer):\n  license" in err
    assert "not on this HTML:\n  gone" in err
    assert "Has no autoGen: put the value in the step:\n  notes" in err
    assert "[name='Extra'] 'Something new'" in err and "#backBtn 'Back'" in err
    assert "Q3_yes" not in err.split("no field in the page object")[1]  # the question is answered


def test_a_named_page_is_used_and_an_unknown_one_is_refused(tmp_path, capsys):
    write(tmp_path / "Pages" / "SYS" / "aPage.json", {"fields": {"save": {"locator": "id=saveBtn", "type": "button"}}})
    (tmp_path / "in.html").write_text(HTML, encoding="utf-8")
    args = [str(tmp_path / "in.html"), "--system", "SYS", "--workspace", str(tmp_path)]
    assert html_to_step.main([*args, "--page", "aPage"]) == 0
    assert capsys.readouterr().out.strip() == '{ "screen": "aPage", "formData": { "save": "click" } }'
    assert html_to_step.main([*args, "--page", "nope"]) == 1
    assert "No page 'nope'" in capsys.readouterr().err
