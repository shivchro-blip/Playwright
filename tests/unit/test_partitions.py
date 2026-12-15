from webapp.services.partitions import balance


def test_duration_balance_and_co_location():
    assert balance({"A": 9, "B": 5, "C": 4, "D": 1}, {}, 2) == [["A", "D"], ["B", "C"]]
    deps = {"A": ["x"], "B": ["x", "y"], "C": ["y"]}
    assert balance({"A": 8, "B": 4, "C": 2, "D": 1}, deps, 4) == [["A", "B", "C"], ["D"]]


def test_generated_workflow_never_exports_credentials_or_activates_triggers():
    import pytest
    import yaml
    from webapp.services.pipeline import workflow
    from webapp.services.run_manager import RunConfig

    cfg = RunConfig("Portal", "dev", ["smoke"], ["chromium"], options={"secret": "do not copy"})
    raw = workflow(cfg, 3)
    parsed = yaml.safe_load(raw)
    assert parsed["on"] == {"workflow_dispatch": {}}
    assert "do not copy" not in raw and "report" in parsed["jobs"]
    assert parsed["jobs"]["suite"]["strategy"]["fail-fast"] is False
    cfg.tags = ["${{ secrets.TEST }}"]
    with pytest.raises(ValueError):
        workflow(cfg)
