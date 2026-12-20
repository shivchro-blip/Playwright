"""Kendo-style page end to end; both grids have an "Alpha" row, so only a field scoped "within" its grid hits the right
one."""
from __future__ import annotations

import json
from pathlib import Path

from tests.e2e.conftest import FIXTURES
from tests.e2e.test_runs import outcomes, run_and_wait
from webapp.services import html_page


def write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def test_a_page_built_from_kendo_html_runs_its_dropdowns_and_each_grids_rows(workspace: Path, tmp_path: Path):
    draft = html_page.build((FIXTURES / "site" / "kendo.html").read_text(encoding="utf-8"))
    page = {"path": "/kendo.html", **draft.page_json()}
    page["fields"]["Log"] = {"locator": "#log", "type": "text"}
    assert page["fields"]["FeesInformationView"]["within"] == "#fees-grid"
    assert page["fields"]["DocumentGridView"]["within"] == "app-document-grid .k-grid"
    write(workspace / "Pages" / "SMOKE" / "KendoPage.json", page)
    confirm = ["License Type=Wholesale", "County=Albany", "Endorsements=Beer; Endorsements=Cider",
               "Documents View Alpha/Bond/v", "Fees View 1/Alpha/10/v",
               "Documents tick Alpha/License/v; Documents tick Delta/Bond/v", "Fees filter=Gamma",
               "Fees open 3/Gamma/30/v"]
    form = {"LicenseTypeDropdown": "Wholesale", "CountyDropdown": "Albany", "EndorsementsDropdown": ["Beer", "Cider"],
            "DocumentGridView": "Alpha && Bond",
            "FeesInformationView": "DICT.feeRow",  # "Alpha" is on both grids: this is the Fees grid's
            "DocumentGridSelectRow": ["Alpha", "Delta"],
            "CUSTOMFIELD_SAVEFIELD": "fee|FeesInformationFee|",
            # typed into the Fees grid's filter (the Documents grid's comes first on the page), confirmed by the row
            "CUSTOMFIELD_SEARCHREFRESH": "FeesInformationNameFilter|Gamma|FeesInformationNameLink|2",
            "FeesInformationNameLink": "Gamma"}
    for n, text in enumerate(confirm):
        form["CUSTOMFIELD_CONFIRMTEXT" + "|" * n] = f"Log|{text}"
    write(workspace / "Tests" / "SMOKE" / "MasterRegressionSuite" / "Kendo.json", {"testCases": [
        {"testCaseID": "TC-KENDO-1", "system": "SMOKE", "module": "kendo", "tags": ["kendo"], "steps": [
            {"screen": "SmokeHome", "formData": {"searchBox": "Alpha", "CUSTOMFIELD_SAVEFIELD": "feeRow|searchBox|"}},
            {"screen": "KendoPage", "formData": form},
            {"screen": "SmokeHome", "formData": {"CUSTOMFIELD_FILLFIELD": "fee|searchBox"}}]}]})
    run = run_and_wait(workspace, tmp_path, tags=["kendo"])
    log = "\n".join(run.log)
    assert outcomes(run) == {"TC-KENDO-1": "passed"}, log[-6000:]
