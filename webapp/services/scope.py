"""Explain effective targets without modifying selection or invoking the runner."""
from collections import Counter, defaultdict

from webapp.services.workbench import inventory, snapshot


def targets(model, cases, system, environments):
    by_id = defaultdict(list)
    roots = defaultdict(list)
    for src in model.sources:
        if src.kind != "test":
            continue
        doc = model.data.get(src.path)
        if not isinstance(doc, dict):
            continue
        for tc in doc.get("testCases") or []:
            if isinstance(tc, dict) and tc.get("testCaseID"):
                by_id[tc["testCaseID"]].append(tc)
                if src.folder == system:
                    roots[tc["testCaseID"]].append(tc)
    warnings, counts, nested = set(), Counter(), set()
    visited = set()

    def visit(steps, sys, env, path=()):
        for step in steps or []:
            if not isinstance(step, dict):
                continue
            key = step.get("testCase") or step.get("commonAction")
            if not isinstance(key, str) or not key:
                continue
            ref = ("test" if "testCase" in step else "action", key)
            if ref in path or len(path) >= 20:
                warnings.add(f"Check recursive or deep reference {key}")
                continue
            if (ref, sys, env) in visited:
                continue
            visited.add((ref, sys, env))
            if ref[0] == "action":
                if key not in model.common:
                    warnings.add(f"Unresolved action {key}")
                visit(model.common.get(key), sys, env, (*path, ref))
            elif len(by_id[key]) == 1:
                child = by_id[key][0]
                target = child.get("system", sys)
                actual = child.get("env") or child.get("envConfig") or env
                nested.add((key, target, actual, "override" if (target, actual) != (sys, env) else "inherited"))
                visit(child.get("steps"), target, actual, (*path, ref))
            else:
                warnings.add(f"Missing or ambiguous reusable test {key}")

    for tc in cases:
        if isinstance(tc, str):
            if len(roots[tc]) != 1:
                warnings.add(f"Missing or ambiguous test {tc}")
                continue
            tc = roots[tc][0]
        for env in environments:
            target = tc.get("system") or tc.get("systemConfig") or system
            actual = tc.get("env") or tc.get("envConfig") or env
            origin = "case env" if tc.get("env") else "case envConfig" if tc.get("envConfig") else "run"
            counts[env, target, actual, origin] += 1
            visit(tc.get("steps"), target, actual)
    return counts, sorted(nested), sorted(warnings)


def explain(svc, config, also=()):
    expanded, warnings = inventory(svc, config)
    ids = [tid for tid, _ in expanded.values()]
    envs = list(dict.fromkeys([config.env, *also]))
    result = targets(snapshot(svc), ids, config.system, envs)
    return result, warnings, len(ids), len(envs)
