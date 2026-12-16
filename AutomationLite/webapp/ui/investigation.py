"""History shortcuts with explicit scopes. No extra evidence captured."""
import hashlib
import json
from datetime import datetime

from nicegui import ui

from webapp.auth import audit, guard, ui_user
from webapp.services.private_files import path_lock, write_private
from webapp.services.run_insights import flaky_tests
from webapp.services.trends import daily, slowest, summary
from webapp.ui.test_details import open_test_details, result_rows
from webapp.ui.timeline_dialog import open_timeline
from webapp.ui.workbench import action, window


def previous_results(history, failures):
    """One pass through retained results, including only exact variant and browser matches."""
    matches = {(f.test_id, f.browser): [] for f in failures}
    for source in history:
        for t in source.results.values():
            key = t.test_id, t.browser
            if key in matches:
                matches[key].append((source, t))
    return matches


def dashboard(panel):
    dialog = window("Run summary")
    runs = panel.svc.runs.query(panel.system, finished_only=True)
    with dialog.body:
        ui.label("Last 30 days · open a system to see recent flaky and slow tests")
        if not runs:
            ui.label("No completed runs yet.")
        for system, env in sorted({(r.config.system, r.config.env) for r in runs}):
            scope = [r for r in runs if (r.config.system, r.config.env) == (system, env)]
            metrics = summary(daily(scope))
            rate = metrics["rate"]
            pct = "No verdicts" if rate is None else f"{rate}% passed"
            with ui.expansion(f"{system} / {env} · {metrics['runs']} runs · {pct}").classes("w-full"):
                ui.label("Last result · " + scope[0].status + " · " + scope[0].created_at)
                ui.label("Flaky in recent results · " + (", ".join(
                    f"{t.test_id} [{t.browser}]" for t in flaky_tests(scope)[:5]) or "None"))
                for t in slowest(scope[:30], n=5):
                    ui.label(f"{t.average:.1f}s average · {t.test_id} [{t.browser}] · last 30 runs")


def investigate(panel, run, group):
    cfg, svc = run.config, panel.svc
    if not guard("view", system=cfg.system, env=cfg.env):
        return
    dialog = window("Investigate failure")
    key = hashlib.sha256(json.dumps([cfg.system, cfg.env, group.key]).encode()).hexdigest()
    path = svc.settings.resolved_runs_dir.parent / "triage" / (key + ".json")
    raw = path.read_text(encoding="utf-8") if path.exists() else "{}"
    record = json.loads(raw)

    def evidence(source, test, browser):
        row = next((r for r in result_rows(source) if r["test_id"] == test and r["browser"] == browser), None)
        if row:
            open_test_details(source, row)

    def save():
        if not guard("edit", system=cfg.system, env=cfg.env):
            return
        with path_lock(path):
            if (path.read_text(encoding="utf-8") if path.exists() else "{}") != raw:
                ui.notify("Team note changed. Reopen this cause.", type="warning")
                return
            data = dict(owner=svc.runs.masker.mask(owner.value.strip()[:80]),
                        fix=svc.runs.masker.mask(fix.value.strip()[:1000]), by=ui_user().username,
                        at=datetime.now().isoformat(timespec="seconds"))
            write_private(path, json.dumps(data))
        audit("triage note", run.id, cause=key)
        dialog.close()

    with dialog.body:
        ui.label(group.title)
        ui.label(f"{cfg.system} / {cfg.env} · shared by cause · exclude sensitive information")
        owner = ui.input("Owner", value=record.get("owner", "")).classes("w-full")
        fix = ui.textarea("Resolution notes", value=record.get("fix", "")).classes("w-full")
        if record:
            ui.label(f"Updated by {record['by']} · {record['at']}")
        if ui_user().can("edit", cfg.system, cfg.env):
            action("Save team note", save)
        else:
            owner.disable()
            fix.disable()
        history = svc.runs.query(cfg.system, cfg.env, until=run.created_at, finished_only=True, limit=60)
        ui.label("Previous results · same test, data variant and browser · up to 60 earlier runs")
        previous = previous_results(history, group.failures)
        for f in group.failures:
            matches = previous[f.test_id, f.browser]
            passed = next(((r, t) for r, t in matches if t.outcome == "passed"), None)
            count = sum(t.outcome in ("failed", "error") for _, t in matches)
            ui.label(f"{f.test_id} [{f.browser}] · {count} earlier failures")
            with ui.row():
                action("Failure evidence", lambda x=f: evidence(run, x.test_id, x.browser))
                action("Test timeline", lambda x=f: open_timeline(x.test_id, cfg.system, cfg.env))
                prior_failure = next((r for r, t in matches if t.outcome in ("failed", "error")), None)
                if prior_failure:
                    action(f"Previous failure · {prior_failure.created_at}",
                           lambda r=prior_failure, x=f: evidence(r, x.test_id, x.browser))
                if passed:
                    prev, test = passed
                    action(f"Last pass · {prev.created_at} · {test.duration:.1f}s",
                           lambda r=prev, x=f: evidence(r, x.test_id, x.browser))
