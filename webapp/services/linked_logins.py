"""The other systems a run signs in to: a test can call a test of another system ({"testCase": "..."} steps), and
that system needs its own login values."""
from __future__ import annotations

import json
from pathlib import Path


def _test_cases(workspace: Path) -> dict[str, dict]:
    cases: dict[str, dict] = {}
    for path in sorted((Path(workspace) / "Tests").rglob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        for case in data.get("testCases", []) if isinstance(data, dict) else []:
            if isinstance(case, dict) and case.get("testCaseID"):
                cases[str(case["testCaseID"])] = case
    return cases


def linked_logins(workspace: Path, systems, system: str, env: str, test_ids) -> list[tuple[str, str]]:
    """(system, environment) of every test these tests call, directly or through other tests, without the run's own.
    The environment is picked as the engine picks it: the run's when that system has it, else the called test's."""
    cases = _test_cases(workspace)
    found: list[tuple[str, str]] = []
    seen: set[tuple[str, str, str]] = set()
    todo = [(str(test_id), system, env) for test_id in test_ids]
    while todo:
        test_id, at_system, at_env = todo.pop()
        for step in cases.get(test_id, {}).get("steps") or []:
            if not isinstance(step, dict) or "testCase" not in step:
                continue
            called = str(step["testCase"])
            case = cases.get(called)
            if case is None:
                continue
            next_system = case.get("system") or at_system
            next_env = env if env in systems.environments(next_system) else \
                case.get("env") or case.get("envConfig") or at_env
            if (called, next_system, next_env) in seen:
                continue
            seen.add((called, next_system, next_env))
            todo.append((called, next_system, next_env))
            if (next_system, next_env) != (system, env) and (next_system, next_env) not in found:
                found.append((next_system, next_env))
    return sorted(found)
