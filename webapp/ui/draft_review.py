"""Debounced diagnostics and explicit structural review in Generator."""
import copy
import json
import time

from nicegui import run, ui

from webapp.auth import guard
from webapp.services.draft_review import diagnose, review
from webapp.ui.workbench import action, window


def dirty(editor):
    editor.review_revision = getattr(editor, "review_revision", 0) + 1
    editor.review_at = time.monotonic() + .45
    label = getattr(editor, "live_note", None)
    if label and not label.is_deleted:
        label.text = "Draft changed · checking…"


def diagnostics(editor, page=False):
    note = editor.live_note = ui.label().classes("any-muted text-sm").props('aria-live="polite"')
    seen = -1
    busy = False

    async def check():
        nonlocal seen, busy
        revision = getattr(editor, "review_revision", 0)
        if (not editor.dirty or busy or revision == seen or time.monotonic() < getattr(editor, "review_at", 0)
                or note.is_deleted):
            return
        busy = True
        seen = revision
        try:
            data = json.loads(editor.code.value) if editor.json_mode else copy.deepcopy(editor.build())
            errors, warnings = await run.io_bound(diagnose, editor.svc, editor.gen.system, data, page)
            message = (f"Draft · {len(errors)} errors · {len(warnings)} warnings · "
                       + editor.svc.runs.masker.mask((errors or warnings or ["Structure checked"])[0]))
        except (ValueError, TypeError, KeyError, AttributeError, OSError, RuntimeError):
            message = "Draft incomplete · review JSON or use Check before saving."
        finally:
            busy = False
        if not note.is_deleted and revision == getattr(editor, "review_revision", 0) and editor.dirty:
            note.text = message

    ui.timer(.5, check)


async def inspect_draft(editor, page=False):
    system, svc = editor.gen.system, editor.svc
    data = copy.deepcopy(editor._current())
    if data is None or not guard("view", system=system):
        return
    rel, index = (editor.rel, None) if page else (editor.file, editor.index)
    dialog = window("Review draft")
    with dialog.body:
        status = ui.label(f"Comparing {rel} with the saved version…")
    try:
        result = await run.io_bound(review, svc, system, rel, index, editor.hash, data)
        if dialog.is_deleted:
            return
        diff, affected, peers, errors, warnings = result
    except (ValueError, KeyError, OSError, RuntimeError, TypeError, AttributeError) as exc:
        if not dialog.is_deleted:
            status.text = svc.runs.masker.mask(str(exc))
        return
    with dialog.body:
        status.text = f"{rel} · {len(diff)} changes · {len(errors)} errors · {len(warnings)} warnings"
        ui.label("Structural changes only. Values stay private. Saving still checks the file version.")
        for issue in (errors + warnings)[:15]:
            ui.label(svc.runs.masker.mask(issue)).classes("any-warn-line")
        ui.label(svc.runs.masker.mask("\n".join(diff) or "No changes")).classes("any-code whitespace-pre-wrap")
        ui.label(f"Potentially affected · {len(affected)} tests").classes("any-title")
        ui.label(", ".join(affected) or "No static references detected. Check dynamic uses separately.")
        if peers:
            ui.label("Similar steps · targets and field names only").classes("any-title")
        for score, tid, file, pos in peers:
            async def open_case(path=file, i=pos, name=tid):
                tc, _ = svc.tests.get(system, path, i)
                if editor.gen.system != system or tc.get("testCaseID") != name:
                    ui.notify("Source changed. Review again.", type="warning")
                    return
                dialog.close()
                await editor.open(path, i)

            with ui.row().classes("items-center"):
                ui.label(f"{score}% · {tid} · {file}")
                action("View source", open_case)
        if not page:
            action("Copy this case", lambda: (dialog.close(), editor.copy_dialog()))
