"""Shared dialogs for Control and History."""
from __future__ import annotations

from nicegui import run as nrun, ui

from webapp.auth import audit, guard, ui_user
from webapp.services.capacity import capacity
from webapp.services.run_manager import RunConfig
from webapp.services.workbench import CONTROLS, Library, failure_groups, readiness, selected_cases
from webapp.state import services


def personal():
    svc = services()
    return Library(svc.settings.resolved_runs_dir.parent, ui_user().username)


def action(label, handler, primary=False):
    return ui.button(label, color=None, on_click=handler).classes("any-primary" if primary else "any-btn is-38")


def window(title):
    with ui.context.client.layout:
        dialog = ui.dialog()
    with dialog:
        dialog.body = ui.card().classes("any-app any-dialog w-[48rem]").props('role="dialog"')
        with dialog.body:
            with ui.row().classes("w-full items-center justify-between"):
                ui.label(title).classes("any-title")
                action("Close", dialog.close)
    dialog.on("hide", lambda: dialog.delete())
    dialog.open()
    return dialog


def request(c):
    _, chosen = c._selection()
    subset = sorted({t.test_id for t in chosen}) if len(chosen) < len(c._tag_matched()) else []
    return RunConfig(c.system_select.value, c.env_select.value, list(c.tags_select.value or []),
                     list(c.browsers_select.value or []), int(c.workers.value or 1), c._options(),
                     subset, c.runner_select.value or "")


def restore(c, item):
    cfg = RunConfig(**{k: v for k, v in item.items() if k != "also"})
    _, warnings = selected_cases(c.svc, cfg)
    if warnings:
        raise ValueError(" ".join(warnings))
    if cfg.system not in c.systems or set([cfg.env, *item["also"]]) - set(c.svc.systems.environments(cfg.system)):
        raise ValueError("System or environment changed.")
    if cfg.runner not in c._runner_options() or set(cfg.browsers) - set(c.browsers_select.options):
        raise ValueError("Runner or browser unavailable.")
    if not 1 <= cfg.workers <= 8:
        raise ValueError("Worker count outside Control limits.")
    for key, name in CONTROLS.items():
        widget = getattr(c, name)
        if key in cfg.options and hasattr(widget, "options") and cfg.options[key] not in widget.options:
            raise ValueError(f"Unsupported setting: {key}")
    if set(cfg.options) - CONTROLS.keys():
        raise ValueError("Unsupported options. Review this run in History.")
    c.system_select.value = cfg.system
    c.on_system_change()
    c.env_select.value = cfg.env
    c._sync_compare()
    c.compare_select.value = item["also"]
    c.tags_select.set_options(sorted(set(c.catalog.picker_tags()) | set(cfg.tags)), value=cfg.tags)
    c.browsers_select.value = cfg.browsers
    c._sync_runners()
    c.runner_select.value = cfg.runner
    c.workers.value = cfg.workers
    for key, name in CONTROLS.items():
        getattr(c, name).value = cfg.options.get(key, c.initial_controls[key])
    c.excluded = {t.test_id for t in c._tag_matched() if cfg.test_ids and t.test_id not in cfg.test_ids}
    c.tests_view.refresh()


def presets(c=None, run=None):
    lib = personal()
    dialog = window("Run presets")
    with dialog.body:
        ui.label("Personal settings only. Credentials are never copied. Review in Control before starting.")
        ui.label("Options omitted by History use this tab’s startup defaults.")
        name = ui.input("Preset name", value=run.id if run else "").classes("w-full")

        def save():
            try:
                if c and not c._selection()[1]:
                    raise ValueError("Select at least one test.")
                cfg = run.config if run else request(c)
                chosen, issues = selected_cases(services(), cfg)
                lib.preset(name.value, cfg, c.compare_select.value or [] if c else [],
                           scope=None if issues else [t.test_id for t in chosen])
                dialog.close()
                ui.notify("Saved in Control → Presets", type="positive")
            except (OSError, ValueError) as exc:
                ui.notify(str(exc), type="warning")

        action("Save as preset", save, True)
        if c:
            for title, item in lib.read().get("presets", {}).items():
                with ui.row().classes("items-center w-full"):
                    ui.label(f"{title}  {item['system']} / {item['env']} · {', '.join(item['tags'])}").classes("flex-1")

                    def load(data=item):
                        try:
                            restore(c, data)
                            dialog.close()
                        except ValueError as exc:
                            ui.notify(str(exc), type="warning")

                    def remove(key=title):
                        lib.preset(key)
                        dialog.close()

                    def star(key=title):
                        lib.change("favorites", lambda old: [v for v in old if v != key] if key in (old or [])
                                   else [key, *(old or [])])
                        dialog.close()
                        ui.notify("Favorites updated in Quick repeat.")

                    action("Unstar" if title in lib.read().get("favorites", []) else "Star", star)
                    action("Load", load)
                    action("Delete preset", remove)


async def check(c):
    cfg = request(c)
    if not cfg.system or not cfg.env or not c._selection()[1]:
        ui.notify("Choose a target and at least one test.", type="warning")
        return
    if not guard("view", system=cfg.system, env=cfg.env):
        return
    also = list(c.compare_select.value or [])
    try:
        from webapp.services.scope import explain
        size, time, warnings = await nrun.io_bound(readiness, c.svc, cfg, also)
        projected, problems, variants, jobs_count = await nrun.io_bound(explain, c.svc, cfg, also)
        if request(c) != cfg or list(c.compare_select.value or []) != list(also):
            ui.notify("Selection changed. Reopen Readiness.", type="warning")
            return
        warnings = list(dict.fromkeys([*warnings, *problems]))
    except (OSError, ValueError, KeyError) as exc:
        ui.notify(str(exc), type="warning")
        return
    dialog = window("Run readiness")
    with dialog.body:
        ui.label(f"{cfg.system} / {cfg.env} · {size} executions · Serial estimate: {time}").classes("any-title")
        ui.label("Includes data variations and browsers. Timing uses the primary environment and excludes retries.")
        from webapp.ui.scope import display
        ui.label(f"{variants} cases including variants × {len(cfg.browsers)} browsers × {jobs_count} environments")
        display(projected, len(cfg.browsers))
        for warning in warnings[:20]:
            ui.label(warning).classes("any-warn-line")
        if len(warnings) > 20:
            ui.label(f"{len(warnings) - 20} more issues")
        if not warnings and not projected[2]:
            ui.label("No local selection or reference issues detected.").classes("any-muted")
        from webapp.edition import LITE
        if not LITE:
            action("Export CI workflow", lambda: pipeline(c))
        if not cfg.runner:
            from webapp.services.workbench import probe

            async def ping():
                if not guard("check", "environment check", system=cfg.system, env=cfg.env):
                    return
                login = c.svc.systems.login(cfg.system, cfg.env)
                if login:
                    result.text = await nrun.io_bound(probe, login.base_url)

            action("Check primary endpoint", ping)
            result = ui.label("Optional HEAD request without login or redirects.").classes("any-muted")
            jobs = len(set([cfg.env, *also]))
            sample = ui.label()
            advice = ui.label()

            def refresh():
                ram, space, budget, count = capacity(c.svc.settings.workspace, cfg, executions=size, concurrent=jobs)
                sample.text = f"Local RAM available: {ram if ram is not None else 'unknown'} MiB · Disk: {space} MiB"
                if count is None:
                    advice.text = "Worker recommendation unavailable on this host."
                elif count == 0:
                    advice.text = "No safe recommendation. Check the selection and available memory."
                else:
                    advice.text = (f"Suggested workers per environment · {count} · currently {cfg.workers} · "
                                   f"{jobs} environment(s) · {budget} MiB per worker plus 2048 MiB shared reserve")
                apply_button.set_visibility(bool(count) and count != cfg.workers)
                return count

            def apply_count():
                count = refresh()
                if not count or request(c) != cfg or list(c.compare_select.value or []) != list(also):
                    ui.notify("Reopen Readiness to check the current selection.", type="warning")
                    return
                c.workers.set_value(count)
                dialog.close()

            apply_button = action("Use suggested worker count", apply_count)
            refresh()
            ui.timer(3, refresh)
            ui.switch("Limit local workers to available RAM for this tab", value=c.limit_workers,
                      on_change=lambda e: setattr(c, "limit_workers", e.value))
            ui.label("Estimates assume independent tests. Only increase parallelism for isolated accounts and data.")


def failures(run, watch, selected=None):
    svc = services()
    dialog = window("Run failed tests")
    with dialog.body:
        choices = {k: f"{r.test_id} · {r.browser} · {r.outcome}" for k, r in run.results.items()
                   if r.outcome in ("failed", "error")}
        ui.label("Each browser and data variation gets its own run. Original settings and logins are reused.")
        picked = ui.select(choices, value=list(choices) if selected is None else [k for k in selected if k in choices],
                           multiple=True, label="Failures to repeat",
                           with_input=True).props("use-chips").classes("w-full")
        action("Failures only", lambda: picked.set_value([k for k in choices if run.results[k].outcome == "failed"]))
        action("Include all errors", lambda: picked.set_value(list(choices)))

        def start():
            cfg = run.config
            if not guard("run", "repeat failures", run.id, system=cfg.system, env=cfg.env):
                return
            started, batches = [], []
            try:
                if svc.runs.get(run.id) is not run:
                    raise ValueError("Run no longer available.")
                batches = failure_groups(svc, run, picked.value or [])
                for group in batches:
                    new = svc.runs.start(group, expected=len(group.test_ids), credentials=run._secrets)
                    started.append(new.id)
                    audit("run.repeat_failures", new.id, of=run.id)
            except (ValueError, RuntimeError, OSError) as exc:
                pending = batches[len(started):]
                if started and pending:
                    remaining = [f"{b.browsers[0]} / {b.options.get('runDataSet') or 'default'} · "
                                 + ", ".join(b.test_ids) for b in pending]
                    with window("Not started · review before retrying").body:
                        ui.label("; ".join(remaining))
                ui.notify(f"{len(started)} started · {len(pending)} batches pending. {exc}", type="negative")
            if started:
                dialog.close()
                ui.notify("Started " + ", ".join(started))
                watch(started[0])

        action("Repeat selection", start, True)


def suggest(editor, chips):
    from webapp.services.workbench import ranked_tags, tag_counts
    target = editor.meta.get("system") or editor.gen.system
    catalog = editor.svc.catalog.load(target)
    counts = tag_counts(catalog)
    dialog = window("Catalog suggestions")
    with dialog.body:
        ui.label("Choose existing tags or keep typing custom ones. Counts show runnable tests.")
        options = ranked_tags(catalog, chips.value or [], editor.file if target == editor.gen.system else "",
                              editor.meta.get("testCaseID") or "", editor.meta.get("description") or "")
        ui.label("Ranked by matching words, tags used together, nearby tests and frequency.")
        if not options:
            ui.label("No additional shared tags. You can enter a new tag in the editor.")
        tags = ui.select(options, label="Add tags", multiple=True, with_input=True).classes("w-full")
        env = ui.select(editor.svc.systems.environments(target), label="Set environment",
                        clearable=True).classes("w-full")
        unknown = [t for t in chips.value or [] if t.casefold() not in {k.casefold() for k in counts}]
        if unknown:
            ui.label("New or unmatched: " + ", ".join(unknown))

        def apply():
            existing = list(chips.value or [])
            seen = {tag.casefold() for tag in existing}
            for tag in tags.value or []:
                if tag.casefold() not in seen:
                    existing.append(tag)
                    seen.add(tag.casefold())
            chips.value = existing
            if env.value:
                editor.env_input.value = env.value
            dialog.close()

        action("Apply to draft", apply, True)


def pipeline(c):
    from webapp.services.pipeline import workflow
    cfg = request(c)
    dialog = window("Export GitHub Actions")
    with dialog.body:
        ui.label("New full-edition workflow for hosted Linux. Uses tags and browsers, one headless worker per "
                 "job. Review credentials, retention and account isolation before installing. No secrets exported.")
        ui.label(f"{cfg.system} / {cfg.env} · {', '.join(cfg.tags)} · {', '.join(cfg.browsers)}")
        cron = ui.input("Optional numeric cron (UTC)").classes("w-full")
        parts = ui.number("Isolated jobs", value=1, min=1, max=32, precision=0)
        days = ui.number("Artifact retention in days", value=14, min=1, max=90, precision=0)
        isolation = ui.checkbox("My runners use independent accounts and test data")

        def generate():
            try:
                count = int(parts.value or 0)
                if count > 1 and not isolation.value:
                    raise ValueError("Confirm account and data isolation first.")
                _, warnings = selected_cases(c.svc, cfg)
                if warnings or not c._selection()[1] or c.compare_select.value:
                    raise ValueError("Select valid tags, one environment and all matching tests.")
                content = workflow(cfg, count, cron.value or "", int(days.value or 0))
                ui.download(content.encode(), "autoplay-suite.yml")
            except ValueError as exc:
                ui.notify(str(exc), type="warning")
        action("Download workflow", generate, True)
