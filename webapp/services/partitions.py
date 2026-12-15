"""Immutable plans, duration-balanced execution groups and fail-closed consolidation."""
from __future__ import annotations

import hashlib
import html
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from webapp.services.workbench import inventory, snapshot


def balance(weights, dependencies, count):
    """Keep reused cases and shared data together. Input order is preserved inside each part."""
    parents = {key: key for key in weights}

    def root(key):
        while key != parents[key]:
            parents[key] = parents[parents[key]]
            key = parents[key]
        return key

    first = {}
    for key in weights:
        for ref in dependencies.get(key, ()):
            parents[root(key)] = root(first.setdefault(ref, key))
    groups = defaultdict(list)
    for key in weights:
        groups[root(key)].append(key)
    parts = [[] for _ in range(min(count, len(groups)))]
    loads = [0.0] * len(parts)
    order = {key: i for i, key in enumerate(weights)}
    for group in sorted(groups.values(), key=lambda g: -sum(weights[k] for k in g)):
        i = loads.index(min(loads))
        parts[i].extend(group)
        loads[i] += sum(weights[k] for k in group)
    return [sorted(p, key=order.get) for p in parts]


def plan(svc, config, count, revision, include=None):
    if not 1 <= count <= 32 or not config.browsers or len(set(config.browsers)) != len(config.browsers):
        raise ValueError("Choose 1–32 parts and distinct browsers.")
    expanded, warnings = inventory(svc, config)
    if warnings or not expanded:
        raise ValueError(" ".join(warnings) or "No test cases")
    model = snapshot(svc)
    history = defaultdict(list)
    for past in svc.runs.query(config.system, config.env, finished_only=True, limit=60):
        for r in past.results.values():
            if r.duration > 0 and r.outcome in ("passed", "failed"):
                history[r.test_id, r.browser].append(r.duration)
    typical = median(median(times) for times in history.values()) if history else 30
    cost, deps, matrix = defaultdict(float), {}, defaultdict(list)
    for case, (tid, _) in expanded.items():
        if include is not None and tid not in include:
            continue
        node = model.tests[config.system, tid]
        fp = model.footprint(config.system, tid)
        refs = {("test", other) for other in [tid, *fp.tests]}
        if node.data_set:
            refs.add(("data", node.data_set))
        deps[tid] = refs
        for b in config.browsers:
            cost[tid] += median(history.get((case, b), [typical]))
            matrix[tid].append([case, b])
    if not cost:
        raise ValueError("No runnable cases in this plan.")
    groups = balance(cost, deps, count)
    return dict(revision=revision, system=config.system, env=config.env, tags=config.tags,
                browsers=config.browsers, parts=[dict(ids=g, expected=[p for k in g for p in matrix[k]],
                                                     seconds=round(sum(cost[k] for k in g), 1)) for g in groups])


def fingerprint(manifest):
    return hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()


def consolidate(manifest: dict, root: Path) -> int:
    """A missing or mismatched execution is an infrastructure error even if every received test passed."""
    rows, issues, seen = [], [], set()
    status = 0
    if not manifest["parts"]:
        raise ValueError("Empty plan")
    for i, part in enumerate(manifest["parts"]):
        folder = root / f"part-{i}"
        files = list(folder.glob("runs/*/run.json"))
        marker = folder / "receipt.json"
        if len(files) != 1 or not marker.is_file():
            issues.append(f"Missing or repeated part {i}")
            continue
        result = json.loads(files[0].read_text(encoding="utf-8"))
        receipt = json.loads(marker.read_text(encoding="utf-8"))
        report = files[0].with_name("report.html")
        cfg = result["config"]
        actual = Counter((r["test_id"], r["browser"]) for r in result["results"])
        expected = Counter(map(tuple, part["expected"]))
        if (not actual or actual != expected or seen.intersection(actual) or max(actual.values()) > 1
                or receipt["plan"] != fingerprint(manifest) or receipt["index"] != i
                or any(cfg[k] != manifest[k] for k in ("system", "env", "browsers", "tags"))
                or cfg["test_ids"] != part["ids"] or not report.is_file()
                or result["status"] not in ("passed", "failed") or receipt["code"] not in (0, 1)):
            issues.append(f"Incomplete or inconsistent part {i}")
        seen.update(actual)
        if receipt["code"] == 1 or result["status"] == "failed":
            status = 1
        for r in result["results"]:
            values = [i, r["test_id"], r["browser"], r["outcome"], round(r["duration"], 2)]
            link = html.escape(report.relative_to(root).as_posix(), quote=True)
            cells = "".join(f"<td>{html.escape(str(value))}</td>" for value in values)
            rows.append(f'<tr>{cells}<td><a href="{link}">Evidence</a></td></tr>')
    if issues:
        status = 2
    verdict = ["Passed", "Failed", "Incomplete"][status]
    page = f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>AutoPlay · {verdict}</title>
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <style>body{{font:16px system-ui;margin:4%;color-scheme:light dark}}table{{border-collapse:collapse}}
    td,th{{padding:.6em;border-bottom:1px solid #8594a6;text-align:left}}div{{overflow:auto}}</style>
    <h1>{verdict} · {len(rows)} results</h1><p>{html.escape(' · '.join(issues))}</p>
    <div><table><tr><th>Part<th>Test<th>Browser<th>Result<th>Seconds<th>Report</tr>
    {''.join(rows)}</table></div></html>"""
    (root / "index.html").write_text(page, encoding="utf-8")
    return status
