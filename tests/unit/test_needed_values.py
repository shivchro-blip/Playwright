"""The saved values a test needs (utils/needed_values.py)."""
from __future__ import annotations

from utils.needed_values import needed_values

COMMON = {"Approve": {"steps": [
    {"screen": "Home", "formData": {"CUSTOMFIELD_SAVELISTFIELD": "username|user|(\\w+)"}},
    {"screen": "Search", "formData": {"CUSTOMFIELD_FILLFIELD": "InitAppID|SelectValue",
                                      "Table": "save|3|Assigned To|Assignee"}},
    {"screen": "Queue", "formData": {"Input": "DICT.Assignee", "Name": "DICT.username[1]",
                                     "CUSTOMFIELD_SEARCHREFRESH": "Filter|DICT.InitAppID|Cell|5"}}]}}


def test_only_what_is_read_and_not_saved_first_is_needed():
    steps = [{"commonAction": "Approve"}]
    assert needed_values(steps, COMMON, {}) == ["InitAppID"]
    assert needed_values(steps, COMMON, {}, have={"InitAppID": "NA-1"}) == []


def test_reused_tests_and_overrides_are_followed():
    reusable = {"Portal": {"steps": [{"screen": "Summary", "formData": {
        "CUSTOMFIELD_SAVEFIELD": "InitAppID|appID|(.*)"}}]},
        "Leap": {"steps": [{"commonAction": "Approve", "override": "Search|Note|DICT.Note"}]}}
    steps = [{"testCase": "Portal"}, {"testCase": "Leap"}]
    assert needed_values(steps, COMMON, reusable) == ["Note"]
    assert needed_values(steps[1:], COMMON, reusable) == ["InitAppID", "Note"]


def test_a_test_that_reuses_itself_ends():
    assert needed_values([{"testCase": "A"}], {}, {"A": {"steps": [{"testCase": "A"}]}}) == []
