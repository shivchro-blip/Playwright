"""Engine defects found in the audit, each pinned by a test: test files the runner can't read, DICT values in API
requests, the context log, and CUSTOMFIELD_SAVEFIELD regexes."""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

import pytest

from utils import api_helper, test_data_loader
from utils.context_manager import MASK, ContextManager
from utils.custom_field_helper import customField_SaveField_CreateAction


# ───────────── test files: one bad file must not stop the others ─────────────

def write(path: Path, text: str, encoding: str = "utf-8") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding=encoding)
    return path


def case(tid: str | None, tags=("smoke",)) -> dict:
    data = {"system": "S", "tags": list(tags), "steps": [{"screen": "Home", "formData": {"q": "x"}}]}
    if tid is not None:
        data["testCaseID"] = tid
    return data


def test_a_file_saved_with_a_bom_reads_like_one_without(tmp_path: Path):
    path = write(tmp_path / "a.json", json.dumps({"testCases": [case("TC-1")]}), encoding="utf-8-sig")
    cases, problems = test_data_loader.read_test_cases(str(path))
    assert [c["testCaseID"] for c in cases] == ["TC-1"] and problems == []


@pytest.mark.parametrize("text, problem", [
    ('{"testCases": [', "not valid JSON"),
    ("[]", '"testCases" list'),
    ('{"testCases": {"a": 1}}', '"testCases" list'),
])
def test_an_unreadable_file_gives_no_cases_and_says_why(tmp_path: Path, text: str, problem: str):
    cases, problems = test_data_loader.read_test_cases(str(write(tmp_path / "bad.json", text)))
    assert cases == [] and len(problems) == 1 and problem in problems[0]


def test_a_case_without_an_id_is_left_out_with_a_problem(tmp_path: Path):
    path = write(tmp_path / "a.json", json.dumps({"testCases": [case("TC-1"), case(None), "oops"]}))
    cases, problems = test_data_loader.read_test_cases(str(path))
    assert [c["testCaseID"] for c in cases] == ["TC-1"]
    assert problems == ["test case #2 has no testCaseID", "test case #3 is not an object"]


def test_the_folder_loader_keeps_going_past_a_broken_file(tmp_path: Path):
    suite = tmp_path / "S" / "MasterRegressionSuite"
    write(suite / "good.json", json.dumps({"testCases": [case("TC-GOOD")]}))
    write(suite / "sub" / "broken.json", '{"testCases": [')
    write(suite / "noid.json", json.dumps({"testCases": [case(None)]}))
    cases = test_data_loader.load_test_cases_from_folder(str(tmp_path / "S"), ["smoke"])
    assert [c["testCaseID"] for c in cases] == ["TC-GOOD"]
    problems = dict(test_data_loader.LOAD_ERRORS)
    assert set(problems) == {"sub/broken.json", "noid.json"}
    assert "not valid JSON" in problems["sub/broken.json"] and "no testCaseID" in problems["noid.json"]
    # a second load reports its own problems, not the first one's again
    os.remove(suite / "sub" / "broken.json")
    test_data_loader.load_test_cases_from_folder(str(tmp_path / "S"), ["smoke"])
    assert [name for name, _ in test_data_loader.LOAD_ERRORS] == ["noid.json"]


def test_the_reusable_loader_skips_a_case_without_an_id(tmp_path: Path, monkeypatch):
    write(tmp_path / "Tests" / "S" / "MasterRegressionSuite" / "a.json",
          json.dumps({"testCases": [case("TC-1"), case(None)]}))
    monkeypatch.setattr(test_data_loader, "workspaceDir", str(tmp_path))
    assert [c["testCaseID"] for c in test_data_loader.load_all_test_cases(None)] == ["TC-1"]


# ───────────── API_REQUEST: DICT values ─────────────

class FakeDict:
    def __init__(self, **values):
        self.values = dict(values)

    def get(self, key):
        return self.values.get(key)

    def set(self, key, value):
        self.values[key] = value


class FakeResponse:
    status_code = 200
    text = '{"id": 7}'

    def raise_for_status(self):
        pass

    def json(self):
        return {"id": 7}


@pytest.fixture
def sent(monkeypatch):
    calls = []

    def post(url, **kwargs):
        calls.append(("POST", url, kwargs))
        return FakeResponse()

    def get(url, **kwargs):
        calls.append(("GET", url, kwargs))
        return FakeResponse()

    monkeypatch.setattr(api_helper.requests, "post", post)
    monkeypatch.setattr(api_helper.requests, "get", get)
    monkeypatch.setenv("envConfig", "dev")
    return calls


def endpoints(monkeypatch, **endpoint):
    monkeypatch.setattr(api_helper, "load_api_endpoints", lambda: {"create": endpoint})


def test_dict_values_in_the_body_are_the_saved_values(monkeypatch, sent):
    endpoints(monkeypatch, method="POST", url="https://api.test/items", body={"owner": "DICT.owner", "n": 1})
    asyncio.run(api_helper.run_api_request("create", FakeDict(owner="ann")))
    method, url, kwargs = sent[0]
    assert kwargs["json"] == {"owner": "ann", "n": 1}  # was None: the lookup kept the "DICT." prefix


def test_a_dict_url_is_the_saved_url(monkeypatch, sent):
    endpoints(monkeypatch, method="GET", url="DICT.itemUrl")
    asyncio.run(api_helper.run_api_request("create", FakeDict(itemUrl="https://api.test/items/7")))
    assert sent[0][1] == "https://api.test/items/7"  # was "URL is invalid or empty"


def test_a_dict_body_value_that_was_never_saved_fails_instead_of_sending_null(monkeypatch, sent):
    endpoints(monkeypatch, method="POST", url="https://api.test/items", body={"owner": "DICT.owner"})
    with pytest.raises(ValueError, match="DICT.owner"):
        asyncio.run(api_helper.run_api_request("create", FakeDict()))
    assert sent == []


def test_requests_have_a_timeout(monkeypatch, sent):
    endpoints(monkeypatch, method="POST", url="https://api.test/items")
    asyncio.run(api_helper.run_api_request("create", FakeDict()))
    endpoints(monkeypatch, method="GET", url="https://api.test/items", timeout=5)
    asyncio.run(api_helper.run_api_request("create", FakeDict()))
    assert [kwargs["timeout"] for _, _, kwargs in sent] == [api_helper.DEFAULT_TIMEOUT, 5]


# ───────────── the context log ─────────────

@pytest.fixture
def context(tmp_path: Path, monkeypatch) -> ContextManager:
    monkeypatch.chdir(tmp_path)  # the log is written under ./logs
    cm = ContextManager()
    cm.start_root("TC-LOG")
    return cm


def log_of(cm: ContextManager) -> list[dict]:
    return json.loads(Path(cm.log_file_path).read_text(encoding="utf-8"))["log"]


def test_tokens_and_passwords_are_not_written_to_the_log(context: ContextManager):
    context.set("authToken", "eyJhbGciOi.secret")
    context.set("userPassword", "hunter2")
    context.set("applicationId", "A-1")
    assert context.get("authToken") == "eyJhbGciOi.secret"  # the test still gets the real value
    text = Path(context.log_file_path).read_text(encoding="utf-8")
    assert "eyJhbGciOi" not in text and "hunter2" not in text and "A-1" in text
    assert [e["value"] for e in log_of(context)][:2] == [MASK, MASK]


def test_a_value_json_cannot_hold_does_not_break_the_log(context: ContextManager):
    context.set("a", "1")
    context.set("b", {1, 2})  # a set: before, this left a half-written file and every later entry was lost
    context.set("c", "3")
    assert [(e["key"], e["value"]) for e in log_of(context)] == [("a", "1"), ("b", "{1, 2}"), ("c", "3")]


def test_the_log_names_the_code_that_used_the_value(context: ContextManager):
    def save_application_id():
        context.set("applicationId", "A-1")

    save_application_id()
    entry = log_of(context)[-1]
    assert entry["caller"] == {"function": "save_application_id", "file": "test_engine_robustness.py",
                               "line": entry["caller"]["line"]} and entry["caller"]["line"] > 0


# ───────────── CUSTOMFIELD_SAVEFIELD ─────────────

POM = {"appId": {"locator": "#app-id", "type": "text"}}


def test_savefield_regex_may_contain_a_pipe():
    action = asyncio.run(customField_SaveField_CreateAction(POM, r"appId|appId|ID: (\d+|N/A)"))
    assert (action["value"], action["field"], action["regex"]) == ("appId", "appId", r"ID: (\d+|N/A)")


def test_savefield_without_a_regex_saves_the_text():
    action = asyncio.run(customField_SaveField_CreateAction(POM, "appId|appId"))
    assert (action["value"], action["field"], action["regex"]) == ("appId", "appId", "")


# ───────────── failure screenshots: in the run's own folder ─────────────

class ShotPage:
    async def screenshot(self, path: str, full_page: bool = False) -> None:
        Path(path).write_bytes(b"\x89PNG")

    async def content(self) -> str:
        return "<html></html>"

    url = "https://site.test/form"


@pytest.mark.parametrize("run_dir", [True, False])
def test_failure_screenshots_go_to_the_run_folder_when_there_is_one(tmp_path: Path, monkeypatch, run_dir: bool):
    from utils.errors import attach_allure_failure_details
    monkeypatch.chdir(tmp_path)  # a command-line run: ./reports
    if run_dir:
        monkeypatch.setenv("runDir", str(tmp_path / "runs" / "r1"))
    else:
        monkeypatch.delenv("runDir", raising=False)
    asyncio.run(attach_allure_failure_details(ShotPage(), name="Step Failure"))
    shots = list(tmp_path.rglob("Step Failure_*.png"))
    expected = tmp_path / "runs" / "r1" / "screenshots" if run_dir else tmp_path / "reports" / "screenshots"
    assert [p.parent for p in shots] == [expected]  # before: always ./reports, shared by every run


# ───────────── async code never blocks the event loop with time.sleep ─────────────

def test_no_blocking_sleep_inside_async_functions():
    import ast
    root = Path(__file__).resolve().parents[2]
    found = []
    for path in [*root.joinpath("utils").rglob("*.py"), *root.joinpath("webapp").rglob("*.py"),
                 *root.joinpath("pages").rglob("*.py"), root / "tests" / "dynamic_test_suite.py"]:
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))  # as Python reads source: a BOM is fine
        for fn in ast.walk(tree):
            if isinstance(fn, ast.AsyncFunctionDef):
                for node in ast.walk(fn):
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                            and node.func.attr == "sleep" and isinstance(node.func.value, ast.Name) \
                            and node.func.value.id == "time":
                        found.append(f"{path.relative_to(root)}:{node.lineno} in {fn.name}()")
    assert found == []  # before: utils/auth_helper.py login_if_needed() stopped Playwright for 2 s


@pytest.mark.parametrize("run_dir", [True, False])
def test_the_context_log_goes_to_the_run_folder_when_there_is_one(tmp_path: Path, monkeypatch, run_dir: bool):
    monkeypatch.chdir(tmp_path)
    if run_dir:
        monkeypatch.setenv("runDir", str(tmp_path / "runs" / "r1"))
    else:
        monkeypatch.delenv("runDir", raising=False)
    cm = ContextManager()
    cm.start_root("TC-1")
    expected = tmp_path / "runs" / "r1" / "logs" if run_dir else tmp_path / "logs"
    assert Path(cm.log_file_path).resolve().parent == expected  # before: always ./logs, shared by every run
