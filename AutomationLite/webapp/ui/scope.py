"""Read-only launch context and precise navigation."""
from nicegui import ui

from webapp.auth import ui_user


def display(result, browsers):
    counts, nested, warnings = result
    for (requested, system, env, origin), n in counts.items():
        ui.label(f"{requested} → {system} / {env} · {origin} · {n * browsers} planned")
    for key, system, env, origin in nested:
        ui.label(f"Reused {key} → {system} / {env} · {origin}")
    user = ui_user()
    for system, env in {(s, e) for _, s, e, _ in counts} | {(s, e) for _, s, e, _ in nested}:
        if not user or not user.can("run", system, env):
            ui.label(f"Review permissions for {system} / {env} before running.").classes("any-warn-line")
    for warning in warnings:
        ui.label(warning).classes("any-warn-line")


async def choose_source(refs):
    with ui.dialog() as dialog, ui.card().classes("any-app any-dialog"):
        ui.label("Multiple matching test IDs · choose a source").classes("any-title")
        for ref in refs:
            ui.button(f"{ref.file} · case {ref.index + 1}", on_click=lambda r=ref: dialog.submit(r))
        ui.button("Cancel", on_click=lambda: dialog.submit(None))
    return await dialog


def compact(root):
    ui.switch("Focus layout", on_change=lambda e: root.classes(
        add="ap-focus" if e.value else "", remove="" if e.value else "ap-focus")).tooltip(
            "Put the current test steps or active console first. Applies to this view only.")


async def preview(editor):
    from nicegui import run
    from utils.data_sets import load_file
    from webapp.services.scope import targets
    from webapp.services.workbench import snapshot
    from webapp.ui.workbench import window

    draft = editor._current()
    if not draft:
        return
    svc, system = editor.svc, editor.gen.system
    env = draft.get("env") or next(iter(svc.systems.environments(system)), "")
    current = editor.gen.run_settings() if editor.gen.run_settings else {}
    browsers = (current or {}).get("browsers") or [
        b.strip() for b in svc.env.load().get("browsers", "").split(",") if b.strip()] or ["chromium"]
    dialog = window("Generator run preview")
    with dialog.body:
        ui.label(f"{system} / {env} · local · one worker · {', '.join(browsers)}")
        ui.label("Draft snapshot. Browser options come from Control. Reopen after changing the selection.")
    try:
        model = await run.io_bound(snapshot, svc)
        result = targets(model, [draft], system, [env])
        variants = 1
        if draft.get("dataSet"):
            _, sets = await run.io_bound(load_file, svc.settings.workspace, draft["dataSet"])
            variants = len(sets)
        if dialog.is_deleted:
            return
        with dialog.body:
            ui.label(f"{variants} data selection(s) × {len(browsers)} browser(s)")
            display(result, len(browsers) * variants)
            if not draft.get("tags") or not draft.get("steps"):
                ui.label("Tags and steps are required to select this test.").classes("any-warn-line")
    except (KeyError, TypeError, ValueError, OSError):
        ui.notify("Check data and references before running.", type="warning")
