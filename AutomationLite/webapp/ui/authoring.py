"""Generator tools. Insert into a draft only, or preview a single-file tag edit."""
from __future__ import annotations

import copy
import json
from collections import OrderedDict

from nicegui import run, ui

from utils.data_sets import load_file, merged
from webapp.auth import audit, guard, ui_user
from webapp.services.authoring import TEMPLATES, bulk_preview, catalog, save_bulk
from webapp.services.env_config import is_secret
from webapp.services.json_files import ConflictError
from webapp.ui.workbench import action, window


async def library(editor):
    system = editor.gen.system
    svc = editor.svc
    items = await run.io_bound(catalog, svc, system)
    parent = window("Locator library")
    with parent.body:
        ui.label("Search across this system, then inspect usage before adding a field to the current draft.")
        query = ui.input("Page, field, locator, type or test").classes("w-full").props("clearable debounce=250")
        mode = ui.select(["All", "Shared selectors", "Review", "No test references"], value="All",
                         label="Filter").classes("w-full")
        choice = ui.select({}, label="Matching fields", with_input=True).classes("w-full")
        detail = ui.label().classes("any-small break-all")
        snippet = ui.select(list(TEMPLATES), label="Or choose a template", clearable=True).classes("w-full")
        name = ui.input("New field name").classes("w-full")
        preview = ui.label().classes("any-code mono p-3 break-all")

        def render():
            item = items[choice.value] if choice.value is not None else None
            if item and not snippet.value:
                key = system, item["page"], item["field"]
                health = editor.health.get(key)
                detail.text = " · ".join(filter(None, [
                    item["quality"], item["duplicate"], health.summary if health else "No identity history",
                    f"Used by {len(item['uses'])} tests: " + ", ".join(sorted(item["uses"])),
                    ", ".join(item["peers"])]))
                name.value = item["field"]
                preview.text = json.dumps(item["cfg"], ensure_ascii=False)
            else:
                detail.text = "Review and customize the draft before saving."
                preview.text = json.dumps(TEMPLATES[snippet.value]) if snippet.value else ""

        def search():
            terms = (query.value or "").casefold().split()
            options = {}
            for i, row in enumerate(items):
                if mode.value == "Shared selectors" and not row["duplicate"]:
                    continue
                if mode.value == "No test references" and row["uses"]:
                    continue
                if mode.value == "Review" and not row["quality"].startswith("Review"):
                    continue
                label = f"{row['page']}.{row['field']} · {row['cfg'].get('type', '')} · {len(row['uses'])} tests"
                haystack = (label + " " + row["selector"] + " " + " ".join(row["uses"])).casefold()
                if all(word in haystack for word in terms):
                    options[i] = label
            choice.set_options(options, value=next(iter(options), None))
            render()

        def insert():
            field_name = (name.value or "").strip()
            if not guard("edit", "insert field", system=system) or editor.gen.system != system:
                return
            if not preview.text or not field_name or field_name in {r.name for r in editor.rows}:
                ui.notify("Select a field and supply an unused name.", type="warning")
                return
            from webapp.ui.generator import FieldRow
            editor.rows.append(FieldRow(field_name, json.loads(preview.text)))
            editor.field_filter = ""
            editor.touch()
            editor.fields_view.refresh()
            parent.close()

        async def open_source():
            if choice.value is not None:
                item = items[choice.value]
                parent.close()
                await editor.gen.open_page(item["page"])

        choice.on_value_change(lambda: (snippet.set_value(None), render()))
        snippet.on_value_change(render)
        query.on_value_change(search)
        mode.on_value_change(search)
        search()
        with ui.row():
            action("Open source page", open_source)
            action("Insert into draft", insert, True)


def tags(editor):
    svc, system = editor.svc, editor.gen.system
    if editor.dirty or not guard("edit", "bulk tags", system=system):
        ui.notify("Use a saved test file with edit access.", type="warning")
        return
    rel = editor.file
    data, digest = svc.tests.load_file(system, rel)
    dialog = window("Bulk tags")
    with dialog.body:
        ui.label(f"Only {rel} will change. Removal matches exact spelling.")
        ids = {i: f"{i+1}. {tc['testCaseID']}" for i, tc in enumerate(data["testCases"])}
        targets = ui.select(ids, multiple=True, label="Test cases", with_input=True).classes("w-full")
        action("Select file", lambda: targets.set_value(list(ids)))
        add = ui.input_chips("Add tags").classes("w-full")
        remove = ui.select(svc.catalog.load(system).all_tags(), multiple=True, label="Remove tags").classes("w-full")

        def show():
            try:
                plan = bulk_preview(svc, system, rel, targets.value, add.value or [], remove.value or [])
                if digest != plan[2]:
                    raise ValueError("File changed. Reopen this dialog.")
            except (ValueError, OSError) as exc:
                ui.notify(str(exc), type="warning")
                return
            confirm = window("Confirm tag changes")
            with confirm.body:
                for tid, old, new in plan[0]:
                    ui.label(f"{tid} · {', '.join(old)} → {', '.join(new)}")

                async def apply():
                    if not guard("edit", "bulk tags", system=system) or editor.dirty:
                        return
                    try:
                        save_bulk(svc, system, rel, plan)
                    except (ValueError, OSError, ConflictError) as exc:
                        ui.notify(str(exc), type="warning")
                        return
                    audit("test.bulk_tags", rel, system=system, count=len(plan[0]))
                    confirm.close()
                    dialog.close()
                    editor.reload_list()
                    await editor.open(rel, editor.index)

                action("Apply tags", apply, True)
        action("Preview changes", show, True)


def data_preview(editor):
    tc = editor._current()
    if not tc or not tc.get("dataSet"):
        ui.notify("Select a data set first.")
        return
    if not guard("edit", "preview data", system=editor.gen.system):
        return
    try:
        defaults, sets = load_file(editor.svc.settings.workspace, tc["dataSet"])
    except ValueError as exc:
        ui.notify(str(exc), type="warning")
        return
    dialog = window("Data preview")
    with dialog.body:
        ui.label("Merged defaults and set values. Secret keys and environment references stay hidden.")
        index = ui.select(list(sets), value=next(iter(sets)), label="Variation").classes("w-full")
        values = ui.label().classes("whitespace-pre-wrap break-all")

        def render():
            row = merged(defaults, sets[index.value])
            mask = editor.svc.runs.masker.mask
            values.text = "\n".join(f"{k} = " + ("[hidden]" if is_secret(k) or "ENV." in str(v) else mask(str(v)))
                                    for k, v in row.items())
        index.on_value_change(render)
        render()


# Session-only recovery. Never put unsaved application values in localStorage or the workspace.
_drafts = OrderedDict()


def draft_key(editor):
    gen = editor.gen
    user = ui_user()
    if not user or not gen._browser or not user.can("edit", gen.system):
        return None
    return (gen._browser, user.username, gen.system, getattr(editor, "file", None),
            getattr(editor, "index", None), getattr(editor, "rel", None), editor.hash)


def remember(editor):
    if not editor.dirty:
        return
    key = draft_key(editor)
    if not key:
        return
    try:
        value = json.loads(editor.code.value) if editor.json_mode else editor.build()
        if isinstance(value, dict) and len(json.dumps(value)) <= 500000:
            _drafts[key] = copy.deepcopy(value)
            _drafts.move_to_end(key)
            while len(_drafts) > 32:
                _drafts.popitem(last=False)
    except (ValueError, TypeError, AttributeError):
        pass


def recover(editor):
    if editor.dirty or not guard("edit", "recover draft", system=editor.gen.system):
        ui.notify("Open the saved version before recovering a draft.", type="warning")
        return
    value = _drafts.get(draft_key(editor))
    if not value:
        ui.notify("No matching draft for this file version in this browser session.")
        return
    editor.json_mode = False
    original = getattr(editor, "orig_names", None)
    editor._set_model(copy.deepcopy(value))
    if original is not None:
        editor.orig_names = original  # preserve removal and rename checks against the saved page
    editor.touch()
    ui.notify("Recovered into the editor. Review before saving.")
