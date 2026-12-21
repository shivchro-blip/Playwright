"""A "type": "number" field: the value is typed in (into the input inside a wrapping component too), and a field
with no value is left as the page shows it."""
from __future__ import annotations

import json
from pathlib import Path

from tests.e2e.test_runs import outcomes, run_and_wait


def write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def test_number_fields_are_typed_and_an_empty_one_is_kept(workspace: Path, tmp_path: Path):
    write(workspace / "Pages" / "SMOKE" / "NumbersPage.json", {
        "path": "/numbers.html", "titleLocator": ".page-header", "titleContains": "Numbers",
        "fields": {"ext": {"locator": "#ext", "type": "number"},
                   "kept": {"locator": "#kept", "type": "number"},
                   "amount": {"locator": "amount-box", "type": "number"},
                   "saveAndContinue": {"locator": "id=saveAndContinueBtn", "type": "button"},
                   "Log": {"locator": "#log", "type": "text"}}})
    write(workspace / "Tests" / "SMOKE" / "MasterRegressionSuite" / "Numbers.json", {"testCases": [
        {"testCaseID": "TC-NUMBERS-1", "system": "SMOKE", "module": "numbers", "tags": ["numbers"], "steps": [
            {"screen": "NumbersPage", "formData": {
                "ext": "123", "kept": None, "amount": 1500, "saveAndContinue": "click",
                "CUSTOMFIELD_CONFIRMTEXT": "Log|saved: ext=123; kept=42; amount=1500"}}]}]})
    run = run_and_wait(workspace, tmp_path, tags=["numbers"])
    log = "\n".join(run.log)
    assert outcomes(run) == {"TC-NUMBERS-1": "passed"}, log[-6000:]
    assert "'kept' has no value in the test: left as it is" in log
