"""Schedule forecast and explicit review actions."""
from datetime import datetime, timedelta

from nicegui import ui

from webapp.auth import audit, guard, ui_user
from webapp.services.review import Requests, calendar
from webapp.services.run_estimate import estimate
from webapp.services.schedules import Cron
from webapp.ui.workbench import action, window


def planning(panel):
    svc, actor = panel.svc, ui_user()
    dialog = window("Calendar & queue")
    store = Requests(svc)
    now = datetime.now()
    schedules = {s.id: s for s in svc.schedules.list() if actor.can("run", s.system, s.env)}

    def reload():
        dialog.close()
        panel.table_view.refresh()
        planning(panel)

    def move(run):
        if guard("settings") and guard("run", system=run.config.system, env=run.config.env):
            if svc.runs.prioritize(run.id):
                audit("prioritize", run.id)
            reload()

    def review(s, fields=None, key=None, decision="submit"):
        if not guard("run", system=s.system, env=s.env):
            return
        try:
            ref = store.update(ui_user(), s.id, fields, key, decision)
        except (OSError, ValueError, RuntimeError) as e:
            ui.notify(str(e), type="warning")
            return
        audit("schedule request " + decision, s.id, request_id=ref)
        reload()

    def form(s, cat):
        with ui.expansion(s.name + " · " + s.cron).classes("w-full"):
            ui.label(f"{s.system} / {s.env} · {s.runner or 'Local'} · {', '.join(s.tags)}")
            if s.env not in svc.systems.environments(s.system) or not cat.select(s.tags):
                ui.label("Check environment or tag selection.")
            if s.runner and not any(svc.runners.accepts(s.runner, n) and svc.runners.online(n)
                                    for n in svc.runners.names()):
                ui.label("No matching runner online.")
            last = svc.scheduler.last_runs(s, 1)
            if last and last[0].created_at and s.enabled and not svc.scheduler.queued(s):
                since = max(datetime.fromisoformat(last[0].created_at), now - timedelta(days=1))
                due = Cron.parse(s.cron).next_after(since)
                if due and due < now - timedelta(minutes=1):
                    ui.label(f"Possible missed start at {due:%a %H:%M}. Verify history before running.")
                    action("Run once now", lambda: (dialog.close(), panel.run_now(s.id)))
            cron = ui.input("Proposed cron", value=s.cron)
            tags = ui.select(sorted(set(cat.all_tags()) | set(s.tags)), value=list(s.tags),
                             multiple=True, label="Proposed tags").classes("w-full")
            action("Request review", lambda: review(s, {"cron": cron.value, "tags": list(tags.value or [])}))

    with dialog.body:
        action("Refresh forecast", reload)
        ui.label("Waiting jobs · priority applies to the next available matching runner")
        for run in svc.runs.list():
            if run.status == "queued" and actor.can("run", run.config.system, run.config.env):
                with ui.row():
                    ui.label(f"#{svc.runs.queue_position(run.id)} · {run.config.runner or 'Local'} · {run.id}")
                    if actor.can("settings"):
                        action("Move next", lambda r=run: move(r))
        ui.label("Schedules · request a change for a separate administrator to review")
        items = []
        for s in schedules.values():
            cat = svc.catalog.load(s.system)
            form(s, cat)
            ids = s.test_ids or [t.test_id for t in cat.select(s.tags)]
            duration = estimate(svc.runs.list(), s.system, s.env, ids)
            items.append((s, duration[0] * len(s.browsers) if duration else 60))
        ui.label("Next 24 hours · server time · estimated overlap on same target · 1 min if unknown")
        events = list(calendar(items, now))
        for start, s, overlap in events[:100]:
            ui.label(f"{start:%a %H:%M} · {s.name}" + (" · possible overlap" if overlap else ""))
        if len(events) > 100:
            ui.label(f"Showing 100 of {len(events)} starts")
        ui.label("Review history")
        for key, r in reversed(store.read().items()):
            s = schedules.get(r["sid"])
            if not s or (actor.username != r["by"] and not actor.can("settings")):
                continue
            ui.label(f"{s.name} · {r['by']} · {r['at']} · {r['state']} · {r['before']} → {r['after']}")
            if actor.can("settings") and actor.username != r["by"]:
                for d in {"pending": ["approve", "reject"], "approve": ["rollback"]}.get(r["state"], []):
                    action(d.title(), lambda x=s, k=key, op=d: review(x, key=k, decision=op))
