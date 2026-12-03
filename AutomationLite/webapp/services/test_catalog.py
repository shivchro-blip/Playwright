"""Lists test cases the way utils/test_data_loader selects them, without importing the suite."""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from utils.step_events import describe
from utils.steps_v2 import form_data
from webapp.services.json_files import NAME_RE
from webapp.services.list_views import picker_tags

FIELDS_SHOWN = 8  # field names listed for a step before "+N more"


@dataclass
class TestCaseInfo:
    test_id: str
    tags: list[str]
    file: str  # relative to the system's MasterRegressionSuite folder
    steps: int
    duplicate: bool = False
    description: str = ""


@dataclass
class Catalog:
    system: str
    tests: list[TestCaseInfo] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def all_tags(self) -> list[str]:
        return sorted({t for tc in self.tests for t in tc.tags}, key=str.casefold)

    def picker_tags(self) -> list[str]:
        """The tags to offer in the picker: all but one that is just the ID of the single test carrying it."""
        return picker_tags(self.all_tags(), ((t.test_id, t.tags) for t in self.tests))

    def tags_for(self, current: list[str], system: str | None = None) -> list[str]:
        """Tags to preselect when this system is chosen: those of `current` it has (spelled as its tests spell
        them), else a tag named like the system, else "all", else none. Tags matching no test of the system
        (e.g. GOOGLE left over from another system) are dropped."""
        by_fold = {t.casefold(): t for t in self.all_tags()}
        kept = [by_fold[c.strip().casefold()] for c in current if c and c.strip().casefold() in by_fold]
        if kept:
            return list(dict.fromkeys(kept))
        for fallback in (system or self.system or "", "all"):
            if fallback and fallback.casefold() in by_fold:
                return [by_fold[fallback.casefold()]]
        return []

    def select(self, tags: list[str]) -> list[TestCaseInfo]:
        """Same rule as load_test_cases_from_folder: case-insensitive tag match, no tags -> nothing."""
        wanted = {t.strip().casefold() for t in tags if t and t.strip()}
        return [tc for tc in self.tests if tc.steps and any(t.casefold() in wanted for t in tc.tags)]


class TestCatalogService:
    def __init__(self, workspace: Path):
        self.workspace = Path(workspace)

    def steps_of(self, system: str, rel_file: str, test_id: str) -> list[dict]:
        """The steps of one test case as its file has them now, for a person to read: number, kind (page, common
        action, reused test, API request), what it is called, and for a page the names of the fields it fills
        (never their values). Raises ValueError when the file or the test case cannot be read."""
        if not system or not NAME_RE.match(system) or system in (".", ".."):
            raise ValueError("Unknown system.")
        suite_dir = (self.workspace / "Tests" / system / "MasterRegressionSuite").resolve()
        path = (suite_dir / rel_file).resolve()
        if suite_dir not in path.parents or path.suffix.lower() != ".json" or not path.is_file():
            raise ValueError(f"{rel_file} is not a test file of {system}.")
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as e:
            raise ValueError(f"Could not read {rel_file}: {e}") from e
        cases = data.get("testCases", []) if isinstance(data, dict) else []
        case = next((tc for tc in cases if isinstance(tc, dict) and str(tc.get("testCaseID")) == test_id), None)
        if case is None:
            raise ValueError(f"{test_id} is no longer in {rel_file}.")
        rows = []
        for n, step in enumerate(case.get("steps") or [], 1):
            step = step if isinstance(step, dict) else {}
            kind, label = describe(step)
            names = [str(k) for k in form_data(step)]
            names += [str(a.get("field")) for a in step.get("do") or [] if isinstance(a, dict) and a.get("field")]
            names = [n_ for n_ in dict.fromkeys(names)]
            more = len(names) - FIELDS_SHOWN
            rows.append({"n": n, "kind": kind, "label": label or "(no name)",
                         "fields": names[:FIELDS_SHOWN] + ([f"+{more} more"] if more > 0 else [])})
        return rows

    def systems_with_tests(self) -> list[str]:
        root = self.workspace / "Tests"
        if not root.is_dir():
            return []
        return sorted(p.name for p in root.iterdir() if (p / "MasterRegressionSuite").is_dir())

    def load(self, system: str | None) -> Catalog:
        catalog = Catalog(system=system or "")
        if not system or not NAME_RE.match(system) or system in (".", ".."):
            return catalog
        suite_dir = self.workspace / "Tests" / system / "MasterRegressionSuite"
        if not suite_dir.is_dir():
            return catalog

        for path in sorted(suite_dir.rglob("*.json")):
            rel = path.relative_to(suite_dir).as_posix()
            try:
                data = json.loads(path.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError) as e:
                catalog.errors.append(f"{rel}: {e}")
                continue
            for tc in data.get("testCases", []) if isinstance(data, dict) else []:
                catalog.tests.append(TestCaseInfo(
                    test_id=str(tc.get("testCaseID", "<no id>")),
                    tags=[str(t).strip() for t in tc.get("tags", []) if str(t).strip()],
                    file=rel,
                    steps=len(tc.get("steps") or []),
                    description=str(tc.get("description") or "").strip(),
                ))

        counts = Counter(tc.test_id for tc in catalog.tests)
        for tc in catalog.tests:
            tc.duplicate = counts[tc.test_id] > 1
        return catalog
