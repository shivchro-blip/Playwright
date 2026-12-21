"""An upload table with a row per document: a fileChooserDocument field with "all": true fills every row."""
from __future__ import annotations

import json
from pathlib import Path

from tests.e2e.test_runs import outcomes, run_and_wait

ROWS = "button[id$='_AddButton']:not([id='documentType_File_AddButton'])"


def write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def run_upload(workspace: Path, tmp_path: Path, locator: str, every: bool):
    doc = tmp_path / "permit.txt"
    doc.write_text("a document", encoding="utf-8")
    field = {"locator": locator, "type": "fileChooserDocument", "autoGen": "document"}
    if every:
        field["all"] = True
    write(workspace / "Pages" / "SMOKE" / "UploadPage.json", {
        "path": "/upload.html", "titleLocator": ".page-header", "titleContains": "Document Upload",
        "errorLocators": ["label.error"], "errorContains": ["is required"],
        "fields": {"requiredDocs": field,
                   "saveAndContinue": {"locator": "id=saveAndContinueBtn", "type": "button"},
                   "Log": {"locator": "#log", "type": "text"}}})
    write(workspace / "Tests" / "SMOKE" / "MasterRegressionSuite" / "Upload.json", {"testCases": [
        {"testCaseID": "TC-UPLOAD-1", "system": "SMOKE", "module": "upload", "tags": ["upload"], "steps": [
            {"screen": "UploadPage", "formData": {
                "requiredDocs": doc.as_posix(), "saveAndContinue": "click",
                "CUSTOMFIELD_CONFIRMTEXT": "Log|saved: TTB Permit=permit.txt; Miscellaneous Document=permit.txt; "
                                           "extra=none"}}]}]})
    return run_and_wait(workspace, tmp_path, tags=["upload"])


def test_every_document_row_gets_the_file_and_the_page_moves_on(workspace: Path, tmp_path: Path):
    run = run_upload(workspace, tmp_path, ROWS, every=True)
    log = "\n".join(run.log)
    assert outcomes(run) == {"TC-UPLOAD-1": "passed"}, log[-6000:]
    assert "uploaded through TTB Permit_AddButton" in log and "uploaded through Miscellaneous Document_AddButton" in log


def test_one_row_only_leaves_the_required_one_empty_and_the_page_says_so(workspace: Path, tmp_path: Path):
    run = run_upload(workspace, tmp_path, "button[id='Miscellaneous Document_AddButton']", every=False)
    assert outcomes(run) == {"TC-UPLOAD-1": "failed"}
    assert "TTB Permit is required" in "\n".join(run.log)
