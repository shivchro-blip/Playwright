from types import SimpleNamespace as Obj

from webapp.services.log_tail import LogTail
from webapp.services.scope import targets


def test_history_tail_unicode_and_rotation(tmp_path):
    file = tmp_path / "log"
    tail = LogTail(file, 3)
    assert not tail
    file.write_bytes(b"old\r\n" + ("界" * 65540 + "\r\nb\nc").encode())
    assert len(tail[0]) == 65540 and tail[-2:] == ["b", "c"]
    file.write_bytes(b"new\n")
    assert list(tail) == ["new"]
    file.unlink()
    assert not tail


def test_effective_targets_and_nested_case():
    src = Obj(kind="test", folder="A", path="f")
    tc = {"testCaseID": "outer", "envConfig": "stage", "steps": [{"commonAction": "open"}]}
    child = {"testCaseID": "inner", "system": "B", "env": "dev"}
    model = Obj(sources=[src], common={"open": [{"testCase": "inner"}]}, data={"f": {"testCases": [tc, child]}})
    counts, nested, warnings = targets(model, ["outer", "outer"], "A", ["qa", "dev"])
    assert counts["qa", "A", "stage", "case envConfig"] == 2 and sum(counts.values()) == 4
    assert nested == [("inner", "B", "dev", "override")] and not warnings
    model.data["f"]["testCases"].append(child)
    assert targets(model, [tc], "A", ["qa"])[2]


def test_draft_steps_and_changes_hide_values():
    from webapp.services.draft_review import changes, peers
    a = {"screen": "Order", "data": {"phone": "secret"}}
    b = {"screen": "Order", "data": {"phone": "other"}}
    assert list(changes(a, b)) == ["Changed · $.data.phone"]
    node = Obj(folder="S", steps=[a], rel="a.json", index=1)
    model = Obj(tests={("S", "self"): node, ("S", "reuse"): node, ("X", "hidden"): node})
    assert peers(model, "S", {"testCaseID": "self", "steps": [b]}) == [(100, "reuse", "a.json", 1)]


def test_saved_scopes_are_private_and_removed(tmp_path):
    from webapp.services.run_manager import RunConfig
    from webapp.services.workbench import Library
    lib = Library(tmp_path, "user")
    lib.preset(" a ", RunConfig("A", "dev", ["smoke"]), scope=["b", "a"])
    lib.change("favorites", lambda _: ["a"])
    assert lib.read()["scopes"]["a"] == ["a", "b"]
    assert not Library(tmp_path, "other").read()
    lib.preset("a")
    assert not any(lib.read().values())


def test_projection_matches_uncached_after_changes():
    from webapp.services.run_insights import TestTrend
    from webapp.services.run_manager import TestResult
    from webapp.ui.test_details import project_rows
    result = TestResult("n", "t", "chrome", "passed")
    trend = TestTrend("t", "chrome", ["passed"])
    key = ("t", "chrome")
    memo, details = {}, {}

    def rows(cache=None):
        return project_rows([result], details, {key: trend}, cache)

    assert rows(memo)[0] is rows(memo)[0]
    result.steps.append({"label": "one"})
    assert rows(memo) == rows()
    trend.retried.append(True)
    assert rows(memo) == rows()
    details[key] = Obj(failure=Obj(short="Checkout"), has_artifacts=True)
    assert rows(memo) == rows()
    for result.outcome in ("running", "error", "failed", "passed"):
        result.message = result.outcome
        assert rows(memo) == rows()


def test_monitor_reports_evidence_only():
    from webapp.ui.execution_monitor import stage, duration
    r = Obj(status="running", started_at="2026-01-01T10:20:00", finished_at="2026-01-01T10:20:12",
            report_status="", paused=None, collected=None, results={})
    assert duration(r) == 12 and "collection" in stage(r)
    r.paused = {"seq": 2}
    assert "Paused" in stage(r)
    r.started_at = ""
    assert duration(r) is None


def test_partial_comparison_identifies_only_pending_environments():
    import pytest
    from webapp.services.run_manager import RunConfig, RunManager

    def start(config, *args, **kwargs):
        if config.env == "stage":
            raise RuntimeError("unavailable")
        return Obj(id=config.env, compare_with="")

    manager = Obj(start=start, _save=lambda run: None)
    with pytest.raises(RuntimeError) as exc:
        RunManager.start_compared(manager, RunConfig("S", "qa", ["tag"]), ["dev", "stage", "uat"])
    assert [run.id for run in exc.value.accepted_runs] == ["qa", "dev"]
    assert exc.value.pending_envs == ["stage", "uat"]
