"""Optional Control actions. Never start or mutate a run while inspecting it."""
from nicegui import run as nrun, ui

from webapp.auth import guard, ui_user
from webapp.ui import workbench


def queue(panel):
    dialog = workbench.window("Work queue")
    with dialog.body:
        ui.label("Pin a run to keep it selected when another starts. Selecting a different run changes the pin.")

        @ui.refreshable
        def jobs():
            user = ui_user()
            active = [r for r in panel.svc.runs.list() if (r.active or r.id == panel.run_id)
                      and user and user.can("view", r.config.system, r.config.env)]
            if not active:
                ui.label("No active runs.")
            for r in active:
                position = panel.svc.runs.queue_position(r.id)
                target = r.claimed_by or r.config.runner or "Local"
                with ui.row().classes("items-center"):
                    ui.label(f"{r.id} · {r.config.system} / {r.config.env} · {target} · {r.status}"
                             + (f" #{position}" if position else ""))
                    workbench.action("Pin run", lambda rid=r.id: pin(rid))

        def pin(rid):
            r = panel.svc.runs.get(rid)
            if r and guard("view", system=r.config.system, env=r.config.env):
                panel.pinned.value = True
                panel.view_run(rid)
            dialog.close()

        from webapp.ui.execution_monitor import monitor
        workbench.action("Execution monitor", lambda: monitor(panel))
        jobs()
        workbench.action("Refresh queue", jobs.refresh)


async def repair(panel, run):
    from webapp.services.failure_intel import for_services
    from webapp.ui.investigation import investigate
    cfg = run.config
    if not guard("view", system=cfg.system, env=cfg.env):
        return
    dialog = workbench.window("Failure workspace")
    with dialog.body:
        status = ui.label("Reading failure evidence…")
    try:
        groups = await nrun.io_bound(for_services(panel.svc).groups, cfg.system, cfg.env, run_id=run.id)
    except (OSError, ValueError, RuntimeError):
        groups = []
    if dialog.is_deleted:
        return

    async def jump(g):
        panel.pinned.value = True
        panel.view_run(run.id)
        dialog.close()
        await panel.jump("page", cfg.system, g.screen, g.field)

    with dialog.body:
        first = getattr(run, "_first_failure", "")
        status.text = (f"First failing result received · {first}" if first else
                       "Event order unavailable for this run. Groups are ordered by impact.")
        ui.label(f"{run.id} · {cfg.system} / {cfg.env} · Check the evidence before editing a shared field.")
        workbench.action("Review failed selection", lambda: workbench.failures(run, panel.view_run))
        if not groups:
            ui.label("No grouped evidence available. Open the individual result or full console log.")
        choices = {i: f"{g.title} · {len(g.failures)} failures" for i, g in enumerate(groups)}
        if not choices:
            return
        pick = ui.select(choices, label="Failure group", value=0, with_input=True).classes("w-full")

        @ui.refreshable
        def render():
            if pick.value not in choices:
                return
            g = groups[pick.value]
            ui.label("Observed · " + g.where).classes("any-title")
            ui.label(", ".join(g.tests))
            if g.suggestion:
                ui.label("Possible next step · " + g.suggestion)
            workbench.action("Compare evidence", lambda: investigate(panel, run, g))
            if panel.jump and g.screen and g.field:
                workbench.action("Inspect field in Generator", lambda: jump(g))
            keys = {(f.test_id, f.browser) for f in g.failures}
            selected = [k for k, t in run.results.items() if (t.test_id, t.browser) in keys]
            workbench.action("Review group retry", lambda: workbench.failures(run, panel.view_run, selected))
        pick.on_value_change(lambda: render.refresh())
        render()


def quick(panel, favorite_only=False):
    lib = workbench.personal()
    saved = lib.read()
    favorites = saved.get("favorites", [])
    presets = saved.get("presets", {})
    dialog = workbench.window("Quick repeat")
    with dialog.body:
        ui.label("Load for review. No run starts automatically. Local mode shares the local login.")
        ordered = list(dict.fromkeys([*favorites, *reversed(presets)]))
        for name in ordered:
            if name not in presets or (favorite_only and name not in favorites):
                continue
            item = presets[name]
            with ui.row().classes("items-center"):
                ui.label(f"{name} · {item['system']} / {item['env']} · {', '.join(item['tags'])}")
                workbench.action("Check scope", lambda v=item, k=name: compare(panel, v, k, dialog))
        if not presets or (favorite_only and not any(k in presets for k in favorites)):
            ui.label("Save or star a profile under Presets to see it here.")
        if favorite_only:
            return
        user = ui_user()
        for r in panel.svc.runs.list():
            cfg = r.config
            if (user and user.can("view", cfg.system, cfg.env)
                    and not r.active and not cfg.runner and not r.trigger and not cfg.options.get("debugOnFailure")
                    and not set(cfg.options) - workbench.CONTROLS.keys()):
                from dataclasses import asdict
                ui.label(f"Recent local run · {r.id} · {cfg.system} / {cfg.env}")
                workbench.action("Review recent", lambda v=cfg: compare(panel, dict(asdict(v), also=[]), "", dialog))
                break


def compare(panel, item, name, parent):
    from webapp.services.run_manager import RunConfig
    from webapp.services.workbench import selected_cases
    config = RunConfig(**{k: v for k, v in item.items() if k != "also"})
    if not guard("view", system=config.system, env=config.env):
        return
    cases, warnings = selected_cases(panel.svc, config)
    current = sorted(t.test_id for t in cases)
    baseline = workbench.personal().read().get("scopes", {}).get(name)
    dialog = workbench.window("Repeat scope")

    async def load():
        try:
            fresh, issues = selected_cases(panel.svc, config)
            if issues or sorted(t.test_id for t in fresh) != current:
                raise ValueError("Selection changed. Review again.")
            workbench.restore(panel, item)
        except ValueError as exc:
            ui.notify(str(exc), type="warning")
            return
        dialog.close()
        parent.close()
        await panel.readiness()

    with dialog.body:
        ui.label(f"{config.system} / {config.env} · {len(current)} cases before expansion")
        if baseline is None:
            ui.label("No saved baseline. Review all current IDs.")
        else:
            ui.label("Added · " + (", ".join(sorted(set(current) - set(baseline))) or "None"))
            ui.label("Removed · " + (", ".join(sorted(set(baseline) - set(current))) or "None"))
        with ui.expansion("Current selection"):
            ui.label(", ".join(current))
        for issue in warnings:
            ui.label(issue).classes("any-warn-line")
        if current and not warnings:
            workbench.action("Load and check readiness", load, True)
