"""Live workspace handover. Export reviewed metadata without test values or credentials."""
from datetime import datetime
from nicegui import run, ui

from webapp.auth import guard
from webapp.edition import LITE
from webapp.services.authoring import catalog
from webapp.services.workbench import missing_tags, snapshot
from webapp.ui.live import live
from webapp.ui.workbench import action, window


def build(svc, system):
    model = snapshot(svc)
    tags = svc.catalog.load(system)
    fields = catalog(svc, system)
    envs = svc.systems.environments(system)
    lines = [f"Workspace guide · {system}", "Environments · " + ", ".join(envs),
             "Tags · " + ", ".join(tags.all_tags()),
             "1. In Generator, copy an existing test to a new ID. Choose a tag for the first run.",
             "2. Search Pages → Locator library before adding a field. Check labels and role names on the page.",
             "3. Review data variants and save. In Control check Readiness, then run one test on a safe environment.",
             "4. Open History → Run summary. For a failure choose Investigate and compare the last pass.",
             "5. Save a preset for the next run. Review the selection whenever a tag changes.",
             "", f"Review · {len(tags.errors)} catalog errors · {sum(t.duplicate for t in tags.tests)} duplicate IDs",
             f"{sum(bool(f['peers']) for f in fields)} fields share selectors · "
             f"{sum(not f['uses'] for f in fields)} without detected references",
             "Check shared components and dynamic references before editing.", "", "Test dependencies"]
    for (s, tid), entry in sorted(model.tests.items()):
        if s != system:
            continue
        refs = model.footprint(system, tid)
        lines.append(f"{tid} · {entry.rel} · tags {', '.join(entry.tags)} · pages {', '.join(sorted(refs.pages))}"
                     f" · common actions {', '.join(sorted(refs.common))} · reused {', '.join(sorted(refs.tests))}")
    lines.extend(["", "Fields · number of tests using each field"])
    for f in fields:
        lines.append(f"{f['page']}.{f['field']} · {len(f['uses'])} · {f['duplicate'] or f['quality']}")
    if not LITE:
        from webapp.services.app_map import map_for
        lines.extend(["", "Journeys · owner · priority · test IDs"])
        for journey in svc.journeys.store.list(system):
            lines.append(f"{journey.name} · {journey.owner or 'Unassigned'} · {journey.criticality} · "
                         + ", ".join(journey.tests))
        graph = map_for(svc, system)
        lines.extend(["", "Application map · open Map for details"])
        lines.extend(f"{x.name} · {x.state} · {len(x.tests)} tests" for x in graph.screens)
        lines.extend(f"{x.source} → {x.target} · {x.tests} tests" for x in graph.moves)
        lines.extend(["", "Schedules · server time"])
        for s in svc.schedules.list():
            if s.system == system:
                stale = s.env not in envs or missing_tags(tags, s.tags) or not tags.select(s.tags)
                lines.append(f"{s.name} · {s.env} · {s.cron} · {'enabled' if s.enabled else 'off'}"
                             + (" · review selection" if stale else ""))
    lines.extend(["", "Latest completed run per environment"])
    for env in envs:
        recent = svc.runs.query(system, env, finished_only=True, limit=1)
        if recent:
            last = recent[0]
            lines.append(f"{env} · {last.id} · {last.status} · {last.finished_at} · {last.counts()}")
        else:
            lines.append(f"{env} · no completed run")
    return svc.runs.masker.mask("\n".join(lines))


async def guide(panel):
    system = panel.system
    if not system or not guard("view", system=system):
        return
    dialog = window("Workspace guide")
    dirty = True
    busy = False

    def changed():
        nonlocal dirty
        dirty = True

    async def refresh(export=False):
        nonlocal dirty, busy
        if busy or dialog.is_deleted or not (dirty or export):
            return
        if not guard("view", system=system):
            dialog.close()
            return
        busy, dirty = True, False
        download.disable()
        status.text = "Checking workspace references…"
        try:
            content = await run.io_bound(build, panel.svc, system)
            if dialog.is_deleted or not content:
                return
            if dirty:
                status.text = "Workspace changed during generation. Refreshing…"
                return
            preview.text = content
            status.text = f"Updated at {datetime.now():%H:%M:%S} · Review internal names before sharing."
            if export:
                ui.download(content.encode(), "workspace-guide.txt")
        except (OSError, ValueError, KeyError, TypeError):
            if not dialog.is_deleted:
                preview.text = ""
                status.text = "Check workspace files and try downloading again."
        finally:
            busy = False
            if not dialog.is_deleted:
                download.enable()

    async def export_current():
        await refresh(export=True)

    with dialog.body:
        status = ui.label()
        action("Practice a repair", practice)
        download = action("Download handover", export_current)
        preview = ui.label().classes("whitespace-pre-wrap break-words w-full")
        subscription = live(panel.svc.bus, ["workspace", "schedule", "run"], changed,
                            when=lambda e: e["topic"] != "run" or e.get("change") in ("finished", "deleted"),
                            fallback=None)
        dialog.on("hide", subscription.stop)
        ui.timer(2, refresh)
    await refresh()


def practice():
    """A guided rehearsal that cannot invoke a runner or editor."""
    dialog = window("Practice a repair")
    steps = [
        ("Control requests QA. Preview run shows an explicit dev override on the test. Which target applies?",
         "Use dev for the review", "Assume QA", "An explicit case environment takes precedence. "
         "Confirm permission before starting a run."),
        ("AdvancedSearchForm.allWords failed on Chromium. The field is shared. What comes first?",
         "Replace the shared locator", "Compare evidence", "Check the last pass, trace and screenshot. "
         "Use Review page to see the impact before changing a shared field."),
        ("Only the large data variant failed. Which retry preserves the evidence?",
         "Review group retry", "Run every variant", "Check the original browser, data variant and environment. "
         "Start only the reviewed selection, then compare the new result with the original."),
    ]
    with dialog.body:
        ui.label("Simulation only. No file changes, browser sessions or runs.")
        position = 0

        @ui.refreshable
        def render():
            nonlocal position

            def advance():
                nonlocal position
                position = (position + 1) % (len(steps) + 1)
                render.refresh()

            if position == len(steps):
                ui.label("Practice complete · preview the target, inspect evidence, then retry the smallest scope.")
                action("Practice again", advance)
                return
            question, left, right, hint = steps[position]
            ui.label(f"{position + 1} of {len(steps)} · {question}")

            def answer(correct):
                feedback.text = ("Correct. " if correct else "Try again. ") + hint
                next_step.set_visibility(correct)

            action(left, lambda: answer(position != 1))
            action(right, lambda: answer(position == 1))
            feedback = ui.label().props('aria-live="polite"')
            next_step = action("Continue practice", advance, True)
            next_step.set_visibility(False)

        render()
