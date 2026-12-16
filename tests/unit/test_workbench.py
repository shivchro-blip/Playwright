from types import SimpleNamespace as NS

import pytest

from webapp.services import capacity, workbench as wb
from webapp.services.run_manager import RunConfig


def test_private_presets_and_unsupported_options(tmp_path):
    lib = wb.Library(tmp_path, "j")
    config = RunConfig("A", "qa", ["tag"], options={"recording": True})
    lib.preset("base", config)
    assert lib.read()["presets"]["base"]["options"] == {"recording": True}
    assert wb.Library(tmp_path, "b").read() == {}
    config.options["password"] = "private"
    with pytest.raises(ValueError):
        lib.preset("leak", config)
    assert "private" not in lib.path.read_text()
    lib.preset("base")
    assert not lib.read()["presets"]


def test_group_failures_preserves_dimensions(monkeypatch):
    monkeypatch.setattr(wb, "inventory", lambda *_: ({"X[a]": ("X", "a"), "X[b]": ("X", "b")}, []))
    cfg = RunConfig("A", "dev", ["tag"], ["chromium", "firefox"], options={"tracing": True})
    run = NS(active=False, config=cfg, results={
        "a": NS(test_id="X[a]", browser="firefox", outcome="failed"),
        "b": NS(test_id="X[b]", browser="chromium", outcome="error"),
        "c": NS(test_id="X[b]", browser="firefox", outcome="passed")})
    groups = wb.failure_groups(None, run, ["a", "b"])
    assert [(c.test_ids, c.browsers, c.options["runDataSet"]) for c in groups] == [
        (["X"], ["chromium"], "b"), (["X"], ["firefox"], "a")]
    assert cfg.options == {"tracing": True}
    for keys in ([], ["c"], ["deleted"]):
        with pytest.raises(ValueError):
            wb.failure_groups(None, run, keys)


def test_resource_cap_is_advisory(tmp_path, monkeypatch):
    config = RunConfig("A", "test", ["t"], workers=8)
    monkeypatch.setattr(capacity, "available_mb", lambda: 4096)
    assert capacity.capacity(tmp_path, config)[-1] == 1
    assert config.workers == 8
    config.runner = "other"
    assert capacity.capacity(tmp_path, config)[-1] is None
    assert "disallowed" in wb.probe("file:///invalid")


def test_peer_tags_ranked_without_reselecting_existing_tags():
    from webapp.services.test_catalog import Catalog, TestCaseInfo as Case
    catalog = Catalog("A", [
        Case("One", ["Smoke", "fast", "One"], "a", 1),
        Case("Two", ["login", "daily"], "b", 1),
        Case("Three", ["daily", "near"], "a", 1),
        Case("Four", ["ignore"], "a", 0),
    ])
    current = ["smoke"]
    result = wb.ranked_tags(catalog, current, "a", "TC-Login-1")
    assert list(result) == ["login", "fast", "daily", "near"]
    assert "with your tags" in result["fast"] and current == ["smoke"]


def test_worker_advice_separate_from_launch_cap(tmp_path, monkeypatch):
    config = RunConfig("A", "qa", ["smoke"], workers=1)
    monkeypatch.setattr(capacity, "available_mb", lambda: 8192)
    monkeypatch.setattr(capacity.os, "cpu_count", lambda: 8)
    monkeypatch.setattr(capacity.os, "sched_getaffinity", lambda _: set(range(8)), raising=False)
    assert capacity.capacity(tmp_path, config, executions=10)[-1] == 4
    assert capacity.capacity(tmp_path, config, executions=10, concurrent=2)[-1] == 2
    assert capacity.capacity(tmp_path, config, executions=2)[-1] == 2
    assert capacity.capacity(tmp_path, config)[-1] == config.workers == 1
    config.options["debugOnFailure"] = True
    assert capacity.capacity(tmp_path, config, executions=10)[-1] == 1
    monkeypatch.setattr(capacity, "available_mb", lambda: None)
    assert capacity.capacity(tmp_path, config, executions=10)[-1] is None


def test_investigation_keeps_browser_and_variant_distinct():
    from webapp.ui.investigation import previous_results

    target = NS(test_id="Pay[a]", browser="firefox")
    run = NS(results={"1": target, "2": NS(test_id="Pay[b]", browser="firefox"),
                      "3": NS(test_id="Pay[a]", browser="chromium")})
    assert previous_results([run], [target]) == {("Pay[a]", "firefox"): [(run, target)]}
