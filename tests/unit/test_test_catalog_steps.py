"""The steps of one test case, for the popup in the Tests table of the Control tab."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from webapp.services.test_catalog import FIELDS_SHOWN, TestCatalogService

CASE = {"testCaseID": "TC-1", "tags": ["t"], "steps": [
    {"screen": "Login", "formData": {"user": "ENV.USER", "password": "ENV.PASS"}},
    {"commonAction": "Save and continue"},
    {"testCase": "Reusable-1"},
    {"API_REQUEST": "createUser"},
    {"screen": "Many", "formData": {f"f{i}": "x" for i in range(FIELDS_SHOWN + 3)}},
    {"screen": "Acts", "do": [{"field": "a", "click": True}, {"field": "b", "value": "v"}, {"field": "a"}]},
    {"screen": "Empty"},
]}


def service(tmp_path: Path) -> TestCatalogService:
    folder = tmp_path / "Tests" / "SYS" / "MasterRegressionSuite" / "Sub"
    folder.mkdir(parents=True)
    (folder / "one.json").write_text(json.dumps({"testCases": [CASE, {"testCaseID": "TC-2", "steps": []}]}),
                                     encoding="utf-8")
    (folder / "broken.json").write_text("{not json", encoding="utf-8")
    return TestCatalogService(tmp_path)


def test_a_test_cases_steps_are_listed_with_what_each_is_and_the_fields_it_fills(tmp_path):
    rows = service(tmp_path).steps_of("SYS", "Sub/one.json", "TC-1")
    assert [r["n"] for r in rows] == list(range(1, 8))
    assert [(r["kind"], r["label"]) for r in rows[:4]] == [
        ("page", "Login"), ("common", "Save and continue"), ("test", "Reusable-1"), ("api", "createUser")]
    assert rows[0]["fields"] == ["user", "password"]  # the names only, never the values
    assert rows[1]["fields"] == []
    assert rows[4]["fields"][:FIELDS_SHOWN] == [f"f{i}" for i in range(FIELDS_SHOWN)]
    assert rows[4]["fields"][-1] == "+3 more"
    assert rows[5]["fields"] == ["a", "b"]  # fields of a "do" list, once each
    assert rows[6] == {"n": 7, "kind": "page", "label": "Empty", "fields": []}


def test_a_test_case_without_steps_is_an_empty_list(tmp_path):
    assert service(tmp_path).steps_of("SYS", "Sub/one.json", "TC-2") == []


@pytest.mark.parametrize("system, rel, test_id, message", [
    ("SYS", "Sub/one.json", "TC-9", "no longer in"),
    ("SYS", "Sub/broken.json", "TC-1", "Could not read"),
    ("SYS", "Sub/missing.json", "TC-1", "not a test file"),
    ("SYS", "../../../etc/passwd", "TC-1", "not a test file"),
    ("SYS", "Sub/../../one.json", "TC-1", "not a test file"),
    ("SYS", "Sub/one.txt", "TC-1", "not a test file"),
    ("..", "Sub/one.json", "TC-1", "Unknown system"),
    ("", "Sub/one.json", "TC-1", "Unknown system"),
])
def test_what_cannot_be_read_is_said_not_raised_as_a_crash(tmp_path, system, rel, test_id, message):
    with pytest.raises(ValueError, match=message):
        service(tmp_path).steps_of(system, rel, test_id)
