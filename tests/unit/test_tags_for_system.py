"""Tags follow the selected system: leftovers from another system are dropped and a sensible default is chosen."""
from __future__ import annotations

from webapp.services.test_catalog import Catalog, TestCaseInfo as CaseInfo  # pytest collects Test* names


def catalog(system: str, *tag_lists: list[str]) -> Catalog:
    return Catalog(system, [CaseInfo(f"TC-{i}", tags, "f.json", 1) for i, tags in enumerate(tag_lists)])


def test_leftover_tags_from_another_system_are_dropped():
    portal = catalog("PORTAL", ["all", "BETA", "Regression", "Smoke"], ["all", "TC_ABC_001_C_CORP"])
    assert portal.tags_for(["GOOGLE"], "PORTAL") == ["all"]  # nothing matches: falls back to "all"
    assert portal.tags_for(["GOOGLE", "smoke"], "PORTAL") == ["Smoke"]  # kept, spelled as the tests spell it
    assert portal.tags_for(["BETA", "beta", "Nope"], "PORTAL") == ["BETA"]


def test_default_is_the_systems_own_tag_then_all_then_nothing():
    assert catalog("GOOGLE", ["GOOGLE", "smoke"], ["all"]).tags_for(["BETA"], "GOOGLE") == ["GOOGLE"]
    assert catalog("SMOKE", ["E2E", "smoke"]).tags_for([], "SMOKE") == ["smoke"]  # case-insensitive system tag
    assert catalog("X", ["a"], ["b"]).tags_for(["old"], "X") == []
    assert catalog("X").tags_for(["old"], "X") == []  # a system with no tests
