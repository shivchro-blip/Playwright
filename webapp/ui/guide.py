"""On-demand workspace handover. Include identifiers and counts only."""
from nicegui import run, ui

from webapp.auth import guard
from webapp.edition import LITE
from webapp.services.authoring import catalog
from webapp.services.workbench import missing_tags, snapshot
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
    return svc.runs.masker.mask("\n".join(lines))


async def guide(panel):
    system = panel.system
    if not system or not guard("view", system=system):
        return
    dialog = window("Workspace guide")
    with dialog.body:
        status = ui.label("Checking workspace references…")
    try:
        content = await run.io_bound(build, panel.svc, system)
    except (OSError, ValueError, KeyError, TypeError):
        status.text = "Check workspace files before generating a guide."
        return
    if dialog.is_deleted:
        return
    with dialog.body:
        status.text = "Review internal names before sharing. Refresh by reopening the guide."
        action("Download handover", lambda: ui.download(content.encode(), "workspace-guide.txt"))
        ui.label(content).classes("whitespace-pre-wrap break-words w-full")
