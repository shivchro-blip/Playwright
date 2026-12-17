"""Engine defects found in the audit, on real runs against the local page: a loop count saved by an earlier step,
an override whose value has a "|", a test case with no "module", and a test file the runner can't read."""
from __future__ import annotations

import json
from pathlib import Path

from tests.e2e.test_runs import outcomes, run_and_wait

SUITE = Path("Tests") / "SMOKE" / "MasterRegressionSuite"


def write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")


def test_loop_from_a_saved_value_an_override_with_a_pipe_and_no_module(workspace: Path, tmp_path: Path):
    write(workspace / "Tests" / "com" / "commonActions.json", {"commonActions": {
        "Type note": {"steps": [{"screen": "SmokeHome", "formData": {"notes": "looped"}}]}}})
    write(workspace / SUITE / "Engine.json", {"testCases": [
        {"testCaseID": "TC-ENGINE-LOOP", "system": "SMOKE", "env": "dev", "module": "engine", "tags": ["engine"],
         "steps": [
             # the count is saved from the page, so it is text: "loop": "DICT.times" was range("2"), a TypeError
             {"screen": "SmokeHome", "formData": {"searchBox": "2", "CUSTOMFIELD_SAVEFIELD": "times|searchBox|"}},
             {"commonAction": "Type note", "loop": "DICT.times"},
             # everything after the second "|" is the value, as if written in formData ("a|DICT.b" fills "a b"):
             # was "too many values to unpack"
             {"commonAction": "Type note", "override": "SmokeHome|notes|left|DICT.times"}]},
        {"testCaseID": "TC-ENGINE-NOMODULE", "system": "SMOKE", "env": "dev", "tags": ["engine"],  # was KeyError
         "steps": [{"screen": "SmokeHome", "formData": {"searchBox": "no module"}}]}]})
    run = run_and_wait(workspace, tmp_path, tags=["engine"])
    log = "\n".join(run.log)
    assert outcomes(run) == {"TC-ENGINE-LOOP": "passed", "TC-ENGINE-NOMODULE": "passed"}, log[-4000:]
    assert log.count("Filled 'notes' with 'looped'") == 2  # the saved "2"
    assert "Filled 'notes' with 'left 2'" in log


def test_a_broken_test_file_fails_on_its_own_and_the_other_tests_still_run(workspace: Path, tmp_path: Path):
    write(workspace / SUITE / "Broken.json", '{"testCases": [')  # a file saved half-way
    write(workspace / SUITE / "NoId.json", {"testCases": [{"tags": ["smoke"], "steps": [{"screen": "SmokeHome"}]}]})
    run = run_and_wait(workspace, tmp_path, tags=["smoke"])
    log = "\n".join(run.log)
    got = outcomes(run)  # before: the suite stopped while loading, and no test ran at all
    assert got.get("TC-SMOKE-001-Search") == "passed" and got.get("TC-SMOKE-002-NotesAutoGen") == "passed", log[-4000:]
    problems = {k: v for k, v in got.items() if k.startswith(("Broken.json", "NoId.json"))}
    assert sorted(problems) == ["Broken.json#1", "NoId.json#2"] and set(problems.values()) == {"failed"}, got
    assert "Test file Broken.json: not valid JSON" in log
    assert "Test file NoId.json: test case #1 has no testCaseID" in log


def bom(path: Path) -> None:
    """Save the file again with a byte order mark, as some Windows editors do (the web app reads such files)."""
    path.write_text(path.read_text(encoding="utf-8-sig"), encoding="utf-8-sig")


def test_files_saved_with_a_byte_order_mark_run(workspace: Path, tmp_path: Path):
    write(workspace / "Tests" / "com" / "commonActions.json", {"commonActions": {
        "Search": {"steps": [{"screen": "SmokeHome", "formData": {"searchBox": "from a BOM file"}}]}}})
    write(workspace / SUITE / "Bom.json", {"testCases": [{
        "testCaseID": "TC-BOM", "system": "SMOKE", "env": "dev", "module": "m", "tags": ["bom"],
        "steps": [{"screen": "SmokeHome", "formData": {"notes": "page file with a BOM"}},
                  {"commonAction": "Search"}]}]})
    for path in (workspace / "Data" / "systemData.json", workspace / "Pages" / "SMOKE" / "SmokeHome.json",
                 workspace / "Tests" / "com" / "commonActions.json", workspace / SUITE / "Bom.json"):
        bom(path)
    run = run_and_wait(workspace, tmp_path, tags=["bom"])
    log = "\n".join(run.log)  # before: systemData.json stopped the suite while loading ("Unexpected UTF-8 BOM")
    assert outcomes(run) == {"TC-BOM": "passed"}, log[-4000:]
    assert "Filled 'notes' with 'page file with a BOM'" in log and "Filled 'searchBox' with 'from a BOM file'" in log


def test_a_reusable_test_signs_in_to_its_own_environment(workspace: Path, tmp_path: Path):
    system_file = workspace / "Data" / "systemData.json"
    data = json.loads(system_file.read_text(encoding="utf-8"))
    dev = data["systems"]["SMOKE"]["dev"]
    # a system that has only "qa": the run's environment (dev) does not exist there, so the test's own env is used
    data["systems"]["OTHER"] = {"qa": {"base_url": dev["base_url"] + "/forms.html",
                                       "logged_in_check": "h1:has-text('Authoring page')"}}
    write(system_file, data)
    write(workspace / "Pages" / "OTHER" / "QaForms.json", {"fields": {  # no "path": the page sign-in opened
        "member": {"locator": "input.member", "index": 0, "type": "text"}}})
    write(workspace / SUITE / "Nested.json", {"testCases": [
        {"testCaseID": "TC-QA-PART", "system": "OTHER", "env": "qa", "module": "m", "tags": ["qa-only"],
         "steps": [{"screen": "QaForms", "formData": {"member": "from qa"}}]},
        {"testCaseID": "TC-USES-QA", "system": "SMOKE", "env": "dev", "module": "m", "tags": ["nested-env"],
         "steps": [{"screen": "SmokeHome", "formData": {"searchBox": "dev first"}}, {"testCase": "TC-QA-PART"}]}]})
    run = run_and_wait(workspace, tmp_path, tags=["nested-env"])
    log = "\n".join(run.log)  # before: the reusable test signed in to dev (the page without "member") and failed
    assert outcomes(run) == {"TC-USES-QA": "passed"}, log[-4000:]
    assert "Filled 'searchBox' with 'dev first'" in log and "Filled 'member' with 'from qa'" in log
