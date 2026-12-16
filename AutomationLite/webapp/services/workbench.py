"""Optional productivity tools. Keep the existing run config and selection semantics."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path

from utils.data_sets import load_file
from webapp.services.private_files import path_lock, write_private
from webapp.services.run_estimate import estimate, format_duration
from webapp.services.workspace_model import model_for

# The only fields that Control can round-trip. Never persist typed logins or arbitrary environment values.
CONTROLS = dict(headlessMode="headless", browserConfigMaximized="maximized", slowmo="slowmo",
                pageWaitUntil="wait_until", recording="recording", tracing="tracing", snapshots="snapshots",
                a11yScan="a11y", stepCapture="step_capture", selfHeal="heal", retryFailed="retries",
                LOG_LEVEL="log_level", debugOnFailure="debug", debugPauseBefore="pause_before")


class Library:
    def __init__(self, root: Path, user: str):
        self.path = root / "preferences" / (hashlib.sha256(user.encode()).hexdigest() + ".json")

    def read(self):
        if not self.path.exists():
            return {}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def change(self, key, update):
        with path_lock(self.path):
            data = self.read()
            data[key] = update(data.get(key))
            write_private(self.path, json.dumps(data, ensure_ascii=False, indent=2))

    def preset(self, name, config=None, also=(), *, scope=None):
        name = name.strip()
        if not 1 <= len(name) <= 64:
            raise ValueError("Choose a name with 1–64 characters.")
        if config and (not config.tags or not config.browsers or not config.env or not config.system):
            raise ValueError("Select a system, environment, tags and browsers first.")

        def change(items):
            items = items or {}
            if config is None:
                items.pop(name, None)
            else:
                if name in items:
                    raise ValueError("Choose a new name or delete the old preset first.")
                if set(config.options) - CONTROLS.keys():
                    raise ValueError("This run has settings Control cannot restore. Use History → Re-run.")
                items[name] = dict(system=config.system, env=config.env, tags=config.tags,
                                   browsers=config.browsers, workers=config.workers, runner=config.runner,
                                   test_ids=config.test_ids, options=config.options, also=list(also))
            return items
        with path_lock(self.path):
            data = self.read()
            data["presets"] = change(data.get("presets"))
            if "scopes" in data:
                data["scopes"].pop(name, None)
            if config and scope is not None:
                data.setdefault("scopes", {})[name] = sorted(scope)
            if config is None and "favorites" in data:
                data["favorites"] = [k for k in data["favorites"] if k != name]
            write_private(self.path, json.dumps(data, ensure_ascii=False, indent=2))


def snapshot(svc):
    return model_for(svc.settings.workspace, svc.tests).snapshot()


def missing_tags(catalog, tags):
    known = {t.casefold() for t in catalog.all_tags()}
    return [tag for tag in tags if tag.strip().casefold() not in known]


def selected_cases(svc, config):
    catalog = svc.catalog.load(config.system)
    tests = catalog.select(config.tags)
    ids = set(config.test_ids)
    chosen = [t for t in tests if not ids or t.test_id in ids]
    warnings = list(catalog.errors)
    unknown = missing_tags(catalog, config.tags)
    if unknown:
        warnings.append("Unknown tags: " + ", ".join(unknown))
    missing = ids - {t.test_id for t in chosen}
    if missing:
        warnings.append("Missing or no longer selected: " + ", ".join(sorted(missing)))
    if not chosen:
        warnings.append("No matching tests.")
    if any(t.duplicate for t in chosen):
        warnings.append("Duplicate test IDs. Resolve them before targeted execution.")
    return chosen, warnings


def inventory(svc, config):
    """Return the concrete case IDs used by pytest including data variants."""
    tests, warnings = selected_cases(svc, config)
    model = snapshot(svc)
    expanded = {}
    only = config.options.get("runDataSet")
    for test in tests:
        tid = test.test_id
        node = model.tests.get((config.system, tid))
        if not node or not tid or any(c in tid for c in "[],"):
            warnings.append(f"Ambiguous test ID: {tid}")
            continue
        if not node.data_set:
            expanded[tid] = (tid, "")
            continue
        try:
            _, sets = load_file(svc.settings.workspace, node.data_set)
            if only and only not in sets:
                raise ValueError("Unavailable data set")
            for name in ([only] if only else sets):
                expanded[f"{tid}[{name}]"] = (tid, name)
        except (ValueError, OSError):
            warnings.append(f"{tid}: check the data set and selected variation.")
    return expanded, warnings


def failure_groups(svc, run, keys):
    """Keep browser and data dimensions separate. A missing ID must never expand to an entire suite."""
    if run.active or not keys:
        raise ValueError("Choose failures from a finished run.")
    ids, warnings = inventory(svc, run.config)
    if warnings:
        raise ValueError(" ".join(warnings))
    groups = defaultdict(set)
    for key in keys:
        r = run.results.get(key)
        if (not r or r.outcome not in ("failed", "error") or r.test_id not in ids
                or r.browser not in run.config.browsers):
            raise ValueError("A failure is no longer runnable. Review the original run.")
        tid, variant = ids[r.test_id]
        if variant and not re.fullmatch(r"[\w-]+", variant):
            raise ValueError("This variation cannot be targeted safely.")
        groups[r.browser, variant].add(tid)
    return [replace(run.config, test_ids=sorted(tests), browsers=[browser],
                    options={**run.config.options, "runDataSet": variant})
            for (browser, variant), tests in sorted(groups.items())]


def readiness(svc, config, also=()):
    ids, warnings = inventory(svc, config)
    model = snapshot(svc)
    for tid in {base for base, _ in ids.values()}:
        ref = model.tests[config.system, tid]
        tc, _ = svc.tests.get(ref.folder, ref.rel, ref.index)
        warnings.extend(f"{tid}: {issue}" for issue in svc.tests.validate(config.system, tc).errors)
    envs = list(dict.fromkeys([config.env, *also]))
    for env in envs:
        status = svc.credential_status(config.system, env)
        if status is None:
            warnings.append(f"{env}: environment unavailable.")
        elif any(not item["set"] for item in status):
            warnings.append(f"{env}: credentials may need session or vault values.")
    if not config.browsers:
        warnings.append("Choose a browser.")
    if config.runner and not any(r["online"] and svc.runners.accepts(config.runner, r["name"])
                                 for r in svc.runners.list()):
        warnings.append("Remote target offline or unknown.")
    if not config.runner:
        warnings.extend(browser_checks(config.browsers))
    expected = len(ids) * len(config.browsers) * len(envs)
    timing = estimate(svc.runs.list()[:60], config.system, config.env, ids)
    duration = format_duration(timing[0] * len(config.browsers) * len(envs)) if timing else "No history"
    return expected, duration, list(dict.fromkeys(warnings))


def tag_counts(catalog):
    return Counter(tag for test in catalog.tests if test.steps for tag in set(test.tags))


def ranked_tags(catalog, current, file="", test_id="", description=""):
    """Rank selectable tags using peer cases. Never change a draft without Apply."""
    selected = {t.strip().casefold() for t in current}
    counts = tag_counts(catalog)
    candidates = {t for t in catalog.picker_tags() if t in counts and t.casefold() not in selected}
    related = Counter()
    nearby = Counter()
    for test in catalog.tests:
        if not test.steps or test.test_id == test_id:
            continue
        tags = set(test.tags)
        if selected.intersection(t.casefold() for t in tags):
            related.update(tags)
        if file and test.file == file:
            nearby.update(tags)
    words = set(re.findall(r"[^\W_]+", f"{test_id} {description}".casefold()))

    def rank(tag):
        parts = set(re.findall(r"[^\W_]+", tag.casefold()))
        return (-int(bool(parts) and parts <= words), -related[tag], -nearby[tag], -counts[tag], tag.casefold(), tag)

    result = {}
    for tag in sorted(candidates, key=rank):
        hints = [f"{counts[tag]} tests"]
        if rank(tag)[0]:
            hints.append("matches ID or description")
        if related[tag]:
            hints.append(f"{related[tag]} with your tags")
        if nearby[tag]:
            hints.append(f"{nearby[tag]} in this file")
        result[tag] = f"{tag} · " + " · ".join(hints)
    return result


def probe(url):
    """Explicit, unauthenticated HEAD to the configured endpoint. Do not send cookies or follow redirects."""
    from http.client import HTTPConnection, HTTPException, HTTPSConnection
    from urllib.parse import urlsplit
    from webapp.services import outbound

    try:
        outbound.check(url)
        target = urlsplit(url)
        if target.username or target.password:
            return "Skipped URL containing credentials"
        client = HTTPSConnection if target.scheme == "https" else HTTPConnection
        conn = client(target.hostname, target.port, timeout=4)
        try:
            conn.request("HEAD", target.path or "/")
            return f"Responded with HTTP {conn.getresponse().status} (availability only)"
        finally:
            conn.close()
    except (ValueError, OSError, HTTPException):
        return "Connection unavailable or disallowed"


def browser_checks(browsers):
    import shutil
    from playwright.sync_api import sync_playwright, Error
    try:
        with sync_playwright() as pw:
            for browser in browsers:
                if browser in ("firefox", "webkit", "chromium"):
                    binary = Path(getattr(pw, browser).executable_path)
                    if not binary.exists():
                        if browser == "chromium" and list(binary.parents[2].glob("chromium_headless_shell-*")):
                            yield "Only a headless Chromium installation was detected."
                        else:
                            yield f"Could not locate {browser}. Verify the Playwright installation."
                elif not shutil.which(browser):
                    yield f"{browser} is not on PATH. System installations may still work."
    except (Error, OSError):
        yield "Browser installation check unavailable."
