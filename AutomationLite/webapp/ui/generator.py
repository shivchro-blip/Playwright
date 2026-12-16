"""Generator tab: edit test cases and page objects (POM JSON) for a system."""
from __future__ import annotations

from webapp.ui import workbench, authoring, draft_review

import copy
import json
import logging
import re
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Callable

from nicegui import app, background_tasks, ui

from utils.steps_v2 import StepError, is_v2, to_v1, to_v2
from webapp.services.json_files import ConflictError, PathError, safe_path
from utils.data_sets import DataSetError
from utils.data_sets import load_file as load_data_file
from webapp.services.checkpoints import CheckpointStore
from webapp.services.locator_check import page_url
from webapp.services.refactor import Plan, Refactor, RefactorError, apply_plan
from webapp.services.tidy import analyze as tidy_analyze, build_plan as tidy_plan
from webapp.services.usage import Usage, UsageIndex
from webapp.services.field_groups import choice_groups, fields_to_add, split_option
from webapp.services.list_views import ALL_FOLDERS, folder_choices, folder_of, in_folder, visible_tags
from webapp.services.pom_service import FIELD_TYPES, PAGE_KEYS
from webapp.services.test_case_service import STEP_KINDS
from webapp.auth import audit, guard
from webapp.edition import LITE
from webapp.state import services
from webapp.ui.identity_dialog import health_label, open_identity, open_learn
from webapp.ui.intent_dialog import open_intent_dialog
from webapp.ui.timeline_dialog import open_timeline
from webapp.ui.live import live
from webapp.ui.components import field as labelled, icon_button, split_test_id, styled_table, text
from webapp.ui.ai_panels import LOCATOR_KEYS, open_draft_dialog
from webapp.ui.common_actions_panel import CommonActionEditor
from webapp.ui.debug_panel import debug_banner, debug_note
from webapp.ui.failure_panel import failure_panel
from webapp.ui.run_actions import cancel_run
from webapp.ui.data_sets_panel import DataSetEditor
from webapp.ui.history_dialog import open_file_history
from webapp.ui.locator_dialog import open_locator_check
from webapp.ui.quarantine_dialog import toggle_quarantine
from webapp.ui.locator_health_dialog import open_locator_health
from webapp.ui.page_components_panel import ComponentsSection, extract_dialog
from webapp.ui.html_page_dialog import open_html_page
from webapp.ui.page_scan_dialog import open_page_scan
from webapp.ui.step_actions import (
    HINTS, KEY_NAMES, action_options, apply_action, default_action, has_value_slot, json_value, loop_of,
    ref_value, row_action, set_json_value, split_key, with_loop,
)
from webapp.ui.theme import icon, svg

if not LITE:  # the Recorder and the Studio are not part of AutoPlay Lite
    from webapp.ui.recorder_dialog import open_recorder
    from webapp.ui.studio import StudioEditor

logger = logging.getLogger(__name__)

RUN_PILLS = {"queued": ("idle", "Queued"), "running": ("running", "Running"), "passed": ("passed", "Passed"),
             "failed": ("failed", "Failed"), "error": ("failed", "Error"), "cancelled": ("idle", "Cancelled")}

KIND_LABELS = {"screen": "Page", "commonAction": "Common action", "testCase": "Reusable test",
               "API_REQUEST": "API request"}
KIND_TONES = {"screen": "kind-page", "commonAction": "kind-common", "testCase": "kind-reuse", "API_REQUEST": "kind-api"}
TC_META = ("testCaseID", "system", "env", "module", "tags", "description", "dataSet")
SAVE_ERRORS = (ValueError, ConflictError, PathError, OSError)


# ───────────── what the person had open (kept in memory per browser, so a reload comes back to it) ─────────────

_REMEMBERED: dict[str, dict] = {}  # browser id -> section, system, test case and page last open in the Generator
_REMEMBERED_MAX = 500


STEP_REF = re.compile(r"^Step (\d+)\b")


# ───────────── value helpers ─────────────

def value_kind(value) -> str:
    if value is None:
        return "auto"
    if isinstance(value, bool):
        return "json"
    if isinstance(value, (int, float)):
        return "number"
    return "text" if isinstance(value, str) else "json"


def value_text(value, kind: str) -> str:
    if kind == "auto":
        return ""
    if kind == "json":
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def parse_value(kind: str, raw: str):
    raw = raw if raw is not None else ""
    if kind == "auto":
        return None
    if kind == "number":
        number = float(raw)
        return int(number) if number.is_integer() and "." not in raw else number
    if kind == "json":
        return json.loads(raw)
    return raw


async def confirm(message: str, ok: str = "OK", color: str = "primary") -> bool:
    with ui.dialog() as dialog, ui.card().classes("any-app any-dialog"):
        ui.label(message).classes("any-dialog-text")
        with ui.element("div").classes("any-dialog-actions"):
            ui.button("Cancel", color=None, on_click=lambda: dialog.submit(False)).classes("any-btn is-38")
            ui.button(ok, color=None, on_click=lambda: dialog.submit(True)) \
                .classes("any-danger" if color == "negative" else "any-primary")
    result = await dialog
    dialog.delete()
    return bool(result)


# ───────────── test case editor ─────────────

@dataclass
class FormRow:
    key: str
    kind: str
    raw: str


@dataclass
class StepModel:
    kind: str
    target: str
    rows: list[FormRow] = field(default_factory=list)
    had_form: bool = False
    extra: dict = field(default_factory=dict)  # other step keys (override, loop, ...) kept as-is
    v2: bool = False  # written as a steps-v2 "do" list (utils/steps_v2.py): edited as rows, saved back as v2

    @classmethod
    def from_step(cls, step: dict) -> "StepModel":
        v2 = is_v2(step)
        if v2:
            try:
                step = to_v1(step)
            except StepError:
                v2 = False  # a broken v2 step: shown as it is (the JSON view and the validator say what is wrong)
        kind = next((k for k in STEP_KINDS if k in step), "screen")
        form = step.get("formData")
        rows = [FormRow(k, value_kind(v), value_text(v, value_kind(v))) for k, v in (form or {}).items()]
        extra = {k: v for k, v in step.items() if k not in (kind, "formData")}
        return cls(kind, str(step.get(kind, "")), rows, isinstance(form, dict), extra, v2)

    def to_step(self, n: int) -> dict:
        step: dict = {self.kind: self.target}
        step.update(self.extra)
        if self.kind == "screen" and (self.rows or self.had_form):
            form = {}
            for row in self.rows:
                key = row.key.strip()
                if not key:
                    raise ValueError(f"Step {n}: a form field has no name.")
                if key in form:
                    raise ValueError(f"Step {n}: field '{key}' is listed twice - add '|' to repeat it (e.g. '{key}|').")
                try:
                    form[key] = parse_value(row.kind, row.raw)
                except ValueError as e:
                    raise ValueError(f"Step {n}, field '{key}': invalid {row.kind} value ({e}).") from e
            step["formData"] = form
        return to_v2(step) if self.v2 else step


class TestEditor:
    def __init__(self, gen: "GeneratorPanel"):
        self.gen = gen
        self.svc = services()
        self.file: str | None = None
        self.index: int | None = None
        self.hash: str | None = None
        self.meta: dict = {}
        self.orig_keys: set[str] = set()
        self.extra: dict = {}
        self.steps: list[StepModel] = []
        self.dirty = False
        self.warnings: list[str] = []
        self.errors: list[str] = []
        self.json_mode = False
        self._screens: list[str] = []
        self._common: list[str] = []
        self._test_ids: list[str] = []
        self.folder = ALL_FOLDERS  # the folder filter of the test list
        self.run_id: str = ""  # the run started from this editor, followed here (not on the Control tab)
        self._run_sig: tuple = ()
        live(self.svc.bus, ["run"], self._follow_run, when=lambda e: e.get("id") == self.run_id, fallback=5.0)

        with ui.element("div").classes("any-split"):
            with ui.element("section").classes("any-card any-split-list").props('aria-label="Test cases"'):
                with ui.element("div").classes("any-list-head"):
                    self.search = ui.input(placeholder="Search tests").props(
                        'clearable aria-label="Search tests"').classes("flex-1")
                    icon_button("plus", "New test case", self.new_test_dialog)
                    self.draft_button = icon_button("sparkles", "Draft a test with AI",
                                                    lambda: guard("ai.write", "draft") and open_draft_dialog(self))
                    self.draft_button.props('data-testid="ai-draft-open"')
                    self.draft_button.set_visibility(self.svc.ai.enabled())
                    icon_button("rotate-cw", "Reload", self.reload_list)
                self.list_view()
            with ui.element("section").classes("any-card any-split-main").props('aria-label="Test case editor"'):
                self.editor()

    def load_refs(self) -> None:
        """Pickers for step targets (pages, common actions, reusable test IDs)."""
        system = self.gen.system
        self._screens = sorted(self.svc.pom.screen_index(system), key=str.casefold) if system else []
        self._common = list(self.svc.tests.common_actions())
        self._test_ids = self.svc.tests.all_test_ids()

    # ───── list ─────

    @ui.refreshable_method
    def list_view(self) -> None:
        system = self.gen.system
        if not system:
            ui.label("Pick a system.").classes("any-empty any-muted")
            return
        refs, errors = self.svc.tests.list_tests(system)
        for err in errors:
            ui.label(f"Could not read {err}").classes("any-err-line px-6")
        choices = folder_choices(folder_of(r.file) for r in refs)
        if self.folder not in choices:
            self.folder = ALL_FOLDERS
        rows = []
        for r in refs:
            if not in_folder(folder_of(r.file), self.folder):
                continue
            name, code = split_test_id(r.test_id)
            shown_tags = visible_tags(r.test_id, r.tags)
            rows.append({"key": f"{r.file}#{r.index}", "file": r.file, "index": r.index, "test_id": r.test_id,
                         "name": name, "code": code, "description": r.description, "tag_list": shown_tags,
                         "tags": ", ".join(shown_tags), "steps": r.steps, "dup": r.duplicate})
        if choices:
            with ui.element("div").classes("any-folder-filter"):
                ui.select(choices, value=self.folder, on_change=lambda e: self._set_folder(e.value)) \
                    .props('outlined dense options-dense aria-label="Folder filter" data-testid="test-folder-filter" '
                           f'dropdown-icon="{icon("chevron-down")}" popup-content-class="any-menu"').classes("w-full")
        with ui.element("div").classes("any-table-wrap").props('tabindex="0"'):
            table = ui.table(rows=rows, row_key="key", pagination=15, columns=[
                {"name": "test_id", "label": "Test case", "field": "test_id", "align": "left", "sortable": True},
                {"name": "file", "label": "File", "field": "file", "align": "left", "sortable": True},
                {"name": "steps", "label": "Steps", "field": "steps", "align": "right"},
            ]).classes("w-full is-clickable is-compact")
            styled_table(table, len(rows))
            table.add_slot("body-cell-test_id", f'''
                <q-td :props="props">
                  <div class="any-tc-name" :title="props.row.test_id">{{{{ props.row.name }}}}
                    <span v-if="props.row.dup" class="any-dup" title="Duplicate test ID"
                          aria-label="Duplicate test ID">{svg("triangle-alert")}</span></div>
                  <div v-if="props.row.code" class="any-tc-code">{{{{ props.row.code }}}}</div>
                  <div v-else-if="props.row.description" class="any-tc-desc" :title="props.row.description">
                    {{{{ props.row.description }}}}</div>
                  <div v-if="props.row.tag_list.length" class="any-tags mt-1">
                    <span v-for="t in props.row.tag_list" :key="t" class="any-tag">{{{{ t }}}}</span>
                  </div>
                </q-td>''')
            table.add_slot("body-cell-file", '<q-td :props="props" class="any-num any-small">{{ props.value }}</q-td>')
            table.add_slot("body-cell-steps", '<q-td :props="props" class="any-num">{{ props.value }}</q-td>')
            table.add_slot("no-data", '<div class="any-muted text-sm">'
                                      'No test cases for this system yet - use + to create one.</div>')
            self.search.bind_value(table, "filter")
            table.on("rowClick", lambda e: self.open(e.args[1]["file"], e.args[1]["index"]))

    def _set_folder(self, folder: str) -> None:
        self.folder = folder or ALL_FOLDERS
        self.list_view.refresh()

    def reload_list(self) -> None:
        self.load_refs()
        self.list_view.refresh()

    # ───── load / build ─────

    async def open(self, file: str, index: int) -> None:
        if self.dirty and not await confirm("Discard unsaved changes to this test case?", "Discard", "negative"):
            return
        try:
            tc, sha = self.svc.tests.get(self.gen.system, file, index)
        except SAVE_ERRORS as e:
            ui.notify(str(e), type="negative")
            return
        self.file, self.index, self.hash = file, index, sha
        self.gen.remember(test=[file, index], system=self.gen.system)
        self._set_model(tc)
        self.validate(notify=False)

    def _set_model(self, tc: dict) -> None:
        self.orig_keys = set(tc)
        self.meta = {k: copy.deepcopy(tc.get(k)) for k in TC_META}
        self.meta["tags"] = list(self.meta.get("tags") or [])
        self.extra = {k: copy.deepcopy(v) for k, v in tc.items() if k not in TC_META and k != "steps"}
        self.steps = [StepModel.from_step(s) for s in tc.get("steps") or [] if isinstance(s, dict)]
        self.dirty = False
        self.editor.refresh()

    def build(self) -> dict:
        tc: dict = {}
        for key in TC_META:
            value = self.meta.get(key)
            if key == "dataSet" and not value:
                continue  # clearing the data set removes the key
            if value is None or (value in ("", []) and key not in self.orig_keys and key != "testCaseID"):
                continue  # don't add empty optional keys the file never had
            tc[key] = value
        tc["steps"] = [s.to_step(n) for n, s in enumerate(self.steps, 1)]
        tc.update(self.extra)
        return tc

    def touch(self) -> None:
        draft_review.dirty(self)
        if not self.dirty:
            self.dirty = True
            self.dirty_badge.set_visibility(True)

    # ───── editor ─────

    @ui.refreshable_method
    def editor(self) -> None:
        if self.file is None:
            ui.label("Select a test case on the left, or create a new one with +.").classes("any-empty any-muted")
            return
        with ui.element("div").classes("any-editor-head"):
            with ui.element("div").classes("any-editor-title"):
                text("h2", self.meta.get("testCaseID") or "(no id)", "any-title")
                text("span", f"{self.file} #{self.index}", "any-tc-code")
                self.dirty_badge = text("span", "unsaved", "any-pill pill-warn")
                self.dirty_badge.set_visibility(self.dirty)
            with ui.element("div").classes("any-toolbar").props('role="toolbar" aria-label="Test case actions"'):
                ui.toggle({False: "Form", True: "JSON"}, value=self.json_mode, on_change=self.toggle_json) \
                    .props("no-caps unelevated").classes("any-segmented")
                ui.button("Check", icon=icon("list-checks"), color=None, on_click=lambda: self.validate(True)) \
                    .props('data-testid="tc-check"').classes("any-btn is-38") \
                    .tooltip("Look for problems in this test case without saving")
                test_id = str(self.meta.get("testCaseID") or "")
                quarantined = self.svc.quarantine.is_quarantined(test_id)
                explicit = any(s.v2 for s in self.steps if s.kind == "screen")
                with ui.button("More", icon=icon("chevron-down"), color=None).classes("any-btn is-38") \
                        .props('data-testid="tc-more" aria-haspopup="menu"'):
                    with ui.menu():
                        ui.menu_item("Recover session draft", on_click=lambda: authoring.recover(self))
                        ui.menu_item("Edit file tags", on_click=lambda: authoring.tags(self))
                        ui.menu_item("Preview data", on_click=lambda: authoring.data_preview(self))
                        ui.menu_item("Go back to the saved version", on_click=self.revert) \
                            .props('data-testid="tc-revert"')
                        ui.menu_item("History: earlier versions of this file", on_click=self.open_history) \
                            .props('data-testid="tc-history"')
                        ui.menu_item("Timeline: every result of this test case",
                                     on_click=lambda: open_timeline(test_id, self.gen.system,
                                                                    on_change=self.editor.refresh)) \
                            .props('data-testid="tc-timeline"')
                        ui.menu_item("Step through: pause before every step", on_click=lambda: self.debug_this(True)) \
                            .props('data-testid="tc-step-through"')
                        ui.menu_item("Copy as a new test case...", on_click=self.copy_dialog) \
                            .props('data-testid="tc-copy"')
                        ui.menu_item("Release from quarantine" if quarantined else
                                     "Quarantine: keep running it, but ignore its failures",
                                     on_click=lambda: toggle_quarantine(test_id, self.editor.refresh)) \
                            .props('data-testid="tc-quarantine"')
                        ui.menu_item("Step format: explicit (switch to classic)" if explicit else
                                     "Step format: classic (switch to explicit)",
                                     on_click=lambda: self.set_format(not explicit)) \
                            .props('data-testid="tc-format"')
                        ui.separator()
                        ui.menu_item("Delete test case...", on_click=self.delete) \
                            .props('data-testid="tc-delete"').classes("text-negative")
                ui.button("Run", icon=icon("play-solid"), color=None, on_click=self.run_this) \
                    .classes("any-btn is-38").tooltip("Run only this test case")
                ui.button("Debug", icon=icon("eye"), color=None, on_click=self.debug_this) \
                    .props('data-testid="debug-run"').classes("any-btn is-38") \
                    .tooltip("Run this test case and, if a step fails, keep the browser open: fix the test case or "
                             "the page, save, and resume in the same browser")
                ui.button("From step...", icon=icon("list-checks"), color=None, on_click=self.run_from_step) \
                    .props('data-testid="run-from-step"').classes("any-btn is-38") \
                    .tooltip("Run some of the steps, starting from a saved state")
                ui.button("Save", icon=icon("save"), color=None, on_click=self.save).classes("any-primary")
        draft_review.diagnostics(self)
        self.settings_line()
        self.run_panel()
        self.validation_view()
        if self.json_mode:
            self.json_editor()
        else:
            with ui.element("div").classes("ap-meta w-full"):
                self.meta_form()
            self.steps_view()

    @ui.refreshable_method
    def validation_view(self) -> None:
        """Errors (they block saving) first and open; warnings (saving is allowed) folded. A message that names a
        step has a button that takes you to it."""
        if not (self.errors or self.warnings):
            return

        def problems(messages: list[str]) -> None:
            with ui.element("ul").classes("any-warn-list"):
                for message in messages:
                    with ui.element("li").classes("any-problem"):
                        text("span", message)
                        found = STEP_REF.match(message)
                        if found and not self.json_mode:
                            n = int(found.group(1))
                            ui.button(f"Go to step {n}", color=None, on_click=lambda n=n: self.go_to_step(n)) \
                                .props('flat dense no-caps').classes("any-btn")

        with ui.element("section").classes("any-problems").props('aria-label="Problems" data-testid="tc-problems"'):
            if self.errors:
                n = len(self.errors)
                with ui.element("div").classes("any-callout is-inline is-error").props('role="alert"'):
                    ui.icon(icon("circle-x")).props('aria-hidden="true"')
                    with ui.element("div").classes("any-callout-body"):
                        ui.label(f"{n} {'error blocks' if n == 1 else 'errors block'} saving") \
                            .classes("any-callout-title").props('data-testid="tc-errors"')
                        problems(self.errors)
            if self.warnings:
                n = len(self.warnings)
                with ui.expansion(f"{n} {'warning' if n == 1 else 'warnings'}: the test can still be saved",
                                  icon=icon("triangle-alert"), value=not self.errors) \
                        .classes("any-disclosure is-warn").props('data-testid="tc-warnings"'):
                    problems(self.warnings)

    def go_to_step(self, n: int) -> None:
        ui.run_javascript(
            f"const e = document.getElementById('tc-step-{n}'); if (e) {{ e.scrollIntoView({{block: 'center'}}); "
            "e.classList.add('is-flash'); e.focus(); setTimeout(() => e.classList.remove('is-flash'), 1800); }")

    @ui.refreshable_method
    def settings_line(self) -> None:
        """How a run from here will go, before it starts: where, in which browser, visible or not."""
        if self.file is None:
            return
        system = self.gen.system or ""
        defaults = self.svc.env.load()
        env = self.meta.get("env") or next(iter(self.svc.systems.environments(system)), "") if system else ""
        current = self.gen.run_settings() if self.gen.run_settings else None
        browsers = (current or {}).get("browsers") or \
            [b.strip() for b in str(defaults.get("browsers") or "").split(",") if b.strip()] or ["chromium"]
        headless = (current["options"].get("headlessMode") if current else
                    str(defaults.get("headlessMode") or "").strip().lower() in ("true", "1", "yes"))
        with ui.element("div").classes("any-settings-line").props('data-testid="tc-run-settings"'):
            text("span", f"Runs on {env or 'the default environment'} in {', '.join(browsers)}, "
                         f"{'headless (no window)' if headless else 'with a visible window'}, using the settings "
                         "on the Control tab.", "any-muted text-xs")
            from webapp.ui.scope import preview
            workbench.action("Review draft", lambda: draft_review.inspect_draft(self))
            workbench.action("Preview run", lambda: preview(self))
            if self.gen.go_control:
                ui.button("Change in Control", color=None, on_click=self.gen.go_control) \
                    .props('flat dense no-caps data-testid="tc-change-settings"').classes("any-btn")

    def meta_form(self) -> None:
        def bind(key):
            def handler(e):
                self.meta[key] = e.value
                self.touch()
            return handler

        with ui.element("div").classes("any-form"):
            with ui.element("div").classes("any-form-row"):
                with labelled("Test case ID", "tc-id").classes("is-grow"):
                    ui.input(value=self.meta.get("testCaseID") or "", on_change=bind("testCaseID")) \
                        .props('for="tc-id"').classes("w-full mono-input")
                with labelled("System", "tc-system"):
                    ui.select(self.gen.all_systems(), value=self.meta.get("system"), with_input=True,
                              new_value_mode="add-unique", on_change=bind("system")) \
                        .props('for="tc-system"').classes("w-40")
                with labelled("Env", "tc-env"):
                    self.env_input = ui.input(value=self.meta.get("env") or "", on_change=bind("env")) \
                        .props('for="tc-env"').classes("w-28")
                with labelled("Module", "tc-module"):
                    ui.input(value=self.meta.get("module") or "", on_change=bind("module")) \
                        .props('for="tc-module"').classes("w-40")
            with ui.element("div").classes("any-form-row"):
                with labelled("Data set (runs once per set)", "tc-dataset"):
                    names = self.svc.datasets.names()
                    current = self.meta.get("dataSet") or None
                    ui.select(names + ([current] if current and current not in names else []), value=current,
                              clearable=True, on_change=self._set_data_set) \
                        .props('for="tc-dataset" data-testid="tc-dataset"').classes("w-64")
                ui.label("Values in the steps become DATA.<key>; see the Data sets tab.") \
                    .classes("any-muted text-xs self-end pb-2")
            with labelled("Tags", "tc-tags"):
                chips = ui.input_chips(value=list(self.meta.get("tags") or []), new_value_mode="add-unique",
                               on_change=bind("tags")).props('for="tc-tags"').classes("w-full any-multi")
                workbench.action("Suggest tags and environments", lambda: workbench.suggest(self, chips))
            with labelled("Description", "tc-desc"):
                ui.textarea(value=self.meta.get("description") or "", on_change=bind("description")) \
                    .props('autogrow for="tc-desc"').classes("w-full")

    def _set_data_set(self, e) -> None:
        self.meta["dataSet"] = e.value or ""
        self.touch()
        self.steps_view.refresh()  # the value menu offers DATA.<key> only when a data set is chosen

    @ui.refreshable_method
    def steps_view(self) -> None:
        with ui.element("div").classes("any-steps"):
            with ui.element("div").classes("any-section-head"):
                with ui.element("div").classes("any-head-left"):
                    text("h3", "Steps", "any-title")
                    text("span", str(len(self.steps)), "any-count-pill mono")
                with ui.element("div").classes("any-head-right"):
                    for kind, label in (("screen", "Page"), ("commonAction", "Common action"),
                                        ("testCase", "Reusable test")):
                        ui.button(label, icon=icon("plus"), color=None, on_click=lambda k=kind: self.add_step(k)) \
                            .classes("any-btn is-32")
                    ui.button("Plain words", icon=icon("pencil"), color=None,
                              on_click=lambda: open_intent_dialog(self)) \
                        .props('data-testid="intent-open"').classes("any-btn is-32") \
                        .tooltip("Write steps in your own words; they become steps on the pages' real fields")
            if not self.steps:
                ui.label("No steps yet.").classes("any-muted text-sm")
            for i, step in enumerate(self.steps):
                self.step_card(i, step)

    def step_card(self, i: int, step: StepModel) -> None:
        options = {"screen": self._screens, "commonAction": self._common, "testCase": self._test_ids}.get(step.kind, [])
        options = options + ([step.target] if step.target and step.target not in options else [])

        def set_target(e):
            step.target = e.value or ""
            self.touch()
            if step.kind == "screen":
                self.steps_view.refresh()  # field picker depends on the page

        with ui.element("div").classes("any-step").props(f'id="tc-step-{i + 1}" tabindex="-1"'):
            with ui.element("div").classes("any-step-head"):
                text("span", str(i + 1), "any-step-no")
                text("span", KIND_LABELS.get(step.kind, step.kind), f"any-kind {KIND_TONES.get(step.kind, '')}")
                ui.select(options, value=step.target or None, with_input=True, new_value_mode="add-unique",
                          on_change=set_target).props(f'aria-label="Step {i + 1} target"').classes("flex-1 min-w-0")
                with ui.element("div").classes("any-step-tools"):
                    if step.kind == "screen" and step.target in self._screens:
                        icon_button("external-link", "Open this page in the Pages tab",
                                    lambda t=step.target: self.gen.open_page(t), "is-32")
                    icon_button("arrow-up", "Move step up", lambda: self.move(i, -1), "is-32").set_enabled(i > 0)
                    icon_button("arrow-down", "Move step down", lambda: self.move(i, 1), "is-32") \
                        .set_enabled(i < len(self.steps) - 1)
                    icon_button("copy", "Duplicate step", lambda: self.duplicate(i), "is-32")
                    icon_button("x", "Remove step", lambda: self.remove(i), "is-32").classes("is-danger")
            if step.kind == "commonAction":
                def set_override(e):
                    if e.value:
                        step.extra["override"] = e.value
                    else:
                        step.extra.pop("override", None)
                    self.touch()
                with labelled("Override (screen|field|value)", f"step-{i}-override"):
                    ui.input(value=step.extra.get("override", ""), on_change=set_override) \
                        .props(f'for="step-{i}-override"').classes("w-full")
            others = {k: v for k, v in step.extra.items() if k not in ("override", "index")}
            if others:
                ui.label("Other step keys (edit in JSON view): " + ", ".join(others)).classes("any-muted text-xs")
            if step.kind == "screen":
                self.index_input(i, step)
                self.form_rows(step)

    def index_input(self, i: int, step: StepModel) -> None:
        """For pages with repeated sections: the occurrence the fields marked "indexed" act on."""
        system = self.meta.get("system") or self.gen.system
        configs = self.svc.pom.field_configs(system, step.target) if step.target and system else {}
        if not (any(c.get("indexed") for c in configs.values()) or "index" in step.extra):
            return

        def set_index(e):
            if e.value in (None, ""):
                step.extra.pop("index", None)
            else:
                step.extra["index"] = int(e.value)
            self.touch()

        with ui.element("div").classes("any-form-row"):
            with labelled("Occurrence (index, from 0)", f"step-{i}-index"):
                ui.number(value=step.extra.get("index"), min=0, precision=0, on_change=set_index) \
                    .props(f'for="step-{i}-index" placeholder="0"').classes("w-40")
            ui.label("Fields marked indexed on the page use this occurrence: 1 acts on the second row, "
                     "second section, ...").classes("any-muted text-xs self-end pb-2")

    def form_rows(self, step: StepModel) -> None:
        system = self.meta.get("system") or self.gen.system
        configs = self.svc.pom.field_configs(system, step.target) if step.target and system else {}
        fields = list(configs)
        groups = choice_groups(fields)  # Yes/No pairs: one row with a choice instead of two fields
        custom = self.svc.pom.custom_fields()
        for row in step.rows:
            name, _ = split_key(row.key)
            cfg = configs.get(name)
            base, option = split_option(name)
            if option and base in groups and row_action(row, cfg) == "click":
                self.choice_row(step, row, base, option, groups[base])
                continue
            key_options = sorted(set(fields) | ({name} if name else set()), key=str.casefold) + \
                [c for c in custom if c != name]

            def set_name(e, r=row):
                old = split_key(r.key)[1]
                r.key = (e.value or "") + old
                new_cfg = configs.get(e.value or "")
                if new_cfg and r.kind == "text" and not r.raw.strip():
                    apply_action(r, default_action(new_cfg), new_cfg)  # a button starts as Click, a text box as Fill
                self.touch()
                self.steps_view.refresh()

            def set_action(e, r=row, c=cfg):
                apply_action(r, e.value, c)
                self.touch()
                self.steps_view.refresh()

            def set_raw(e, r=row):
                r.raw = e.value or ""
                self.touch()

            action = row_action(row, cfg)
            with ui.element("div").classes("any-form-line"):
                ui.select(key_options, value=name or None, with_input=True, new_value_mode="add-unique",
                          on_change=set_name).props('aria-label="Field"').classes("w-64 max-w-full")
                ui.select(action_options(cfg), value=action, on_change=set_action) \
                    .props('aria-label="Action"').classes("w-48")
                self.value_control(row, action, cfg, set_raw)
                self.repeat_control(row)
                icon_button("x", "Remove field", lambda r=row: self.remove_row(step, r), "is-32")
        with ui.element("div").classes("any-form-line is-actions"):
            ui.button("Field", icon=icon("plus"), color=None, on_click=lambda: self.add_row(step)) \
                .props("flat").classes("any-ghost")
            addable = fields_to_add(fields, {split_key(r.key)[0] for r in step.rows})
            if addable:
                ui.button(f"All {len(addable)} page fields", icon=icon("plus"), color=None,
                          on_click=lambda: self.add_all_rows(step, fields, configs)) \
                    .props("flat").classes("any-ghost") \
                    .tooltip("One answer for each Yes/No question (No); change it with the toggle")

    def choice_row(self, step: StepModel, row: FormRow, base: str, option: str, pair: dict[str, str]) -> None:
        """A Yes/No question: one row, the answer picked with a toggle. The step keeps the same entry as before
        ("Question_No": "click"); the toggle only changes which of the two fields it names."""
        def pick(e, r=row):
            if not e.value or e.value == option:
                return
            r.key = pair[e.value] + split_key(r.key)[1]
            self.touch()
            self.steps_view.refresh()

        with ui.element("div").classes("any-form-line").props(f'data-testid="choice-row-{base}"'):
            text("span", base, "mono any-choice-name").classes("w-64 max-w-full truncate").props(f'title="{base}"')
            ui.toggle({o: o for o in pair}, value=option, on_change=pick) \
                .props('no-caps unelevated dense toggle-color="primary" aria-label="Answer"').classes("w-48")
            ui.label("Clicks the answer.").classes("flex-1 any-muted text-sm italic")
            icon_button("x", "Remove field", lambda r=row: self.remove_row(step, r), "is-32")

    def value_control(self, row: FormRow, action: str, cfg: dict | None, set_raw) -> None:
        """The part of a row that depends on the action: a value, a key, seconds, JSON, or just a hint."""
        if action in ("fill", "select", "choose"):
            hint = {"choose": "option to choose, e.g. No", "select": "option to select"}.get(action, "value")
            ui.input(value=row.raw, on_change=set_raw, placeholder=hint) \
                .props('aria-label="Value"').classes("flex-1 min-w-40")
            self.insert_menu(row)
        elif action == "key":
            ui.select(list(KEY_NAMES), value=json_value(row) or None, with_input=True, new_value_mode="add-unique",
                      on_change=lambda e, r=row: (set_json_value(r, e.value or ""), self.touch())) \
                .props('aria-label="Key"').classes("flex-1 min-w-40")
        elif action == "wait":
            ui.number(value=float(json_value(row) or 0), min=0, step=1,
                      on_change=lambda e, r=row: (set_json_value(r, str(int(e.value or 0))), self.touch())) \
                .props('aria-label="Seconds"').classes("flex-1 min-w-40")
        elif action == "custom":
            ui.input(value=row.raw, on_change=set_raw, placeholder='{"type": "..."}') \
                .props('aria-label="Custom action JSON"').classes("flex-1 min-w-40 mono-input")
        else:
            ui.label(HINTS.get(action, "")).classes("flex-1 any-muted text-sm italic")

    def insert_menu(self, row: FormRow) -> None:
        def pick(kind: str) -> None:
            self.ref_dialog(kind, lambda value: (setattr(row, "raw", value), self.touch(), self.steps_view.refresh()))

        button = icon_button("braces", "Insert a value from .env or from an earlier step", None, "is-32")
        with button:
            with ui.menu():
                ui.menu_item("From a .env variable...", on_click=lambda: pick("ENV"))
                ui.menu_item("From a value saved earlier in the test...", on_click=lambda: pick("DICT"))
                if self.meta.get("dataSet"):
                    ui.menu_item(f"From the data set ({self.meta['dataSet']})...", on_click=lambda: pick("DATA"))

    def ref_dialog(self, kind: str, on_pick: Callable[[str], None]) -> None:
        system = self.meta.get("system") or self.gen.system
        names: list[str] = []
        if kind == "DATA":
            names = self.svc.datasets.keys(str(self.meta.get("dataSet") or ""))
        if kind == "ENV":  # names only: values stay in .env
            names = sorted(set(self.svc.env.load_other()) | {
                c["key"] for c in (self.svc.credential_status(system, self.meta.get("env") or "dev") or [])},
                key=str.casefold)
        what = {"ENV": "the .env variable", "DATA": "the data set key"}.get(
            kind, "the saved value (set earlier in the test)")
        with ui.dialog() as dialog, ui.card().classes("any-app any-dialog"):
            text("h2", "Insert a value", "any-title")
            when = "each set supplies it" if kind == "DATA" else "the engine reads it"
            ui.label(f"Name {what}; {when} at run time ({kind}.NAME).").classes("any-muted text-xs")
            pick = ui.select(names, with_input=True, new_value_mode="add-unique") \
                .props('aria-label="Name"').classes("w-full") if names else \
                ui.input(placeholder="name").props('aria-label="Name"').classes("w-full")

            def ok() -> None:
                value = ref_value(kind, str(pick.value or ""))
                if value:
                    on_pick(value)
                dialog.close()

            with ui.element("div").classes("any-dialog-actions"):
                ui.button("Cancel", color=None, on_click=dialog.close).classes("any-btn is-38")
                ui.button("Insert", color=None, on_click=ok).classes("any-primary")
        dialog.open()

    def repeat_control(self, row: FormRow) -> None:
        kind, count = loop_of(row.key)
        if kind == "LLoop":  # one pass per match of the locator: shown, edited in JSON view
            ui.label(f"each match x{count}").classes("any-muted text-xs")
            return

        def set_count(e, r=row):
            value = str(e.value or "").strip()
            if value or loop_of(r.key)[0]:
                r.key = with_loop(r.key, "ELoop" if value else "", value)
            self.touch()

        ui.input(value=count, on_change=set_count, placeholder="x1") \
            .props('aria-label="Repeat" dense').classes("w-16").tooltip("Repeat the action N times (ELoop)")

    def json_editor(self) -> None:
        try:
            source = json.dumps(self.build(), indent=2, ensure_ascii=False)
        except ValueError as e:
            source = f"// Fix form errors first: {e}"
        self.code = ui.codemirror(source, language="JSON", line_wrapping=True).classes("any-code h-[60vh]")
        self.code.on_value_change(lambda: self.touch())

    # ───── step / row actions ─────

    def set_format(self, explicit: bool) -> None:
        """Write the screen steps as explicit "do" lists or as classic formData (on the next Save)."""
        for step in self.steps:
            if step.kind == "screen":
                step.v2 = explicit
        self.touch()
        self.editor.refresh()
        ui.notify("Explicit steps: each action listed in order" if explicit else "Classic steps (formData)",
                  type="info")

    def add_step(self, kind: str) -> None:
        self.steps.append(StepModel(kind, ""))
        self.touch()
        self.steps_view.refresh()

    def move(self, i: int, delta: int) -> None:
        j = i + delta
        self.steps[i], self.steps[j] = self.steps[j], self.steps[i]
        self.touch()
        self.steps_view.refresh()

    def duplicate(self, i: int) -> None:
        self.steps.insert(i + 1, copy.deepcopy(self.steps[i]))
        self.touch()
        self.steps_view.refresh()

    def remove(self, i: int) -> None:
        del self.steps[i]
        self.touch()
        self.steps_view.refresh()

    def add_row(self, step: StepModel) -> None:
        step.rows.append(FormRow("", "text", ""))
        self.touch()
        self.steps_view.refresh()

    def add_all_rows(self, step: StepModel, fields: list[str], configs: dict[str, dict]) -> None:
        present = {split_key(r.key)[0] for r in step.rows}
        for name in fields_to_add(fields, present):
            row = FormRow(name, "auto", "")
            if default_action(configs.get(name)) == "click":
                apply_action(row, "click")  # clicks say what they do; text fields stay generated
            elif has_value_slot(configs.get(name)):
                row.kind = "text"  # needs an answer from the author
            step.rows.append(row)
        self.touch()
        self.steps_view.refresh()

    def remove_row(self, step: StepModel, row: FormRow) -> None:
        step.rows.remove(row)
        self.touch()
        self.steps_view.refresh()

    # ───── commands ─────

    def _current(self) -> dict | None:
        """Test case from whichever view is active; notifies and returns None on errors."""
        try:
            if self.json_mode:
                tc = json.loads(self.code.value)
                if not isinstance(tc, dict):
                    raise ValueError("JSON must be an object.")
                return tc
            return self.build()
        except ValueError as e:
            ui.notify(str(e), type="negative", multi_line=True)
            return None

    def toggle_json(self, e) -> None:
        if e.value == self.json_mode:
            return
        tc = self._current()
        if tc is None:
            e.sender.value = self.json_mode
            return
        dirty = self.dirty
        self.json_mode = e.value
        self._set_model(tc)
        if dirty:
            self.touch()

    def validate(self, notify: bool = True) -> bool:
        tc = self._current()
        if tc is None:
            return False
        result = self.svc.tests.validate(self.gen.system, tc)
        self.errors, self.warnings = list(result.errors), list(result.warnings)
        self.validation_view.refresh()
        if notify:
            if result.errors:
                ui.notify(f"{len(result.errors)} error(s)", type="negative")
            else:
                ui.notify("No problems found" if not result.warnings else f"{len(result.warnings)} warning(s)",
                          type="positive" if not result.warnings else "warning")
        return not result.errors

    def save(self) -> None:
        tc = self._current()
        if tc is None or not guard("edit", "save test case", self.file or "", system=self.gen.system or None):
            return
        try:
            self.index, self.hash = self.svc.tests.save(self.gen.system, self.file, self.index, tc, self.hash)
        except SAVE_ERRORS as e:
            ui.notify(f"Not saved: {e}", type="negative", multi_line=True, timeout=8000)
            self.validate(notify=False)  # and the reasons stay on the page, not only in a message that goes away
            return
        audit("testcase.save", f"{self.gen.system}/{self.file}", test_id=tc.get("testCaseID"))
        self._set_model(tc)
        self.validate(notify=False)
        self.list_view.refresh()
        ui.notify(f"Saved {tc.get('testCaseID')} to {self.file}", type="positive")

    async def _ready_to_run(self) -> tuple[str, list[str]] | None:
        """(test ID, tags) once the guard, unsaved changes and tags are settled; None to stop."""
        system = self.gen.system or ""
        env = self.meta.get("env") or next(iter(self.svc.systems.environments(system)), "") if system else None
        if not guard("run", "run test case", system=system or None, env=env or None):
            return None
        if self.dirty:
            if not await confirm("Save changes before running?", "Save and run"):
                return None
            self.save()
            if self.dirty:  # save failed
                return None
        test_id = str(self.meta.get("testCaseID") or "")
        tags = list(self.meta.get("tags") or [])
        if not tags:
            ui.notify("Add at least one tag - the framework only selects tagged tests.", type="warning")
            return None
        return test_id, tags

    def _start_run(self, test_id: str, tags: list[str], extra: dict | None = None) -> None:
        system = self.gen.system or ""
        env = self.meta.get("env") or next(iter(self.svc.systems.environments(system)), "")
        # The same browsers and options the Control tab shows now, so a run from here matches a run from there; the
        # saved defaults (.env) fill in what the Control tab does not set. `extra` (Debug, From step) comes last.
        current = self.gen.run_settings() if self.gen.run_settings else None
        try:
            run, vault_errors = self.svc.launch(system, env, tags, [test_id],
                                                browsers=(current or {}).get("browsers") or None,
                                                extra_options={**(current or {}).get("options", {}), **(extra or {})}
                                                or None,
                                                typed_credentials=(current or {}).get("credentials") or None)
        except (ValueError, RuntimeError) as e:
            ui.notify(str(e), type="negative")
            return
        for key, why in vault_errors.items():
            ui.notify(f"{key} could not be fetched from the secret store: {why}", type="warning", timeout=8000)
        audit("run.start", run.id, test_id=test_id, **({"steps": f"{extra.get('runFromStep', 1)}-"
                                                        f"{extra.get('runToStep') or 'end'}"} if extra else {}))
        ui.notify(f"Running {test_id} ({run.id})", type="positive")
        self.run_id, self._run_sig = run.id, ()
        self.run_panel.refresh()

    # ───── the run started here: followed on this page ─────

    def _follow_run(self) -> None:
        run = self.svc.runs.get(self.run_id) if self.run_id else None
        if run is None:
            return
        sig = (run.status, run.report_status, tuple(r.outcome for r in run.results.values()), len(run.log) // 5,
               tuple((r.step, len(r.steps)) for r in run.results.values()),
               (run.paused or {}).get("seq"), (run.paused or {}).get("notice"), (run.paused or {}).get("info"))
        if sig != self._run_sig:
            self._run_sig = sig
            self.run_panel.refresh()

    def _hide_run(self) -> None:
        self.run_id = ""
        self.run_panel.refresh()

    def runs_cleared(self) -> None:
        """After Clear all: the run shown under the toolbar (and its console) is gone with its folder."""
        if self.run_id and self.svc.runs.get(self.run_id) is None:
            self._hide_run()

    @ui.refreshable_method
    def run_panel(self) -> None:
        run = self.svc.runs.get(self.run_id) if self.run_id else None
        if run is None:
            return
        from webapp.ui.test_details import open_test_details, result_rows, step_list
        tone, label = RUN_PILLS.get(run.status, ("idle", run.status))
        test_ids = ", ".join(run.config.test_ids) or "this test case"
        with ui.element("section").classes("any-tc-run").props('aria-label="Run of this test case" '
                                                                 'data-testid="tc-run"'):
            with ui.element("div").classes("any-tc-run-head"):
                with ui.element("span").classes(f"any-pill pill-{tone}").props('data-testid="tc-run-status"'):
                    ui.element("span").classes("dot").props('aria-hidden="true"')
                    text("span", label)
                text("span", f"{test_ids} on {run.config.env} · {', '.join(run.config.browsers)}", "any-small")
                text("span", run.id, "any-tc-code")
                with ui.element("div").classes("any-head-right"):
                    if run.active:
                        ui.button("Cancel", icon=icon("square-solid"), color=None,
                                  on_click=lambda: (cancel_run(run.id), self.run_panel.refresh())) \
                            .props('flat dense no-caps data-testid="tc-run-cancel"').classes("any-btn")
                    if run.report_status == "ready":
                        with ui.element("a").classes("any-btn any-tc-run-link").props(
                                f'href="/runs/{run.id}/report.html" target="_blank" rel="noopener"'):
                            ui.label("Report")
                    if self.gen.on_run:
                        ui.button("Open in Control", color=None, on_click=lambda: self.gen.on_run(run.id)) \
                            .props('flat dense no-caps data-testid="tc-run-control"').classes("any-btn")
                    icon_button("x", "Hide this run", self._hide_run)
            debug_banner(run, self.gen.jump, self.gen.has_unsaved, self.gen.refresh_after_fix)
            debug_note(run)
            rows = result_rows(run)
            failure_panel(run, rows, only_shared=True)  # the browser did not start, the site is down: said once
            for row in rows:
                outcome = row["outcome"]
                tone = "passed" if outcome in ("passed", "xfailed") else \
                    "failed" if outcome in ("failed", "error") else "running" if outcome == "running" else "idle"
                with ui.element("div").classes("any-tc-run-row").props('data-testid="tc-run-result"'):
                    text("span", outcome, f"any-pill pill-{tone}")
                    text("span", f"{row['test_id']} · {row['browser']}", "mono any-small")
                    if row["duration"]:
                        text("span", f"{row['duration']:.1f} s", "any-muted text-xs")
                    if row["where"] or row["message"]:
                        text("span", row["where"] or str(row["message"])[:200], "any-small any-tc-run-where")
                    if row["has_details"] and outcome not in ("running", "queued"):
                        ui.button("Details", color=None, on_click=lambda r=row: open_test_details(run, r)) \
                            .props('flat dense no-caps data-testid="tc-run-details"').classes("any-btn")
                if row["steps"]:
                    step_list(row["steps"])
            lines = run.log[-14:]
            if lines:
                with ui.expansion("Console", value=run.active).classes("any-disclosure") \
                        .props('data-testid="tc-run-console"'):
                    text("pre", "\n".join(lines), "any-pre")

    async def run_this(self) -> None:
        """Run just this test case with the browsers and options now on the Control tab (the saved defaults fill in
        the rest)."""
        ready = await self._ready_to_run()
        if ready:
            self._start_run(*ready)

    async def debug_this(self, step_through: bool = False) -> None:
        """Run just this test case, and keep the browser open if a step fails (utils/debug_pause.py). With
        step_through, wait before every step as well, to walk the test one step at a time."""
        ready = await self._ready_to_run()
        if ready:
            self._start_run(*ready, extra={"debugOnFailure": True, **({"debugPauseBefore": "all"}
                                                                        if step_through else {})})

    async def run_from_step(self) -> None:
        """Run some of the steps, from the browser state saved after the step before (or from a URL)."""
        ready = await self._ready_to_run()
        if not ready:
            return
        test_id, tags = ready
        total = len(self.steps)
        if not total:
            ui.notify("This test case has no steps.", type="warning")
            return
        system = self.gen.system or ""
        env = self.meta.get("env") or next(iter(self.svc.systems.environments(system)), "")
        store = CheckpointStore(self.svc.settings.resolved_runs_dir)
        data_name = str(self.meta.get("dataSet") or "")
        set_names: list[str] = []
        if data_name:  # a test case with a data set runs once per set: from a step, pick one
            try:
                set_names = list(load_data_file(self.svc.settings.workspace, data_name)[1])
            except DataSetError as e:
                ui.notify(str(e), type="negative", multi_line=True)
                return
        held: dict = {"saved": {}}

        def load_saved() -> None:
            held["saved"] = store.for_test(f"{test_id}[{state['set']}]" if state["set"] else test_id)

        labels = {n: f"{n}. {KIND_LABELS.get(s.kind, s.kind)} {s.target}".strip() for n, s in enumerate(self.steps, 1)}
        state: dict = {"first": 1, "last": total, "mode": "fresh", "url": "", "save": False,
                       "set": set_names[0] if set_names else ""}
        load_saved()

        def step_url(n: int) -> str:
            step = self.steps[n - 1]
            if step.kind != "screen":
                return ""
            rel = self.svc.pom.screen_index(system).get(step.target)
            if not rel:
                return ""
            login = self.svc.systems.login(system, env)
            try:
                page, _ = self.svc.pom.load(system, rel)
            except (ValueError, OSError):
                return ""
            return page_url(login.base_url if login else "", page)

        def modes() -> dict[str, str]:
            n = state["first"]
            if n == 1:
                return {"fresh": "From the start: sign in and run the steps in order"}
            out = {}
            if n - 1 in held["saved"]:
                cp = held["saved"][n - 1]
                out["saved"] = f"Saved state after step {n - 1} (run {cp.run_id}, {cp.saved.replace('T', ' ')})"
            out["url"] = "Sign in, then open this URL"
            out["login"] = "Sign in only: the step opens its own page"
            return out

        def pick_first(e) -> None:
            state["first"] = int(e.value)
            state["last"] = max(state["last"], state["first"])
            state["url"] = step_url(state["first"])
            state["mode"] = next(iter(modes()))
            options.refresh()

        def pick_set(e) -> None:
            state["set"] = e.value
            load_saved()
            state["mode"] = next(iter(modes()))
            options.refresh()

        with ui.dialog() as dialog, ui.card().classes("any-app any-dialog w-[40rem]"):
            text("h2", f"Run {test_id} from a step", "any-title")
            ui.label("Starts the browser in a saved state so you can debug a late step without repeating the earlier "
                     "ones. A state is saved when a run has 'Save the state after each step' ticked.") \
                .classes("any-muted text-sm")
            if set_names:
                with labelled(f"Data set '{data_name}': run this set", "rs-set"):
                    ui.select(set_names, value=state["set"], on_change=pick_set) \
                        .props('for="rs-set" data-testid="rs-set"').classes("w-64")
            with ui.element("div").classes("any-form-row"):
                with labelled("From step", "rs-first").classes("is-grow"):
                    ui.select(labels, value=1, on_change=pick_first).props('for="rs-first" data-testid="rs-first"') \
                        .classes("w-full")
                with labelled("To step", "rs-last").classes("is-grow"):
                    ui.select(labels, value=total, on_change=lambda e: state.update(last=int(e.value))) \
                        .props('for="rs-last" data-testid="rs-last"').classes("w-full")

            @ui.refreshable
            def options() -> None:
                choices = modes()
                ui.radio(choices, value=state["mode"], on_change=lambda e: (state.update(mode=e.value),
                                                                           options.refresh())) \
                    .props('data-testid="rs-mode"')
                if state["mode"] == "url":
                    ui.input(value=state["url"], on_change=lambda e: state.update(url=e.value or ""),
                             placeholder="https://...").props('aria-label="URL" data-testid="rs-url"') \
                        .classes("w-full mono-input")
                if state["first"] > 1 and "saved" not in choices:
                    ui.label(f"No saved state after step {state['first'] - 1} yet: run the test once with "
                             "'Save the state' ticked (From the start), or open a URL.").classes("any-muted text-xs")
                elif state["mode"] == "saved":
                    ui.label("Restores cookies, local and session storage and the page address. Text typed into a "
                             "form and not yet saved by the portal is not restored.").classes("any-muted text-xs")

            options()
            ui.checkbox("Save the state after each step I run (to resume from later)",
                        on_change=lambda e: state.update(save=bool(e.value))).props('data-testid="rs-save"')
            ui.checkbox("Pause if a step fails: keep the browser open so I can fix the test and resume",
                        on_change=lambda e: state.update(debug=bool(e.value))).props('data-testid="rs-debug"')
            ui.checkbox("Pause before every step: walk the test one step at a time",
                        on_change=lambda e: state.update(step=bool(e.value))).props('data-testid="rs-step"')

            def run() -> None:
                extra: dict = {}
                first, last = state["first"], state["last"]
                if first > 1:
                    extra["runFromStep"] = first
                if last < total:
                    extra["runToStep"] = last
                if state["mode"] == "saved" and first - 1 in held["saved"]:
                    extra["resumeCheckpoint"] = str(held["saved"][first - 1].path)
                elif state["mode"] == "url" and state["url"].strip():
                    extra["startUrl"] = state["url"].strip()
                if state["save"]:
                    extra["saveCheckpoints"] = True
                if state.get("debug") or state.get("step"):
                    extra["debugOnFailure"] = True
                if state.get("step"):
                    extra["debugPauseBefore"] = "all"
                if state["set"]:
                    extra["runDataSet"] = state["set"]
                dialog.close()
                self._start_run(test_id, tags, extra)

            with ui.element("div").classes("any-dialog-actions"):
                ui.button("Cancel", color=None, on_click=dialog.close).classes("any-btn is-38")
                ui.button("Run", icon=icon("play-solid"), color=None, on_click=run) \
                    .props('data-testid="rs-run"').classes("any-primary")
        dialog.open()

    async def revert(self) -> None:
        if self.file is None:
            return
        self.dirty = False
        await self.open(self.file, self.index)

    def open_history(self) -> None:
        if self.file is None:
            return
        path = safe_path(self.svc.tests.suite_dir(self.gen.system), self.file)

        async def reload() -> None:
            self.dirty = False
            self.list_view.refresh()
            try:
                await self.open(self.file, self.index)
            except (ValueError, IndexError, OSError):
                self.file = None
                self.editor.refresh()

        open_file_history(f"{self.file}", path, reload)

    async def delete(self) -> None:
        if self.file is None or not guard("edit", "delete test case", system=self.gen.system or None):
            return
        if not await confirm(
                f"Delete test case '{self.meta.get('testCaseID')}' from {self.file}?", "Delete", "negative"):
            return
        try:
            self.svc.tests.delete(self.gen.system, self.file, self.index, self.hash)
        except SAVE_ERRORS as e:
            ui.notify(str(e), type="negative")
            return
        audit("testcase.delete", f"{self.gen.system}/{self.file}", test_id=self.meta.get("testCaseID"))
        ui.notify("Deleted", type="positive")
        self.file = self.index = self.hash = None
        self.dirty = False
        self.editor.refresh()
        self.list_view.refresh()

    def _file_dialog(self, title: str, default_id: str, on_ok) -> None:
        files = self.svc.tests.files(self.gen.system) if self.gen.system else []
        new_label = "+ New file..."
        with ui.dialog() as dialog, ui.card().classes("any-app any-dialog w-[28rem]"):
            text("h2", title, "any-title")
            with labelled("Test case ID", "dlg-tc-id"):
                test_id = ui.input(value=default_id).props('for="dlg-tc-id"').classes("w-full")
            with labelled("File", "dlg-file"):
                file_sel = ui.select(files + [new_label], value=self.file if self.file in files
                                     else (files[0] if files else new_label)).props('for="dlg-file"').classes("w-full")
            with labelled("New file name", "dlg-new-file") as new_box:
                new_name = ui.input(placeholder="MyTests.json").props('for="dlg-new-file"').classes("w-full")
            new_box.bind_visibility_from(file_sel, "value", value=new_label)

            def ok():
                tid = (test_id.value or "").strip()
                if not tid:
                    ui.notify("Test case ID is required", type="warning")
                    return
                try:
                    target = (self.svc.tests.normalize_file_name(new_name.value or "")
                              if file_sel.value == new_label else file_sel.value)
                except PathError as e:
                    ui.notify(str(e), type="warning")
                    return
                dialog.close()
                on_ok(tid, target)

            with ui.element("div").classes("any-dialog-actions"):
                ui.button("Cancel", color=None, on_click=dialog.close).classes("any-btn is-38")
                ui.button("Create", color=None, on_click=ok).classes("any-primary")
        dialog.open()

    async def new_test_dialog(self) -> None:
        if not self.gen.system:
            ui.notify("Pick a system first", type="warning")
            return
        if self.dirty and not await confirm("Discard unsaved changes to this test case?", "Discard", "negative"):
            return
        self.dirty = False
        system = self.gen.system
        self._file_dialog("New test case", f"TC-{system}-NEW", lambda tid, rel: self._create(rel, {
            "testCaseID": tid, "system": system, "env": "dev", "module": "", "tags": [system], "steps": []}))

    def copy_dialog(self) -> None:
        tc = self._current()
        if tc is None:
            return
        self._file_dialog("Copy test case", f"{tc.get('testCaseID', '')}-COPY",
                          lambda tid, rel: self._create(rel, {**tc, "testCaseID": tid}))

    def _create(self, rel: str, tc: dict) -> None:
        if not guard("edit", "create test case", system=self.gen.system or None):
            return
        try:
            index, sha = self.svc.tests.save(self.gen.system, rel, None, tc, None)
        except SAVE_ERRORS as e:
            ui.notify(f"Not created: {e}", type="negative", multi_line=True)
            return
        self.file, self.index, self.hash = rel, index, sha
        self.json_mode = False
        self._set_model(tc)
        self.validate(notify=False)
        self.list_view.refresh()
        audit("testcase.create", f"{self.gen.system}/{rel}", test_id=tc["testCaseID"])
        ui.notify(f"Created {tc['testCaseID']} in {rel}", type="positive")


# ───────────── page (POM) editor ─────────────

@dataclass
class FieldRow:
    name: str
    cfg: dict


class PageEditor:
    def __init__(self, gen: "GeneratorPanel"):
        self.gen = gen
        self.svc = services()
        self.rel: str | None = None
        self.hash: str | None = None
        self.page: dict = {}
        self.rows: list[FieldRow] = []
        self.dirty = False
        self.json_mode = False
        self.field_filter = ""
        self.folder = ALL_FOLDERS  # the folder filter of the page list
        self.usage: Usage | None = None  # who uses this page's fields (tests, common actions)
        self.orig_names: list[str] = []

        with ui.element("div").classes("any-split"):
            with ui.element("section").classes("any-card any-split-list").props('aria-label="Pages"'):
                with ui.element("div").classes("any-list-head"):
                    self.search = ui.input(placeholder="Search pages").props(
                        'clearable aria-label="Search pages"').classes("flex-1")
                    icon_button("plus", "New page", self.new_page_dialog)
                    icon_button("rotate-cw", "Reload", lambda: self.list_view.refresh())
                self.list_view()
            with ui.element("section").classes("any-card any-split-main").props('aria-label="Page editor"'):
                self.editor()

    @ui.refreshable_method
    def list_view(self) -> None:
        system = self.gen.system
        if not system:
            ui.label("Pick a system.").classes("any-empty any-muted")
            return
        refs = self.svc.pom.list_pages(system)
        try:
            usage = UsageIndex(self.svc.tests).scan(system)
        except (OSError, ValueError):
            usage = Usage()
        users: dict[str, int] = {}
        for r in refs:
            for c in r.uses:
                users[c] = users.get(c, 0) + 1
        rows = [{"rel": r.rel, "name": r.name, "folder": r.rel.rpartition("/")[0], "fields": r.fields,
                 "used": usage.page_count(r.name) + users.get(r.name, 0), "dup": r.duplicate,
                 "comp": r.component} for r in refs]
        has_folders = any(r["folder"] for r in rows)
        choices = folder_choices(r["folder"] for r in rows)
        if self.folder not in choices:
            self.folder = ALL_FOLDERS
        rows = [r for r in rows if in_folder(r["folder"], self.folder)]
        columns = [{"name": "name", "label": "Page", "field": "name", "align": "left", "sortable": True}]
        if has_folders:  # the column is only worth its width when some page is in a folder
            columns.append({"name": "folder", "label": "Folder", "field": "folder", "align": "left",
                            "sortable": True})
        columns += [{"name": "fields", "label": "Fields", "field": "fields", "align": "right", "sortable": True},
                    {"name": "used", "label": "Used by", "field": "used", "align": "right", "sortable": True}]
        if choices:
            with ui.element("div").classes("any-folder-filter"):
                ui.select(choices, value=self.folder, on_change=lambda e: self._set_folder(e.value)) \
                    .props('outlined dense options-dense aria-label="Folder filter" data-testid="page-folder-filter" '
                           f'dropdown-icon="{icon("chevron-down")}" popup-content-class="any-menu"').classes("w-full")
        with ui.element("div").classes("any-table-wrap").props('tabindex="0"'):
            table = ui.table(rows=rows, row_key="rel", pagination=15, columns=columns) \
                .classes("w-full is-clickable is-compact")
            styled_table(table, len(rows))
            table.add_slot("body-cell-name", f'''
                <q-td :props="props"><span class="any-tc-name">{{{{ props.value }}}}</span>
                  <span v-if="props.row.comp" class="any-tag" title="Shared component: pages use its fields"
                        >component</span>
                  <span v-if="props.row.dup" class="any-dup"
                        title="Another page has this name: a test that uses it fails until one is renamed"
                        aria-label="Duplicate page name">{svg("triangle-alert")}</span>
                </q-td>''')
            table.add_slot("body-cell-folder", f'''
                <q-td :props="props">
                  <span v-if="props.value" class="any-file">{svg("folder")}{{{{ props.value }}}}</span>
                  <span v-else class="any-muted">—</span>
                </q-td>''')
            table.add_slot("body-cell-fields", '<q-td :props="props" class="any-num">{{ props.value }}</q-td>')
            table.add_slot("body-cell-used", '''
                <q-td :props="props" class="any-num">
                  <span v-if="props.value">{{ props.value }}</span>
                  <span v-else class="any-muted" title="No test or common action uses this page">unused</span>
                </q-td>''')
            table.add_slot("no-data", '<div class="any-muted text-sm">'
                                      'No pages for this system yet - use + to create one.</div>')
            self.search.bind_value(table, "filter")
            table.on("rowClick", lambda e: self.open(e.args[1]["rel"]))

    def _set_folder(self, folder: str) -> None:
        self.folder = folder or ALL_FOLDERS
        self.list_view.refresh()

    async def open(self, rel: str) -> None:
        if self.dirty and not await confirm("Discard unsaved changes to this page?", "Discard", "negative"):
            return
        try:
            data, sha = self.svc.pom.load(self.gen.system, rel)
        except SAVE_ERRORS as e:
            ui.notify(str(e), type="negative")
            return
        self.rel, self.hash = rel, sha
        self.gen.remember(page=rel, system=self.gen.system)
        self._set_model(data)

    def _set_model(self, data: dict) -> None:
        self.page = {k: copy.deepcopy(v) for k, v in data.items() if k != "fields"}
        self.rows = [FieldRow(k, copy.deepcopy(v) if isinstance(v, dict) else {"locator": str(v)})
                     for k, v in (data.get("fields") or {}).items()]
        self.dirty = False
        self.orig_names = list((data.get("fields") or {}).keys())
        self.refresh_usage()
        self.refresh_health()
        self.editor.refresh()

    def refresh_health(self) -> None:
        """Each field's identity health over the system's recent runs (webapp/services/identity_health.py)."""
        from webapp.services.identity_health import RECENT_RUNS, collect
        try:
            runs = self.svc.runs.query(self.gen.system, finished_only=True, limit=RECENT_RUNS)
            self.health = collect(runs, self.gen.system)
        except Exception:  # noqa: BLE001 - health is a hint; the editor must open regardless
            self.health = {}

    def refresh_usage(self) -> None:
        try:
            self.usage = UsageIndex(self.svc.tests).scan(self.gen.system) if self.gen.system else None
        except (OSError, ValueError):
            self.usage = None
        # a shared component's fields are used under the names the pages using it give them
        self.aliases = self.svc.pom.aliases(self.gen.system, self._page_name()) \
            if self.rel and self.page.get("component") is True else {}

    def field_uses(self, name: str) -> list | None:
        if self.usage is None or not name:
            return None
        where = getattr(self, "aliases", {}).get(name) or [(self._page_name(), name)]
        return [u for screen, full in where for u in self.usage.field_uses(screen, full)]

    def build(self) -> dict:
        fields = {}
        for row in self.rows:
            name = row.name.strip()
            if not name:
                raise ValueError("A field has no name.")
            if name in fields:
                raise ValueError(f"Field '{name}' is defined twice.")
            fields[name] = row.cfg
        page = {k: v for k, v in self.page.items() if v not in ("", None, [])}
        page["fields"] = fields
        return page

    def touch(self) -> None:
        draft_review.dirty(self)
        if not self.dirty:
            self.dirty = True
            self.dirty_badge.set_visibility(True)

    @ui.refreshable_method
    def editor(self) -> None:
        if self.rel is None:
            ui.label("Select a page on the left, or create a new one with +.").classes("any-empty any-muted")
            return
        name = self.rel.rpartition("/")[2][:-5]
        with ui.element("div").classes("any-editor-head"):
            with ui.element("div").classes("any-editor-title"):
                text("h2", name, "any-title")
                text("span", f"Pages/{self.gen.system}/{self.rel}", "any-tc-code")
                self.dirty_badge = text("span", "unsaved", "any-pill pill-warn")
                self.dirty_badge.set_visibility(self.dirty)
            with ui.element("div").classes("any-toolbar"):
                ui.toggle({False: "Form", True: "JSON"}, value=self.json_mode, on_change=self.toggle_json) \
                    .props("no-caps unelevated").classes("any-segmented")
                with ui.button("Maintain", icon=icon("list-checks"), color=None).classes("any-btn is-38") \
                        .props('data-testid="page-maintain"').tooltip("Rename and tidy this page"):
                    with ui.menu():
                        ui.menu_item("Recover session draft", on_click=lambda: authoring.recover(self))
                        ui.menu_item("Rename page...", on_click=self.rename_page_dialog)
                        ui.menu_item("Rename a field...", on_click=self.rename_field_dialog)
                        ui.menu_item("Tidy up this page...", on_click=self.tidy_dialog)
                        ui.menu_item("Move fields into a component...", on_click=lambda: extract_dialog(self))
                        ui.menu_item("Check all locators on the live page...",
                                     on_click=lambda: open_locator_health(self))
                workbench.action("Review page", lambda: draft_review.inspect_draft(self, True))
                ui.button("Revert", icon=icon("undo-2"), color=None, on_click=self.revert).classes("any-btn is-38")
                ui.button("History", icon=icon("history"), color=None, on_click=self.open_history) \
                    .props('data-testid="page-history"').classes("any-btn is-38") \
                    .tooltip("Earlier versions of this page")
                ui.button("Save", icon=icon("save"), color=None, on_click=self.save).classes("any-primary")
        draft_review.diagnostics(self, True)
        self.usage_view()
        if self.json_mode:
            try:
                source = json.dumps(self.build(), indent=2, ensure_ascii=False)
            except ValueError as e:
                source = f"// Fix form errors first: {e}"
            self.code = ui.codemirror(source, language="JSON", line_wrapping=True).classes("any-code h-[65vh]")
            self.code.on_value_change(lambda: self.touch())
            return
        self.page_form()
        self.components = ComponentsSection(self)
        self.fields_view()

    def page_form(self) -> None:
        def bind(key):
            def handler(e):
                self.page[key] = e.value
                self.touch()
            return handler

        def page_input(label: str, key: str) -> None:
            with labelled(label, f"pg-{key}").classes("is-grow"):
                ui.input(value=self.page.get(key) or "", on_change=bind(key)) \
                    .props(f'for="pg-{key}"').classes("w-full mono-input")

        with ui.expansion("Page settings (URL, title and error checks)", icon=icon("settings")) \
                .classes("any-disclosure is-section"):
            with ui.element("div").classes("any-disclosure-body"):
                with ui.element("div").classes("any-form-row"):
                    page_input("path (appended to base_url)", "path")
                    page_input("fullpath (absolute URL)", "fullpath")
                with ui.element("div").classes("any-form-row"):
                    page_input("titleLocator", "titleLocator")
                    page_input("titleContains", "titleContains")
                with ui.element("div").classes("any-form-row"):
                    for key in ("errorLocators", "errorContains"):
                        value = self.page.get(key)
                        with labelled(key, f"pg-{key}").classes("is-grow"):
                            ui.input_chips(value=list(value) if isinstance(value, list) else [],
                                           new_value_mode="add-unique", on_change=bind(key)) \
                                .props(f'for="pg-{key}"').classes("w-full any-multi")
                others = [k for k in self.page if k not in PAGE_KEYS]
                if others:
                    ui.label("Other page keys (edit in JSON view): " + ", ".join(others)) \
                        .classes("any-muted text-xs")

    @ui.refreshable_method
    def fields_view(self) -> None:
        autogen = self.svc.pom.autogen_rules()
        with ui.element("div").classes("any-steps"):
            with ui.element("div").classes("any-section-head"):
                with ui.element("div").classes("any-head-left"):
                    text("h3", "Fields", "any-title")
                    text("span", str(len(self.rows)), "any-count-pill mono")
                    ui.input(placeholder="Filter fields", value=self.field_filter, on_change=self._set_filter) \
                        .props('clearable debounce=300 aria-label="Filter fields"').classes("w-56")
                with ui.element("div").classes("flex gap-2"):
                    workbench.action("Locator library", self.open_library)
                    ui.button("From HTML", icon=icon("sparkles"), color=None,
                              on_click=lambda: open_html_page(self)).props('data-testid="html-open"') \
                        .classes("any-btn is-32") \
                        .tooltip("Build fields and the first step from the page's pasted HTML: no browser, no login")
                    ui.button("From page", icon=icon("scan-search"), color=None,
                              on_click=lambda: open_page_scan(self)).props('data-testid="scan-open"') \
                        .classes("any-btn is-32").tooltip("Add fields by scanning the live page")
                    ui.button("Field", icon=icon("plus"), color=None, on_click=self.add_field) \
                        .classes("any-btn is-32")
                    ui.button("Learn identities", icon=icon("shield"), color=None,
                              on_click=lambda: open_learn(self)).props('data-testid="learn-open"') \
                        .classes("any-btn is-32") \
                        .tooltip("Give fields an identity from the live page, so runs survive broken locators")
            with ui.element("div").classes("any-grid-scroll").props('tabindex="0"'):
                with ui.element("div").classes("any-field-grid is-head").props('aria-hidden="true"'):
                    for label in ("Name", "Type", "Locator", "Index", "autoGen", ""):
                        ui.label(label)
                needle = (self.field_filter or "").casefold()
                shown = [r for r in self.rows if not needle or needle in r.name.casefold()
                         or needle in str(r.cfg.get("locator", "")).casefold()]
                for row in shown:
                    self.field_row(row, autogen)
            if needle and len(shown) < len(self.rows):
                ui.label(f"{len(self.rows) - len(shown)} field(s) hidden by filter").classes("any-muted text-xs")

    def _set_filter(self, e) -> None:
        self.field_filter = e.value or ""
        self.fields_view.refresh()

    def field_row(self, row: FieldRow, autogen: list[str]) -> None:
        def set_name(e):
            row.name = e.value or ""
            self.touch()

        def set_cfg(key, cast=None):
            def handler(e):
                value = e.value
                if value in ("", None):
                    row.cfg.pop(key, None)
                else:
                    row.cfg[key] = cast(value) if cast else value
                self.touch()
            return handler

        types = FIELD_TYPES + ([row.cfg["type"]] if row.cfg.get("type") and row.cfg["type"] not in FIELD_TYPES else [])
        gen_key = "autogen" if "autogen" in row.cfg and "autoGen" not in row.cfg else "autoGen"
        gens = autogen + ([row.cfg[gen_key]] if row.cfg.get(gen_key) and row.cfg[gen_key] not in autogen else [])
        extra = [k for k in row.cfg if k not in ("type", "locator", "index", gen_key)]
        with ui.element("div").classes("any-field-grid"):
            uses = self.field_uses(row.name)
            name_box = ui.input(value=row.name, on_change=set_name).props('aria-label="Name"').classes("mono-input")
            if uses is not None:
                name_box.classes("is-unused" if not uses else "")
                name_box.tooltip("Not used by any test or common action" if not uses else
                                 f"Used in {len(uses)} step{'' if len(uses) == 1 else 's'}")
            ui.select(types, value=row.cfg.get("type"), with_input=True, new_value_mode="add-unique",
                      on_change=set_cfg("type")).props('aria-label="Type"')
            ui.input(value=str(row.cfg.get("locator", "")), on_change=set_cfg("locator")) \
                .props('aria-label="Locator"').classes("mono-input")
            ui.number(value=row.cfg.get("index"), precision=0, on_change=set_cfg("index", int)) \
                .props('aria-label="Index"').classes("mono-input")
            ui.select(gens, value=row.cfg.get(gen_key), with_input=True, clearable=True,
                      on_change=set_cfg(gen_key)).props('aria-label="autoGen"')
            with ui.element("div").classes("flex items-center no-wrap"):
                more = icon_button("braces", "All keys: " + (", ".join(extra) if extra else "none"),
                                   lambda: self.field_dialog(row), "is-32")
                if extra:
                    more.classes("is-active")

                def check() -> None:
                    if guard("check", "check locator"):
                        open_locator_check(self.gen.system, self._page_name(), dict(self.page), row.name,
                                           dict(row.cfg), on_apply=lambda c: self.set_locator(row, c))

                icon_button("scan-search", "Check locator on the live page", check, "is-32")
                health = getattr(self, "health", {}).get((self.gen.system, self._page_name(), row.name))
                label, tone = health_label(row.cfg, health)
                ident = icon_button("shield", label, lambda h=health: open_identity(self, row, h), "is-32") \
                    .props(f'data-testid="identity-{row.name}" data-tone="{tone}"')
                ident.classes(f"any-identity is-{tone}")
                icon_button("x", "Remove field", lambda: self.remove_field(row), "is-32").classes("is-danger")

    def set_locator(self, row: FieldRow, locator_keys: dict) -> None:
        """Replace the row's locator keys (an accepted suggestion); the page stays unsaved until Save."""
        keep = {k: v for k, v in row.cfg.items() if k not in LOCATOR_KEYS}
        row.cfg = {**keep, **locator_keys}
        self.touch()
        self.editor.refresh()

    def _page_name(self) -> str:
        return (self.rel or "").rpartition("/")[2].removesuffix(".json") or "New page"

    @ui.refreshable_method
    def usage_view(self) -> None:
        if self.rel is None or self.usage is None:
            return
        owners: dict[tuple[str, str], object] = {}
        for use in self.usage.page_uses(self._page_name()):
            owners.setdefault((use.file, use.owner), use)
        if not owners and self.page.get("component") is True:
            return  # a shared component is used through pages: the Components section lists them
        if not owners:
            with ui.element("div").classes("any-form-row"):
                text("span", "Not used by any test or common action", "any-pill pill-warn")
            return
        n = len(owners)
        with ui.expansion(f"Used by {n} test{'' if n == 1 else 's'} / common action{'' if n == 1 else 's'}",
                          icon=icon("book-open")).classes("any-disclosure").props('data-testid="page-used-by"'):
            with ui.element("div").classes("any-disclosure-body"):
                for (file, owner), use in sorted(owners.items(), key=lambda kv: (kv[0][0].casefold(), kv[0][1])):
                    if use.source == "test" and use.folder == self.gen.system:
                        ui.button(f"{owner}  -  {file}", color=None,
                                  on_click=lambda u=use: self.gen.open_test(u.rel, u.index)) \
                            .props("flat no-caps align=left").classes("any-ghost")
                    else:
                        text("div", f"{owner}  -  {file}", "any-muted text-sm")

    # ───── maintenance: rename, tidy (all-or-nothing, previewed) ─────

    def _ready_for_refactor(self) -> bool:
        if not guard("edit", "change pages and tests", system=self.gen.system or None):
            return False
        if self.dirty or self.gen.tests.dirty:
            ui.notify("Save or revert your unsaved edits first: this changes several files.", type="warning")
            return False
        return True

    def refactor_dialog(self, title: str, intro: str, build_inputs: Callable[[], None],
                        make_plan: Callable[[], Plan], audit_action: str, audit_target: str,
                        reopen: Callable[[], str | None] = lambda: None, apply_label: str = "Apply") -> None:
        """Inputs, then Preview (what would change, nothing written), then Apply (all files or none)."""
        state: dict = {"plan": None}
        with ui.dialog() as dialog, ui.card().classes("any-app any-dialog w-[40rem]"):
            text("h2", title, "any-title")
            ui.label(intro).classes("any-muted text-sm")
            build_inputs()
            result = ui.element("div").classes("flex flex-col gap-1 w-full")

            def preview() -> None:
                result.clear()
                state["plan"] = None
                try:
                    plan = make_plan()
                except (RefactorError, OSError, ValueError) as e:
                    with result:
                        ui.label(str(e)).classes("any-err-line")
                    apply_button.set_enabled(False)
                    return
                with result:
                    if plan.empty:
                        ui.label("Nothing to change.").classes("any-muted text-sm")
                    else:
                        text("div", "These files will change:", "any-eyebrow")
                        for line in plan.summary():
                            text("div", line, "any-small")
                state["plan"] = None if plan.empty else plan
                apply_button.set_enabled(not plan.empty)

            async def apply() -> None:
                plan = state["plan"]
                if plan is None or not guard("edit", audit_action, audit_target, system=self.gen.system or None):
                    return
                try:
                    apply_plan(plan)
                except (ConflictError, OSError, ValueError) as e:
                    ui.notify(f"Nothing was changed: {e}", type="negative", multi_line=True, timeout=8000)
                    return
                audit(audit_action, audit_target, files=len(plan.docs) + len(plan.renames))
                dialog.close()
                ui.notify(f"Done: {len(plan.docs)} file(s) updated"
                          + (f", {len(plan.renames)} renamed" if plan.renames else ""), type="positive")
                await self.after_refactor(reopen())

            with ui.element("div").classes("any-dialog-actions"):
                ui.button("Cancel", color=None, on_click=dialog.close).classes("any-btn is-38")
                ui.button("Preview", icon=icon("search"), color=None, on_click=preview) \
                    .props('data-testid="refactor-preview"').classes("any-btn is-38")
                apply_button = ui.button(apply_label, color=None, on_click=apply) \
                    .props('data-testid="refactor-apply"').classes("any-primary")
                apply_button.set_enabled(False)
        dialog.open()

    async def after_refactor(self, new_rel: str | None) -> None:
        """Reload what the change touched: this page, the page list, the tests and the open test."""
        rel = new_rel or self.rel
        self.dirty = False
        if rel:
            await self.open(rel)
        self.list_view.refresh()
        self.gen.tests.load_refs()
        self.gen.tests.reload_list()
        if self.gen.tests.file is not None:
            await self.gen.tests.open(self.gen.tests.file, self.gen.tests.index or 0)

    def rename_page_dialog(self) -> None:
        if not self._ready_for_refactor():
            return
        system, old = self.gen.system, self._page_name()
        holder: dict = {}

        def inputs() -> None:
            with labelled("New page name", "rn-page"):
                holder["name"] = ui.input(value=old).props('for="rn-page" data-testid="rename-new"') \
                    .classes("w-full mono-input")

        def make_plan() -> Plan:
            r = Refactor(self.svc.pom, self.svc.tests)
            r.rename_page(system, old, str(holder["name"].value or ""))
            return r.plan()

        def reopen() -> str:
            new = str(holder["name"].value).strip().removesuffix(".json")
            folder = self.rel.rpartition("/")[0] if self.rel and "/" in self.rel else ""
            return f"{folder}/{new}.json" if folder else f"{new}.json"

        self.refactor_dialog(f"Rename page {old}", "The file is renamed and every step that uses the page, in "
                             "tests and common actions, is updated.", inputs, make_plan, "page.rename",
                             f"{system}/{old}", reopen, "Rename")

    def rename_field_dialog(self) -> None:
        if not self._ready_for_refactor():
            return
        system, page = self.gen.system, self._page_name()
        names = [r.name for r in self.rows if r.name in self.orig_names]
        if not names:
            ui.notify("This page has no saved fields to rename.", type="warning")
            return
        holder: dict = {}

        def inputs() -> None:
            with ui.element("div").classes("any-form-row"):
                with labelled("Field", "rf-old").classes("is-grow"):
                    holder["old"] = ui.select(names, value=names[0]).props('for="rf-old"').classes("w-full")
                with labelled("New name", "rf-new").classes("is-grow"):
                    holder["new"] = ui.input().props('for="rf-new" data-testid="rename-new"') \
                        .classes("w-full mono-input")

        def make_plan() -> Plan:
            r = Refactor(self.svc.pom, self.svc.tests)
            r.rename_field(system, page, str(holder["old"].value), str(holder["new"].value or ""))
            return r.plan()

        self.refactor_dialog(f"Rename a field on {page}", "The field is renamed on the page and in every step "
                             "that uses it, in tests and common actions.", inputs, make_plan, "field.rename",
                             f"{system}/{page}", apply_label="Rename")

    def tidy_dialog(self) -> None:
        if not self._ready_for_refactor():
            return
        system, page = self.gen.system, self._page_name()
        findings = tidy_analyze(self.svc.pom, self.svc.tests, system, page)
        boxes: dict[str, object] = {}

        def inputs() -> None:
            if not findings:
                ui.label("Nothing to tidy: no duplicates, unused fields or redundant settings.") \
                    .classes("any-muted text-sm")
            for f in findings:
                with ui.element("div").classes("flex flex-col gap-1 w-full"):
                    if f.fixable:
                        boxes[f.id] = ui.checkbox(f.title, value=f.default).props(f'data-testid="tidy-{f.kind}"')
                    else:
                        text("div", f.title, "any-warn-line")
                    text("div", f.detail, "any-muted text-xs")

        def make_plan() -> Plan:
            chosen = [f for f in findings if f.id in boxes and boxes[f.id].value]
            if not chosen:
                raise RefactorError("Tick at least one change.")
            return tidy_plan(self.svc.pom, self.svc.tests, system, page, chosen)

        self.refactor_dialog(f"Tidy up {page}", "Pick the changes, preview them, then apply. Nothing is written "
                             "until you apply, and a failure leaves every file as it was.", inputs, make_plan,
                             "page.tidy", f"{system}/{page}", apply_label="Apply changes")

    def field_dialog(self, row: FieldRow) -> None:
        with ui.dialog() as dialog, ui.card().classes("any-app any-dialog w-[36rem]"):
            text("h2", f"Field '{row.name}' - all keys", "any-title")
            ui.label("role, name, nested, tableId, waitForNewTab, focus, placeholder, label, text, contains, ...") \
                .classes("any-muted text-xs")
            code = ui.codemirror(json.dumps(row.cfg, indent=2, ensure_ascii=False), language="JSON") \
                .classes("any-code h-72")
            indexed = ui.switch("Repeats with the step's index (indexed)", value=bool(row.cfg.get("indexed"))) \
                .tooltip("A step with \"index\": N uses N as this field's index: one set of fields for every "
                         "row or section")

            def apply():
                try:
                    cfg = json.loads(code.value)
                    if not isinstance(cfg, dict):
                        raise ValueError("must be a JSON object")
                except ValueError as e:
                    ui.notify(f"Invalid JSON: {e}", type="negative")
                    return
                if indexed.value:
                    cfg["indexed"] = True
                else:
                    cfg.pop("indexed", None)
                row.cfg = cfg
                self.touch()
                dialog.close()
                self.fields_view.refresh()

            with ui.element("div").classes("any-dialog-actions"):
                ui.button("Cancel", color=None, on_click=dialog.close).classes("any-btn is-38")
                ui.button("Apply", color=None, on_click=apply).classes("any-primary")
        dialog.open()

    async def open_library(self):
        await authoring.library(self)

    def add_field(self) -> None:
        self.rows.append(FieldRow("", {"type": "text", "locator": ""}))
        self.field_filter = ""
        self.touch()
        self.fields_view.refresh()

    def remove_field(self, row: FieldRow) -> None:
        self.rows.remove(row)
        self.touch()
        self.fields_view.refresh()

    def _current(self) -> dict | None:
        try:
            data = json.loads(self.code.value) if self.json_mode else self.build()
            self.svc.pom.validate(data)
            return data
        except ValueError as e:
            ui.notify(str(e), type="negative", multi_line=True)
            return None

    def toggle_json(self, e) -> None:
        if e.value == self.json_mode:
            return
        data = self._current()
        if data is None:
            e.sender.value = self.json_mode
            return
        dirty = self.dirty
        self.json_mode = e.value
        self._set_model(data)
        if dirty:
            self.touch()

    async def save(self) -> None:
        data = self._current()
        if data is None or not guard("edit", "save page", self.rel or "", system=self.gen.system or None):
            return
        gone = [n for n in self.orig_names if n not in (data.get("fields") or {})]
        broken = [n for n in gone if self.field_uses(n)]
        if broken and not await confirm(
                f"{', '.join(broken)} {'is' if len(broken) == 1 else 'are'} used by tests but no longer on this page. "
                "Renaming or removing a field here does not update those tests (use Maintain > Rename a field). "
                "Save anyway?", "Save anyway", "negative"):
            return
        try:
            self.hash = self.svc.pom.save(self.gen.system, self.rel, data, self.hash)
        except SAVE_ERRORS as e:
            ui.notify(f"Not saved: {e}", type="negative", multi_line=True, timeout=8000)
            return
        self._set_model(data)
        self.list_view.refresh()
        self.gen.tests.load_refs()
        audit("page.save", f"{self.gen.system}/{self.rel}")
        ui.notify(f"Saved {self.rel}", type="positive")

    async def revert(self) -> None:
        if self.rel is not None:
            self.dirty = False
            await self.open(self.rel)

    def open_history(self) -> None:
        if self.rel is None:
            return

        async def reload() -> None:
            self.dirty = False
            await self.open(self.rel)

        open_file_history(self.rel, safe_path(self.svc.pom.pages_dir(self.gen.system), self.rel), reload)

    async def new_page_dialog(self) -> None:
        system = self.gen.system
        if not system:
            ui.notify("Pick a system first", type="warning")
            return
        if self.dirty and not await confirm("Discard unsaved changes to this page?", "Discard", "negative"):
            return
        folders = sorted({r.rel.rpartition("/")[0] for r in self.svc.pom.list_pages(system)} - {""}, key=str.casefold)
        with ui.dialog() as dialog, ui.card().classes("any-app any-dialog w-[28rem]"):
            text("h2", f"New page in {system}", "any-title")
            with labelled("Folder (optional - type a new one)", "dlg-folder"):
                folder = ui.select(folders, with_input=True, new_value_mode="add-unique", clearable=True) \
                    .props('for="dlg-folder"').classes("w-full")
            with labelled("Page name", "dlg-page"):
                name = ui.input(placeholder="loginPage").props('for="dlg-page"').classes("w-full")

            def ok():
                if not guard("edit", "create page", system=self.gen.system or None):
                    return
                try:
                    rel = self.svc.pom.create(system, folder.value or "", name.value or "")
                    audit("page.create", f"{system}/{rel}")
                    data, sha = self.svc.pom.load(system, rel)
                except SAVE_ERRORS as e:
                    ui.notify(str(e), type="warning")
                    return
                dialog.close()
                self.rel, self.hash = rel, sha
                self.json_mode = False
                self._set_model(data)
                self.list_view.refresh()
                self.gen.tests.load_refs()
                ui.notify(f"Created {rel}", type="positive")

            with ui.element("div").classes("any-dialog-actions"):
                ui.button("Cancel", color=None, on_click=dialog.close).classes("any-btn is-38")
                ui.button("Create", color=None, on_click=ok).classes("any-primary")
        dialog.open()


# ───────────── tab ─────────────

class GeneratorPanel:
    def __init__(self, on_run: Callable[[str], None] | None = None, jump=None, go_control=None, run_settings=None):
        self.svc = services()
        self.go_control = go_control  # shell callback: show the Control tab (where the run settings are)
        self.run_settings = run_settings  # shell callback: the browsers and options on the Control tab right now
        try:  # who this is, for remembering what they had open (read at page build, where it can be read)
            self._browser = str(app.storage.browser.get("id") or "")
        except Exception:  # noqa: BLE001
            self._browser = ""
        self._visited = False  # the Generator has been shown: its section and open items stay as they are
        self._restored = False
        self._unsaved_sent = False
        self.on_run = on_run  # shell callback: follow a started run on the Control tab
        self.jump = jump  # shell callback: open a test case or page (the paused-run panel's links)
        systems = self.all_systems()
        default = self.svc.env.load().get("systemConfig")
        self.system: str | None = default if default in systems else (systems[0] if systems else None)
        with ui.element("div").classes("any-page-inner is-wide") as self.root:
            with ui.element("div").classes("any-page-head"):
                with ui.element("div").classes("any-head-left"):
                    with labelled("System", "gen-system"):
                        self.system_select = ui.select(systems, value=self.system, on_change=self.on_system) \
                            .props('for="gen-system"').classes("w-48")
                    ui.label("Edits are saved straight to the workspace JSON files.").classes("any-muted text-sm")
                with ui.element("div").classes("any-head-right"):
                    from webapp.ui.guide import guide
                    from webapp.ui.scope import compact
                    compact(self.root)
                    workbench.action("Workspace guide", lambda: guide(self))
                    if not LITE:
                        with ui.element("div").classes("any-recorder"):
                            self.recorder_switch = ui.switch("Recorder", value=self.svc.recorder_enabled(),
                                                             on_change=self._toggle_recorder) \
                                .props('data-testid="recorder-switch"') \
                                .tooltip("Record tests in a real browser (Playwright codegen). Saved to .env.")
                            self.record_button = ui.button("Record", icon=icon("circle-play"), color=None,
                                                           on_click=lambda: guard("record", "record") and
                                                           open_recorder(self)) \
                                .props('flat unelevated no-caps data-testid="record-button"').classes("any-btn is-38")
                            self.record_button.set_visibility(bool(self.recorder_switch.value))
                    with ui.tabs().props('no-caps inline-label indicator-color="transparent" '
                                         'aria-label="Generator sections"').classes("any-subtabs") as tabs:
                        tests_tab = ui.tab("Test cases", icon=icon("list-checks"))
                        pages_tab = ui.tab("Pages", icon=icon("app-window"))
                        data_tab = ui.tab("Data sets", icon=icon("braces")).props('data-testid="tab-data"')
                        common_tab = ui.tab("Common actions", icon=icon("copy")).props('data-testid="tab-common"')
                        if not LITE:
                            studio_tab = ui.tab("Studio", icon=icon("play")).props('data-testid="tab-studio"')
                            self.studio_tab = studio_tab
                self.sections, self.pages_tab, self.tests_tab, self.data_tab = tabs, pages_tab, tests_tab, data_tab
                self.common_tab = common_tab
                tabs.on_value_change(self._section_changed)
            with ui.tab_panels(tabs, value=tests_tab).classes("w-full bg-transparent"):
                with ui.tab_panel(tests_tab).classes("p-0"):
                    self.tests = TestEditor(self)
                with ui.tab_panel(pages_tab).classes("p-0"):
                    self.pages = PageEditor(self)
                with ui.tab_panel(data_tab).classes("p-0"):
                    self.data = DataSetEditor(self)
                with ui.tab_panel(common_tab).classes("p-0"):
                    self.common = CommonActionEditor(self)
                if not LITE:
                    with ui.tab_panel(studio_tab).classes("p-0"):
                        self.studio = StudioEditor(self)
        self.tests.load_refs()
        # A reload or a closed tab with unsaved edits asks first (the browser's own prompt)
        ui.run_javascript("window.__anyUnsaved = false; if (!window.__anyUnloadHook) { window.__anyUnloadHook = true;"
                          " window.addEventListener('beforeunload', (e) => { if (window.__anyUnsaved) "
                          "{ e.preventDefault(); e.returnValue = ''; } }); }")
        with self.root:
            ui.timer(1.0, self._sync_unsaved)

    def remember(self, **values) -> None:
        """Note what is open, for this browser (not saved to disk; gone when the app restarts)."""
        if not self._browser:
            return
        _REMEMBERED.setdefault(self._browser, {}).update(values)
        while len(_REMEMBERED) > _REMEMBERED_MAX:
            _REMEMBERED.pop(next(iter(_REMEMBERED)))

    def recall(self) -> dict:
        return dict(_REMEMBERED.get(self._browser, {}))

    def _sync_unsaved(self) -> None:
        unsaved = self.has_unsaved()
        if unsaved:
            authoring.remember(self.tests)
            authoring.remember(self.pages)
        if unsaved != self._unsaved_sent:
            self._unsaved_sent = unsaved
            ui.run_javascript(f"window.__anyUnsaved = {'true' if unsaved else 'false'};")

    def _section_changed(self, e) -> None:
        if not self._visited:  # the tabs' own starting value, while the page is built: not a choice anyone made
            return
        value = e.value if isinstance(e.value, str) else getattr(e.value, "_props", {}).get("name", "")
        self.remember(section=value)

    async def open_page(self, name: str) -> None:
        """Jump to a page in the Pages tab (from a step)."""
        rel = self.svc.pom.screen_index(self.system).get(name) if self.system else None
        if not rel:
            ui.notify(f"Page {name!r} not found in Pages/{self.system}.", type="warning")
            return
        self.sections.set_value(self.pages_tab)
        await self.pages.open(rel)

    async def use_system(self, system: str) -> bool:
        """Switch to a system (asking about unsaved edits); False when it is unknown or the user stayed."""
        if system == self.system:
            return True
        if system not in (self.system_select.options or []):
            ui.notify(f"System {system!r} is not in the Generator.", type="warning")
            return False
        await self.on_system(SimpleNamespace(value=system, sender=self.system_select))
        if self.system != system:
            return False
        self.system_select.value = system  # its change handler sees the system already set and does nothing
        return True

    async def open_test(self, rel: str, index: int) -> None:
        """Jump to a test case in the Test cases tab (from a page's used-by list)."""
        self.sections.set_value(self.tests_tab)
        await self.tests.open(rel, index)

    async def open_studio(self, run_id: str) -> None:
        """Open the Studio on the browser of a paused run (from the paused panel's Continue in Studio)."""
        run = self.svc.runs.get(run_id)
        if LITE or run is None or not run.paused:
            ui.notify("That run is not waiting any more, or the Studio is not in this edition.", type="warning")
            return
        self.sections.set_value(self.studio_tab)
        await self.studio.continue_from_run(run)

    def refresh_run_settings(self) -> None:
        """The line under the test case toolbar follows the Control tab: say what a run from here will use now."""
        try:
            self.tests.settings_line.refresh()
        except Exception:  # noqa: BLE001 - no test case open yet, or the editor is not built: nothing to redraw
            pass

    async def show_default(self) -> None:
        """Default view when the Generator tab is opened: Pages, with the first page open in Form view.
        A page that is already open (possibly with unsaved edits) stays open."""
        self.choose_default_section()
        await self.open_default_page()

    def choose_default_section(self) -> None:
        """The first time the Generator is shown: the section this browser had open last (Pages the first time ever),
        chosen at once (not in a background task), so a section the user clicks right after opening the Generator is
        applied after it and wins. Later visits leave the section, and what is open in it, exactly as it was."""
        if self._visited:
            return
        self._visited = True
        names = {"Test cases": self.tests_tab, "Pages": self.pages_tab, "Data sets": self.data_tab,
                 "Common actions": self.common_tab}
        self.sections.set_value(names.get(self.recall().get("section"), self.pages_tab))

    async def _restore(self) -> bool:
        """Open the test case and page this browser had open last, if they are still there."""
        saved = self.recall()
        system = saved.get("system")
        if system and system != self.system and not await self.use_system(system):
            return False
        opened = False
        with self.root:
            test = saved.get("test")
            if isinstance(test, list) and len(test) == 2 and self.system:
                try:
                    self.svc.tests.get(self.system, test[0], int(test[1]))
                except (ValueError, IndexError, OSError, KeyError, *SAVE_ERRORS):
                    pass
                else:
                    await self.tests.open(test[0], int(test[1]))
                    opened = True
            page = saved.get("page")
            if isinstance(page, str) and self.system:
                try:
                    self.svc.pom.load(self.system, page)
                except (ValueError, OSError, KeyError, *SAVE_ERRORS):
                    pass
                else:
                    self.pages.json_mode = False
                    await self.pages.open(page)
                    opened = True
        return opened

    async def open_default_page(self) -> None:
        """What this browser had open last; failing that, the first page in Form view (unless a page is already
        open). Safe to run as a background task: it works inside the Generator's own element."""
        if not self._restored and self.system and self.pages.rel is None and self.tests.file is None:
            self._restored = True
            if await self._restore():
                return
        self._restored = True
        if self.pages.rel is not None or not self.system:
            return
        refs = sorted(self.svc.pom.list_pages(self.system), key=lambda r: r.rel.casefold())
        if refs:
            self.pages.json_mode = False
            with self.root:
                await self.pages.open(refs[0].rel)

    def runs_cleared(self) -> None:
        self.tests.runs_cleared()

    def refresh_after_fix(self, system: str, page_name: str, test_id: str) -> None:
        """A page or a test case was changed from a paused run: reload what the editors show of it (unless it has
        unsaved edits, which stay)."""
        if system == self.system:
            background_tasks.create(self._reload_after_fix(page_name, test_id), name="generator-reload-after-fix")

    async def _reload_after_fix(self, page_name: str, test_id: str) -> None:
        with self.root:
            self.tests.load_refs()
            self.tests.list_view.refresh()
            self.pages.list_view.refresh()
            if self.pages.rel and self.pages._page_name() == page_name and not self.pages.dirty:
                await self.pages.open(self.pages.rel)
            if self.tests.file is not None and self.tests.meta.get("testCaseID") == test_id and not self.tests.dirty:
                await self.tests.open(self.tests.file, self.tests.index or 0)

    def has_unsaved(self) -> bool:
        """Edits in the test case or page editor that are not on disk yet."""
        return bool(self.tests.dirty or self.pages.dirty or getattr(self.data, "dirty", False)
                    or getattr(self.common, "dirty", False))

    def set_ai(self, enabled: bool) -> None:
        self.tests.draft_button.set_visibility(enabled)

    def _toggle_recorder(self, e) -> None:
        if not guard("settings", "turn the recorder on or off"):
            self.recorder_switch.set_value(not e.value)
            return
        audit("setting", "recorderEnabled", value=bool(e.value))
        try:
            self.svc.env.save({"recorderEnabled": bool(e.value)})
        except (ValueError, OSError) as err:
            ui.notify(f"Could not save the setting to .env: {err}", type="negative")
            return
        self.record_button.set_visibility(bool(e.value))
        ui.notify("Recorder on: use Record to capture a test" if e.value else "Recorder off", type="info")

    def all_systems(self) -> list[str]:
        return sorted(set(self.svc.pom.systems()) | set(self.svc.tests.systems()) | set(self.svc.systems.systems()))

    async def on_system(self, e) -> None:
        if e.value == self.system:
            return
        if (self.tests.dirty or self.pages.dirty) and not await confirm(
                "Discard unsaved changes and switch system?", "Discard", "negative"):
            e.sender.value = self.system
            return
        self.system = e.value
        self.tests.file = self.tests.index = self.tests.hash = None
        self.pages.rel = self.pages.hash = None
        self.tests.dirty = self.pages.dirty = False
        self.tests.warnings, self.tests.errors = [], []
        self.tests.load_refs()
        for editor in (self.tests, self.pages):
            editor.list_view.refresh()
            editor.editor.refresh()
