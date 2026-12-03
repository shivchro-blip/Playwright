"""The steps of a test case, in a popup: opened from the Tests table of the Control tab, so the steps can be read
without going to the Generator. Same look as the test details of a result; what is shown comes from the test case's
own file as it is now (step number, what it is, and for a page the fields it fills, never their values)."""
from __future__ import annotations

from nicegui import ui

from webapp.state import services
from webapp.ui.components import icon_button, split_test_id, text
from webapp.ui.test_details import STEP_KIND


def open_test_steps(system: str, row: dict) -> None:
    """row: a Tests table row (test_id, file, tag_list, description)."""
    test_id, rel_file = str(row.get("test_id") or ""), str(row.get("file") or "")
    name, code = split_test_id(test_id)
    try:
        steps, problem = services().catalog.steps_of(system, rel_file, test_id), ""
    except ValueError as e:
        steps, problem = [], str(e)

    # at the page's layout, not in the Tests table: the table redraws when the selection changes and would take an
    # open dialog with it
    with ui.context.client.layout, ui.dialog().props("maximized=false") as dialog, \
            ui.card().classes("any-app any-dialog any-details").props('role="dialog" aria-label="Test case steps"'):
        with ui.element("div").classes("any-details-head"):
            with ui.element("div").classes("min-w-0"):
                text("div", "Test case", "any-eyebrow")
                text("h2", name, "any-title any-details-name")
                with ui.element("div").classes("any-meta"):
                    if code:
                        text("span", code, "v")
                    text("span", rel_file, "v")
                    text("span", f"{len(steps)} step{'' if len(steps) == 1 else 's'}", "v") \
                        .props('data-testid="steps-count"')
                description = str(row.get("description") or "").strip()
                if description:
                    text("div", description, "any-muted text-sm")
                tags = list(row.get("tag_list") or [])
                if tags:
                    with ui.element("div").classes("any-tags"):
                        for tag in tags:
                            text("span", str(tag), "any-tag")
            with ui.element("div").classes("any-toolbar"):
                icon_button("x", "Close", dialog.close)
        if problem:
            text("div", problem, "any-err-line").props('data-testid="steps-problem"')
        elif not steps:
            text("div", "This test case has no steps.", "any-muted").props('data-testid="steps-empty"')
        else:
            with ui.element("section").classes("any-run-steps").props('data-testid="test-steps"'):
                text("div", "Steps", "any-eyebrow")
                with ui.element("ol").classes("any-run-step-list"):
                    for step in steps:
                        with ui.element("li").classes("any-run-step"):
                            text("span", str(step["n"]), "any-run-step-n")
                            with ui.element("span").classes("any-run-step-what"):
                                text("span", str(step["label"]), "any-run-step-label")
                                text("span", STEP_KIND.get(str(step["kind"]), ""), "any-run-step-kind")
                            if step["fields"]:
                                text("div", ", ".join(step["fields"]), "any-run-step-fields")
    dialog.open()
