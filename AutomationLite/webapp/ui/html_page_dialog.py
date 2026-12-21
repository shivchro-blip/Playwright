"""Generator: build a page's fields and its first test step from pasted HTML (no browser, no login).

The fields built from the HTML are compared with every page of the system (webapp/services/html_match.py): a field the
page already has is reused under its own name, so the step uses it and nothing is added twice; only what is new is
added. Opened from a page (Pages) it works on that page; opened from a test case (Test cases) it finds the page itself.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from nicegui import run, ui

from utils import page_components
from webapp.auth import audit, guard
from webapp.services import html_match, html_page, page_conventions
from webapp.state import services
from webapp.ui.components import _describe, copy_button, icon_button, text
from webapp.ui.components import field as labelled
from webapp.ui.theme import icon

if TYPE_CHECKING:
    from webapp.ui.generator import PageEditor

MAX_HTML = 2_000_000  # characters; a page's compact HTML is a few thousand
NEW_PAGE = "__new__"
LOCATOR_KEYS = ("locator", "within", "index")


def renamed(form_data: dict, names: dict[str, str]) -> dict:
    """The formData with each field under the name the person gave it in the dialog."""
    return {names.get(key, key): value for key, value in form_data.items()}


@dataclass
class Row:
    f: html_page.FieldDraft
    existing: html_match.Existing | None
    add: Any = None       # checkbox: put the field on the page (new fields only)
    name: Any = None      # input: its name (new fields only)
    step: Any = None      # checkbox: in the first step
    replace: Any = None   # checkbox: give the existing field this sturdier locator

    def final_name(self) -> str:
        if self.existing is not None:
            return self.existing.field
        return (self.name.value or self.f.name).strip() or self.f.name if self.name is not None else self.f.name


def replaced(cfg: dict, new: dict) -> dict:
    """An existing field's config with the built field's locator (and its within / index), the rest kept."""
    out = {k: v for k, v in cfg.items() if k not in (*LOCATOR_KEYS, "role")}
    out.update({k: new[k] for k in LOCATOR_KEYS if k in new})
    return out


def system_pages(svc, system: str, editor: PageEditor) -> tuple[dict[str, dict], dict[str, str], dict[str, set]]:
    """(screen -> page with its fields expanded, screen -> rel, screen -> its own field names). The page open in
    the editor is taken as it is there, saved or not."""
    pom = svc.pom
    index = pom.screen_index(system)
    find = pom.lookup(system)
    pages: dict[str, dict] = {}
    own: dict[str, set] = {}

    def expanded(data: dict) -> dict:
        try:
            fields = page_components.expand_fields(data, find)
        except page_components.ComponentError:
            fields = data.get("fields") or {}
        return {k: v for k, v in fields.items() if isinstance(v, dict)}

    for name in index:
        raw = find(name)
        if isinstance(raw, dict) and not page_components.is_component(raw):
            pages[name] = {**raw, "fields": expanded(raw)}
            own[name] = set((raw.get("fields") or {}).keys())
    if editor.rel:
        name = editor._page_name()
        fields = {r.name: dict(r.cfg) for r in editor.rows}
        pages[name] = {**editor.page, "fields": expanded({**editor.page, "fields": fields})}
        own[name] = set(fields)
        index.setdefault(name, editor.rel)
    return pages, index, own


def open_html_page(editor: PageEditor, *, for_test: bool = False, html: str = "") -> None:
    from webapp.ui.generator import FieldRow, FormRow, StepModel, value_kind, value_text  # editor imports this module

    svc = services()
    gen = editor.gen
    system = gen.system
    if not system:
        ui.notify("Pick a system first", type="warning")
        return
    if for_test and gen.tests.file is None:
        ui.notify("Open a test case first; the step is added to it.", type="warning")
        return
    state: dict = {"draft": None, "match": None, "rows": [], "extra": [], "notes": [], "screen": "",
                   "target": editor._page_name() if editor.rel and not for_test else None,
                   "pages": {}, "index": {}, "own": {}, "profile": {}}

    # held by the Generator itself: the page and test editors are redrawn while it is open (opening another page,
    # adding the step), which would take a dialog drawn inside them away
    with gen.root, ui.dialog().props("persistent") as dialog, ui.card() \
            .classes("any-app any-dialog any-details").props('role="dialog" aria-label="Add fields from pasted HTML"'):
        with ui.element("div").classes("any-details-head"):
            with ui.element("div").classes("min-w-0"):
                text("div", "Build", "any-eyebrow")
                with ui.element("div").classes("any-run-title"):
                    text("h2", "Step from HTML" if for_test else "Page from HTML", "any-title any-details-name")
                    text("span", gen.tests.file if for_test else editor._page_name(), "any-tc-code")
            icon_button("x", "Close", dialog.close)
        ui.label("Paste the page's HTML (tools/compact_html.py makes it short). Its fields are compared with every "
                 f"page of {system}: a field a page already has is reused under its name, and only the new ones are "
                 "added. Nothing is sent anywhere and no login is needed.").classes("any-muted text-sm")
        with labelled("Page HTML", "html-in"):
            html_in = ui.textarea(placeholder="<div id=\"controls-div\"> ...", value=html) \
                .props('for="html-in" data-testid="html-input" outlined autogrow input-style="max-height:14rem" '
                       'spellcheck="false"').classes("w-full mono-input")
        with ui.element("div").classes("any-dialog-actions is-start"):
            build_button = ui.button("Build", icon=icon("sparkles"), color=None) \
                .props('data-testid="html-build"').classes("any-primary")
            ui.label("Conventions: Data/pageConventions.json, else the built-in profile the HTML looks like.") \
                .classes("any-muted text-xs")
        result = ui.element("div").classes("flex flex-col gap-2 w-full")

        def target() -> str | None:
            value = state["target"]
            return None if value in (None, NEW_PAGE) else value

        def screen_name() -> str:
            if for_test:
                return target() or (state.get("new_name") and state["new_name"].value.strip()) or \
                    state["draft"].page_name
            return state.get("screen") or editor._page_name()

        def ticked_extra() -> list[tuple[html_match.Existing, bool]]:
            return [(ex, forward) for ex, forward, box in state["extra"] if box.value]

        def steps_for(**options) -> list[dict]:
            rows: list[Row] = state["rows"]
            existing = {r.f.name: r.existing for r in rows if r.existing is not None}
            names = {r.f.name: r.final_name() for r in rows}
            chosen = {r.f.name for r in rows if r.step.value} if not options else None
            return html_match.compose(state["draft"], screen_name(), chosen, names, existing, ticked_extra(),
                                      **options)

        @ui.refreshable
        def steps_panel() -> None:
            if state["draft"] is None:
                return
            for title, options in (("Step: what the page requires, each question answered No", {}),
                                   ("Step: every question answered Yes, what that reveals filled in",
                                    {"prefer": "Yes", "include_hidden": True})):
                source = json.dumps(steps_for(**options), indent=2, ensure_ascii=False)
                with ui.element("div").classes("flex flex-col gap-1 w-full"):
                    with ui.element("div").classes("flex items-center gap-2"):
                        text("div", title, "any-eyebrow")
                        copy_button(source, f"Copy: {title}")
                    ui.code(source, language="json").classes("w-full").props('data-testid="html-steps"')

        def match_banner(m: html_match.Match) -> None:
            if m.error:
                ui.label(m.error).classes("any-muted text-sm").props('data-testid="html-match"')
                return
            best = m.best
            with ui.element("div").classes("flex flex-col gap-1 w-full").props('data-testid="html-match"'):
                if for_test:
                    options = {s.page: f"{s.page} ({'title matches, ' if s.title else ''}{s.shared} of its fields "
                                       f"found)" for s in m.ranking[:6] if s.title or s.shared}
                    options[NEW_PAGE] = "New page..."
                    with ui.element("div").classes("flex items-end gap-3 flex-wrap"):
                        with labelled("Page", "html-target"):
                            ui.select(options, value=state["target"], on_change=lambda e: retarget(e.value)) \
                                .props('for="html-target" data-testid="html-target" outlined dense') \
                                .classes("w-96")
                        if state["target"] == NEW_PAGE:
                            folders = sorted({r.rel.rpartition("/")[0] for r in svc.pom.list_pages(system)} - {""},
                                             key=str.casefold)
                            with labelled("Folder (optional)", "html-new-folder"):
                                state["new_folder"] = ui.select(folders, with_input=True, new_value_mode="add-unique",
                                                                clearable=True) \
                                    .props('for="html-new-folder" dense outlined').classes("w-56")
                            with labelled("Page name", "html-new-name"):
                                state["new_name"] = ui.input(value=state["draft"].page_name) \
                                    .props('for="html-new-name" data-testid="html-new-name" dense outlined') \
                                    .classes("w-56 mono-input")
                                state["new_name"].on_value_change(lambda: steps_panel.refresh())
                    if best is None:
                        ui.label("No page of this system has these fields: they go on a new page.") \
                            .classes("any-muted text-sm")
                    return
                here = target()
                score = m.score(here) if here else None
                if best is not None and best.page != here:
                    with ui.element("div").classes("flex items-center gap-2 flex-wrap"):
                        why = "its title matches" if best.title else f"{best.shared} of its fields are on it"
                        ui.label(f"This HTML looks like page {best.page} ({why}). Open it to reuse its fields; "
                                 f"here they are compared with {here}.").classes("text-sm")
                        ui.button(f"Open {best.page}", icon=icon("arrow-right"), color=None,
                                  on_click=lambda: open_other(best.page)) \
                            .props('data-testid="html-open-best"').classes("any-btn is-32")
                elif score is not None:
                    ui.label(f"This is {here}: {score.shared} of the fields built from this HTML are already on it "
                             "and are reused under their names.").classes("text-sm")

        def render(notes: list[str]) -> None:
            draft: html_page.PageDraft = state["draft"]
            m: html_match.Match = state["match"]
            result.clear()
            state.update(rows=[], extra=[], notes=notes)
            with result:
                if not draft.fields:
                    with ui.element("div").classes("any-error-box"):
                        text("div", "Nothing to build", "any-eyebrow")
                        text("pre", "\n".join(draft.notes + notes) or "No fields were found in this HTML.",
                             "any-pre is-error")
                    return
                text("div", f"{len(draft.fields)} fields found - conventions: {draft.profile}", "any-eyebrow") \
                    .props('data-testid="html-found"')
                all_notes = notes + draft.notes
                if all_notes:
                    with ui.element("div").classes("flex flex-col gap-1 w-full min-w-0") \
                            .props('data-testid="html-notes"'):
                        for note in all_notes:
                            ui.label(note).classes("any-muted text-sm w-full") \
                                .style("white-space: normal; overflow-wrap: anywhere")
                match_banner(m)
                here = target()
                same = m.same(here) if here else {}
                own = state["own"].get(here, set())
                taken = set(state["pages"].get(here, {}).get("fields", {})) if here else set()
                if not for_test:
                    with ui.element("div").classes("flex items-end gap-3 flex-wrap"):
                        with labelled("Page name used in the steps", "html-screen"):
                            screen = ui.input(value=editor._page_name() or draft.page_name) \
                                .props('for="html-screen" data-testid="html-screen"').classes("w-72 mono-input")
                        ui.label("Add: puts the field on this page. Step: includes it in the first step below. "
                                 "Existing: the page has it already, under the name shown.") \
                            .classes("any-muted text-xs pb-2")
                    state["screen"] = screen.value
                    screen.on_value_change(lambda e: (state.update(screen=e.value or ""), steps_panel.refresh()))
                default = draft.default_names()
                with ui.element("div").classes("any-scan-list").props('data-testid="html-fields"'):
                    with ui.element("div").classes("any-scan-row any-muted text-xs"):
                        ui.label("Add").classes("w-10")
                        ui.label("Step").classes("w-10")
                        ui.label("Field").classes("w-56")
                    for f in draft.fields:
                        state["rows"].append(field_row(f, same.get(f.name), default, here, own, taken, m))
                extra_rows(m, here)
                for note in m.twice.get(here, []) if here else []:
                    ui.label(f"On {here}: {note}; the first is used.").classes("any-muted text-xs")
                steps_panel()
                with ui.element("div").classes("any-dialog-actions"):
                    ui.button("Cancel", color=None, on_click=dialog.close).classes("any-btn is-38")
                    if for_test:
                        ui.button("Add step to this test", icon=icon("list-plus"), color=None,
                                  on_click=add_step_to_test).props('data-testid="html-add-step"') \
                            .classes("any-primary")
                    else:
                        ui.button("Add steps to the open test", icon=icon("list-plus"), color=None,
                                  on_click=add_to_test).props('data-testid="html-add-test"').classes("any-btn is-38")
                        ui.button("Add selected fields to this page", icon=icon("plus"), color=None,
                                  on_click=add_fields).props('data-testid="html-add"').classes("any-primary")

        def field_row(f, ex, default, here, own, taken, m) -> Row:
            row = Row(f, ex)
            with ui.element("div").classes("any-scan-row"):
                row.add = ui.checkbox(value=ex is None).props(f'aria-label="Add {f.name} to the page"')
                row.add.set_enabled(ex is None)
                row.step = ui.checkbox(value=f.name in default).props(f'aria-label="{f.name} in the step"')
                row.step.on_value_change(lambda: steps_panel.refresh())
                if ex is not None:
                    with ui.element("div").classes("w-56 flex items-center gap-1 min-w-0"):
                        text("span", ex.field, "mono truncate")
                        text("span", "existing", "any-pill pill-passed")
                else:
                    row.name = ui.input(value=f.name).props('aria-label="Field name" dense') \
                        .classes("w-56 mono-input")
                    row.name.on_value_change(lambda: steps_panel.refresh())
                text("span", f.cfg.get("type", ""), "any-tag")
                with ui.element("div").classes("min-w-0 flex-1"):
                    shown = ex.cfg if ex is not None else f.cfg
                    text("div", _describe({k: v for k, v in shown.items() if k in LOCATOR_KEYS}),
                         "any-small mono truncate")
                    extra = ", ".join(f"{k}={v}" for k, v in shown.items() if k in ("autoGen", "typeKeys"))
                    others = [f"{o.page}.{o.field}" for o in m.elsewhere(here or "", f.name)]
                    flags = [x for x in (f.label[:60], extra, "required" if f.required else "",
                                         "hidden when captured" if f.hidden else "",
                                         f"on {here} as {ex.field}" if ex is not None else "",
                                         "name taken: added with a number" if ex is None and f.name in taken else "",
                                         ("also on " + ", ".join(others)) if others else "") if x]
                    text("div", " - ".join(flags), "any-muted text-xs truncate")
                    if ex is not None and ex.fragile and not html_match.fragile(f.cfg) \
                            and ex.cfg.get("locator") != f.cfg.get("locator") and ex.field in own:
                        with ui.element("div").classes("flex items-center gap-1 min-w-0"):
                            row.replace = ui.checkbox("Replace its locator", value=False) \
                                .props(f'dense aria-label="Replace the locator of {ex.field}"')
                            text("span", f"{f.cfg.get('locator')} (now held by its place in the page)",
                                 "any-muted text-xs mono truncate")
            return row

        def extra_rows(m: html_match.Match, here: str | None) -> None:
            fields = m.extra.get(here, []) if here else []
            if not fields:
                return
            phrases = state["profile"].get("forward_buttons") or []
            text("div", f"Also on {here} and in this HTML (not built from it)", "any-eyebrow")
            with ui.element("div").classes("any-scan-list").props('data-testid="html-extra"'):
                for ex in fields:
                    forward = html_match.is_forward(ex, phrases)
                    with ui.element("div").classes("any-scan-row"):
                        ui.element("div").classes("w-10")
                        box = ui.checkbox(value=forward).props(f'aria-label="{ex.field} in the step"')
                        box.on_value_change(lambda: steps_panel.refresh())
                        with ui.element("div").classes("w-56 flex items-center gap-1 min-w-0"):
                            text("span", ex.field, "mono truncate")
                            text("span", "existing", "any-pill pill-passed")
                        text("span", ex.cfg.get("type", ""), "any-tag")
                        with ui.element("div").classes("min-w-0 flex-1"):
                            text("div", _describe({k: v for k, v in ex.cfg.items() if k in LOCATOR_KEYS}),
                                 "any-small mono truncate")
                            text("div", "moves on: clicked at the end of the step" if forward else "",
                                 "any-muted text-xs truncate")
                    state["extra"].append((ex, forward, box))

        def retarget(value: str) -> None:
            state["target"] = value
            render(state["notes"])

        async def open_other(name: str) -> None:
            source = html_in.value or ""
            dialog.close()
            await gen.open_page(name)
            if gen.pages.rel and gen.pages._page_name() == name:
                open_html_page(gen.pages, html=source)

        def put_on_page(page_editor: PageEditor) -> tuple[list[str], list[str]]:
            """The ticked new fields and the ticked locator replacements, onto the open page (not saved)."""
            taken = {r.name for r in page_editor.rows}
            added: list[str] = []
            replaced_names: list[str] = []
            for row in state["rows"]:
                if row.existing is not None:
                    if row.replace is not None and row.replace.value:
                        own = next((r for r in page_editor.rows if r.name == row.existing.field), None)
                        if own is not None:
                            own.cfg = replaced(own.cfg, row.f.cfg)
                            replaced_names.append(own.name)
                    continue
                if not row.add.value:
                    continue
                base = row.final_name()
                final, n = base, 2
                while final in taken:
                    final, n = f"{base}{n}", n + 1
                taken.add(final)
                if row.name is not None and final != base:
                    row.name.value = final  # the step then uses the name the field got
                page_editor.rows.append(FieldRow(final, dict(row.f.cfg)))
                added.append(final)
            title = state["draft"].title  # the run then checks it is on this screen before it fills anything
            if (added or replaced_names) and title and not page_editor.page.get("titleLocator") \
                    and not page_editor.page.get("titleContains"):
                page_editor.page.update(title)
            if added or replaced_names:
                page_editor.field_filter = ""
                page_editor.touch()
                page_editor.editor.refresh()
            return added, replaced_names

        def append_steps(steps: list[dict]) -> int:
            tests = gen.tests
            form = steps[0]["formData"]
            rows = [FormRow(k, value_kind(v), value_text(v, value_kind(v))) for k, v in form.items()]
            tests.steps.append(StepModel("screen", steps[0]["screen"], rows, True))
            if len(steps) > 1:
                tests.steps.append(StepModel("commonAction", steps[1]["commonAction"]))
            tests.load_refs()
            tests.touch()
            tests.steps_view.refresh()
            return len(rows)

        def add_fields() -> None:
            if not guard("edit", "add fields from HTML", system=system):
                return
            added, changed = put_on_page(editor)
            if not added and not changed:
                ui.notify("Tick the fields to add (existing fields are already on the page).", type="warning")
                return
            audit("page.html", f"{system}/{editor.rel}", added=len(added), replaced=len(changed))
            dialog.close()
            parts = [f"added {len(added)} field(s)" if added else "", f"new locator for {', '.join(changed)}"
                     if changed else ""]
            ui.notify("; ".join(p for p in parts if p).capitalize() + "; review them and Save the page.",
                      type="positive")

        def add_to_test() -> None:
            if gen.tests.file is None:
                ui.notify("Open a test case in Test cases first; its steps are added to it.", type="warning")
                return
            count = append_steps(steps_for())
            audit("testcase.html_steps", f"{system}/{gen.tests.file}", fields=count)
            dialog.close()
            ui.notify("Steps added to the open test case; save the page first so the step can find it, "
                      "then review and Save the test.", type="positive", multi_line=True)

        async def add_step_to_test() -> None:
            if not guard("edit", "add a step from HTML", system=system):
                return
            pages = gen.pages
            if state["target"] == NEW_PAGE:
                name = (state["new_name"].value or "").strip()
                folder = (state["new_folder"].value or "").strip() if state.get("new_folder") else ""
                if pages.dirty and not await _confirm_discard():
                    return
                try:
                    rel = svc.pom.create(system, folder, name)
                except Exception as e:  # noqa: BLE001 - a bad name or a file that exists: say so, change nothing
                    ui.notify(str(e), type="warning")
                    return
                audit("page.create", f"{system}/{rel}")
                pages.dirty = False
                await pages.open(rel)
                pages.list_view.refresh()
            else:
                rel = state["index"].get(target() or "")
                if not rel:
                    ui.notify("Pick the page this HTML is.", type="warning")
                    return
                if pages.rel != rel:
                    await pages.open(rel)
            if pages.rel != rel:
                return  # the open page had unsaved changes and the person kept them
            added, changed = put_on_page(pages)
            count = append_steps(steps_for())
            audit("testcase.html_steps", f"{system}/{gen.tests.file}", fields=count, added=len(added))
            dialog.close()
            page = pages._page_name()
            if added or changed:
                ui.notify(f"Step added to the test. {page} has {len(added)} new field(s)"
                          f"{' and new locators' if changed else ''}: Save it in Pages, then Save the test.",
                          type="positive", multi_line=True)
            else:
                ui.notify(f"Step added on {page} with its existing fields; review and Save the test.",
                          type="positive")

        async def _confirm_discard() -> bool:
            from webapp.ui.generator import confirm
            return await confirm("The open page has unsaved changes. Discard them to create the new page?",
                                 "Discard", "negative")

        async def build() -> None:
            source = html_in.value or ""
            if not source.strip():
                ui.notify("Paste the page's HTML first.", type="warning")
                return
            if len(source) > MAX_HTML:
                ui.notify("That is too much HTML for one page; compact it first (tools/compact_html.py).",
                          type="negative")
                return
            profile, notes = page_conventions.load(svc.settings.workspace, system, source)
            try:
                draft = html_page.build(source, profile)
            except html_page.HtmlError as e:
                ui.notify(str(e), type="negative", multi_line=True)
                return
            build_button.disable()
            result.clear()
            with result:
                with ui.element("div").classes("flex items-center gap-2"):
                    ui.spinner(size="sm")
                    ui.label(f"Comparing with the pages of {system}...").classes("any-muted text-sm")
            try:
                pages, index, own = system_pages(svc, system, editor)
                built = {f.name: f.cfg for f in draft.fields}
                m = await run.io_bound(html_match.match, source, built, pages)
            finally:
                build_button.enable()
            state.update(draft=draft, match=m, pages=pages, index=index, own=own, profile=profile)
            if for_test:
                best = m.best
                state["target"] = best.page if best is not None else NEW_PAGE
            render(notes)

        build_button.on_click(build)
    dialog.open()
    if html:
        with gen.root:
            ui.timer(0.1, build, once=True)


__all__ = ["open_html_page", "renamed", "replaced", "system_pages"]
