"""Control tab: pick system/env/tags/browsers, preview tests, run, watch live, open Allure."""
from __future__ import annotations

from webapp.ui import workbench

import json
import re

from nicegui import run as nrun
from nicegui import ui

from webapp.services.env_config import LEVELS
from webapp.services.list_views import ALL_FOLDERS, folder_choices, folder_of, in_folder, visible_tags
from webapp.services.run_manager import Run, RunConfig
from webapp.services import table_pages
from webapp.auth import audit, guard
from webapp.state import services
from webapp.ui.live import live
from webapp.ui.components import (
    RESULT_COLUMNS, copy_button, eyebrow, field, fmt_seconds, icon_button, placeholder, plural, result_slots,
    split_test_id, status_pill_template, styled_table, test_case_template, text, tone,
)
from webapp.ui.clear_runs import clear_runs
from webapp.ui.console_view import ConsoleView
from webapp.ui.debug_panel import debug_banner, debug_note
from webapp.ui.failure_panel import failure_panel
from webapp.ui.run_actions import cancel_run, pause_run, rerun_test
from webapp.ui.test_details import open_test_details, result_rows
from webapp.ui.test_steps_dialog import open_test_steps
from webapp.ui.plan_dialog import open_plan
from webapp.ui.run_confirm import confirm_big_run
from webapp.ui.theme import icon, svg

BROWSERS = ["chrome", "msedge", "chromium", "firefox", "webkit"]
LOG_LINES_SHOWN = 1500
ACTIVE = ("queued", "running")
WORKERS_MIN, WORKERS_MAX = 1, 8
LOG_LEVEL_LABELS = {"ERROR": "Errors only", "WARNING": "Warnings and errors", "INFO": "Info (default)",
                    "DEBUG": "Debug (everything)"}
DENSE_BAR_RUNS = 12  # above this, duration-bar segments drop their labels (tooltips stay)

RUN_LOOK = {
    "passed": ("tone-pass", "circle-check", "Passed"),
    "failed": ("tone-fail", "circle-x", "Failed"),
    "error": ("tone-fail", "circle-x", "Error"),
    "running": ("tone-run", "loader-circle", "Running"),
    "queued": ("tone-run", "loader-circle", "Queued"),
    "cancelled": ("tone-idle", "square-solid", "Cancelled"),
}
IDLE_LOOK = ("tone-idle", "circle-play", "Idle")
# Legend order; passed and failed are always shown
LEGEND = [("passed", "passed", "passed"), ("failed", "failed", "failed"), ("error", "error", "error"),
          ("running", "running", "running"), ("queued", "idle", "queued"), ("not run", "idle", "not run"),
          ("skipped", "idle", "skipped"), ("cancelled", "idle", "cancelled"), ("xfailed", "idle", "xfailed"),
          ("xpassed", "passed", "xpassed")]
LEGEND_HELP = {"failed": "A step or check in the test failed",
               "error": "The test could not run to a result: the browser, its setup or a crash stopped it"}
ALLURE_RE = re.compile(r"^(?P<title>.+? not found)\. (?P<body>.*?)(?: Raw results: (?P<path>.+))?$")


def shown_lines(lines: list[str], dropped: int = 0, limit: int = LOG_LINES_SHOWN) -> list[str]:
    """The lines to put in the console: the last `limit`, led by a note saying how many earlier ones are not shown.
    `dropped`: lines the app no longer holds in memory (the console.log file has them all)."""
    hidden = max(len(lines) - limit, 0) + dropped
    shown = lines[-limit:]
    if hidden:
        shown = [f"[webapp] ... {hidden:,} earlier {'line is' if hidden == 1 else 'lines are'} not shown here: "
                 "open Console log for the whole output."] + shown
    return shown


def _split(value: str | None) -> list[str]:
    return [p.strip() for p in str(value or "").split(",") if p.strip()]


def _truthy(value: str | None) -> bool:
    return str(value or "").strip().lower() in ("true", "1", "yes", "y")


def _int(value: str | None, default: int) -> int:
    try:
        return int(float(str(value)))
    except (TypeError, ValueError):
        return default


def _chip_slot(kind: str) -> str:
    """selected-item slot for the multi-selects: chip + remove button."""
    mono = " mono" if kind == "tag" else ""
    leading = svg("globe", "any-chip-icon") if kind == "browser" else ""
    return (f'<span class="any-chip{mono}">{leading}<span>{{{{ props.opt.label ?? props.opt }}}}</span>'
            f'<button type="button" class="any-chip-x" tabindex="0" '
            f':aria-label="\'Remove {kind} \' + (props.opt.label ?? props.opt)" '
            # QSelect opens its menu on mousedown and re-renders the chips; keep mousedown off the control
            f'@mousedown.stop.prevent @touchstart.stop @click.stop="props.removeAtIndex(props.index)" '
            f'@keydown.enter.stop.prevent="props.removeAtIndex(props.index)">'
            f'{svg("x")}</button></span>')


class ControlPanel:
    def __init__(self, jump=None, has_unsaved=None, on_fixed=None):
        """jump(kind, system, name, field=""): open a test case or page in the Generator (the paused-run panel's
        links); has_unsaved(): are there edits in the Generator that are not on disk yet."""
        self.svc = services()
        self.jump, self.has_unsaved, self.on_fixed = jump, has_unsaved, on_fixed
        self.entered: dict[str, str] = {}  # login values typed for the next run; memory only
        cfg = self.svc.env.load()
        systems = sorted(set(self.svc.systems.systems()) | set(self.svc.catalog.systems_with_tests()))
        system = cfg["systemConfig"] if cfg["systemConfig"] in systems else (systems[0] if systems else None)

        self.systems = systems
        self.catalog = self.svc.catalog.load(system)
        self.run_id: str | None = None
        self.pinned = None
        self.log_pos = 0
        self.last_signature: tuple = ()
        self._projection = {}
        self.show_selected_only = True
        self.rows_per_page = dict(table_pages.DEFAULTS)  # replaced by this browser's saved choice once it connects
        self.tests_sort: tuple[str | None, bool] = (None, False)
        self.folder = ALL_FOLDERS  # the folder filter of the Tests table: only its tests can be run
        # Test IDs unchecked in the Tests table. Only tag-matched tests can be checked: the suite filters by tags
        # first and by test ID second, so an empty set keeps the old behaviour (run everything the tags match).
        self.limit_workers = False
        self.excluded: set[str] = set()
        self.planned_runs = 0
        self._busy: bool | None = None
        self._allure = self.svc.runs.allure_available()  # the Allure button only shows when the CLI exists

        self._build(cfg, system)
        ui.timer(0.1, self._load_rows_per_page, once=True)
        self.initial_controls = self._options()
        latest = next(iter(self.svc.runs.list()), None)
        if latest:
            self.view_run(latest.id)
        else:
            self._show_idle()
        # Pushed: a run that changes (result, step, console text, finish) ticks at once; the slow timer covers what
        # no event says (a remote runner going quiet)
        live(self.svc.bus, ["run"], self.tick, fallback=2.0, always=True)

    def _build(self, cfg: dict[str, str], system: str | None) -> None:
        with ui.element("div").classes("any-shell") as self.layout:
            with ui.element("aside").classes("any-sidebar").props('aria-label="Run setup"'):
                self._build_setup(cfg, system)
            with ui.element("main").classes("any-main"):
                with ui.element("div").classes("any-main-inner"):
                    self._build_tests()
                    self._build_run()
                    self._build_history()

    def _sync_compare(self) -> None:
        """Offer the system's other environments for a side-by-side run."""
        others = [e for e in self.svc.systems.environments(self.system_select.value) if e != self.env_select.value]
        keep = [e for e in (self.compare_select.value or []) if e in others]
        self.compare_select.set_options(others, value=keep)

    def _runner_options(self) -> dict[str, str]:
        options = {"": "This machine"}
        runners = self.svc.runners.list()
        for r in runners:
            options[r["name"]] = f"{r['name']} ({'online' if r['online'] else 'offline'})"
        for label in sorted({x for r in runners for x in r["labels"]}):
            online = sum(1 for r in runners if label in r["labels"] and r["online"])
            options[f"label:{label}"] = f"Any runner labelled {label} ({online} online)"
        return options

    def _sync_runners(self) -> None:
        options = self._runner_options()
        if options != self.runner_select.options:
            keep = self.runner_select.value if self.runner_select.value in options else ""
            self.runner_select.set_options(options, value=keep)
        self.runner_field.set_visibility(len(options) > 1)

    def _select(self, options, value, for_id: str, **kwargs) -> ui.select:
        return ui.select(options, value=value, **kwargs).props(
            f'outlined dense options-dense for="{for_id}" dropdown-icon="{icon("chevron-down")}" '
            f'popup-content-class="any-menu"').classes("w-full")

    def _build_setup(self, cfg: dict[str, str], system: str | None) -> None:
        with ui.element("div").classes("any-side-head"):
            text("h2", "Run setup", "any-title")
        with ui.element("div").classes("any-side-body"):
            with ui.element("section").classes("any-section"):
                eyebrow("Target")
                with ui.element("div").classes("any-grid2"):
                    with field("System", "sel-system"):
                        self.system_select = self._select(self.systems, system, "sel-system",
                                                          on_change=self.on_system_change)
                    envs = self.svc.systems.environments(system)
                    env = cfg["envConfig"] if cfg["envConfig"] in envs else (envs[0] if envs else None)
                    with field("Environment", "sel-env"):
                        self.env_select = self._select(envs, env, "sel-env",
                                                       on_change=lambda: (self.credentials.refresh(),
                                                                          self._sync_compare()))
                tags = self.catalog.tags_for(_split(cfg["runTags"]), system)
                with field("Tags", "sel-tags"):
                    self.tags_select = self._select(
                        sorted(set(self.catalog.all_tags()) | set(tags), key=str.casefold), tags, "sel-tags",
                        multiple=True, with_input=True, new_value_mode="add-unique", clearable=True,
                        on_change=self._on_tags_change,
                    ).classes("any-multi")
                    self.tags_select.add_slot("selected-item", _chip_slot("tag"))
                    self._sync_tags_placeholder()

            with ui.element("section").classes("any-section"):
                eyebrow("Execution")
                browsers = [b.lower() for b in _split(cfg["browsers"])] or ["chrome"]
                with field("Browsers", "sel-browsers"):
                    self.browsers_select = self._select(
                        BROWSERS + [b for b in browsers if b not in BROWSERS], browsers, "sel-browsers",
                        multiple=True, on_change=self._on_browsers_change,
                    ).classes("any-multi")
                    self.browsers_select.add_slot("selected-item", _chip_slot("browser"))
                    placeholder(self.browsers_select, "Select a browser")
                with field("Parallel workers", "num-workers", hint="pytest-xdist"):
                    with ui.element("div").classes("any-stepper"):
                        self.workers_minus = ui.button(icon=icon("minus"), color=None,
                                                       on_click=lambda: self._step(-1)) \
                            .props('flat unelevated aria-label="Fewer workers"').classes("any-step-btn")
                        self.workers = ui.number(value=1, min=WORKERS_MIN, max=WORKERS_MAX, precision=0,
                                                 on_change=self._on_workers_change) \
                            .props('outlined dense for="num-workers" inputmode="numeric"')
                        self.workers_plus = ui.button(icon=icon("plus"), color=None,
                                                      on_click=lambda: self._step(1)) \
                            .props('flat unelevated aria-label="More workers"').classes("any-step-btn")
                    self._on_workers_change()
                with field("Retry failed tests", "sel-retries", hint="a retry is traced"):
                    self.retries = self._select({0: "No retry", 1: "Once", 2: "Up to twice"},
                                                min(max(_int(cfg["retryFailed"], 0), 0), 2), "sel-retries")
                with field("Also run on", "sel-compare", hint="compare environments"):
                    self.compare_select = self._select([], [], "sel-compare", multiple=True, clearable=True) \
                        .props("use-chips")
                    placeholder(self.compare_select, "Another environment")
                self._sync_compare()
                self.runner_field = field("Run on", "sel-runner", hint="where the tests run")
                with self.runner_field:
                    self.runner_select = self._select(self._runner_options(), "", "sel-runner")
                self.runner_field.set_visibility(bool(self.svc.runners.names()))

                with field("Console log level", "sel-loglevel", hint="what the run prints"):
                    level = cfg["LOG_LEVEL"] if cfg["LOG_LEVEL"] in LEVELS else "INFO"
                    self.log_level = self._select(LOG_LEVEL_LABELS, level, "sel-loglevel")

                with ui.expansion("Browser & artifacts", icon=icon("sliders-horizontal")) \
                        .props(f'expand-icon="{icon("chevron-down")}" dense-toggle switch-toggle-side=false') \
                        .classes("w-full any-disclosure"):
                    with ui.element("div").classes("any-disclosure-body"):
                        self.headless = ui.switch("Headless", value=_truthy(cfg["headlessMode"]))
                        self.maximized = ui.switch("Maximized window", value=_truthy(cfg["browserConfigMaximized"]))
                        with field("Slow-mo (ms)", "num-slowmo"):
                            self.slowmo = ui.number(value=_int(cfg["slowmo"], 0), min=0, step=50, precision=0) \
                                .props('outlined dense for="num-slowmo"').classes("w-full")
                        waits = ["load", "domcontentloaded", "networkidle", "commit"]
                        with field("Page wait until", "sel-wait"):
                            self.wait_until = self._select(
                                waits, cfg["pageWaitUntil"] if cfg["pageWaitUntil"] in waits else "load", "sel-wait")
                        self.recording = ui.switch("Record video", value=_truthy(cfg["recording"]))
                        self.debug = ui.switch("Pause on failure", value=False) \
                            .props('data-testid="sw-debug"') \
                            .tooltip("When a step fails, keep the browser open and wait: fix the test case or the "
                                     "page, save, and resume in the same browser. One test at a time, on this "
                                     "machine. Not saved as a default.")
                        self.debug.on_value_change(self._on_debug_change)
                        self.pause_before = ui.input("Pause before steps", placeholder="all, or 3,5") \
                            .props('dense outlined data-testid="in-pause-before" '
                                   'aria-label="Pause before these steps (all, or numbers like 3,5)"') \
                            .classes("w-full") \
                            .tooltip("Walk a test step by step: wait before every step (all) or before the ones "
                                     "you name. Turns Pause on failure on.")
                        self.pause_before.on_value_change(self._on_pause_before_change)
                        self.tracing = ui.switch("Playwright trace", value=_truthy(cfg["tracing"]))
                        self.snapshots = ui.switch("Snapshots", value=_truthy(cfg["snapshots"]))
                        self.a11y = ui.switch("Accessibility scan", value=_truthy(cfg["a11yScan"])) \
                            .props('data-testid="sw-a11y"')
                        self.step_capture = ui.switch("Step pictures", value=_truthy(cfg["stepCapture"])) \
                            .props('data-testid="sw-steps"') \
                            .tooltip("Save the page after each step, to scrub through and compare with the last "
                                     "pass in a test's details")
                        self.heal = ui.switch("Self-heal locators", value=_truthy(cfg["selfHeal"])) \
                            .props('data-testid="sw-heal"') \
                            .tooltip("When a locator finds nothing, use the element that best matches it, and list "
                                     "the heal for review in History")

            with ui.element("section").classes("any-section"):
                eyebrow("Access")
                self.credentials()

        with ui.element("div").classes("any-side-foot"):
            ui.button("Save as defaults", icon=icon("save"), on_click=self.save_defaults, color=None) \
                .props("flat unelevated no-caps").classes("any-btn is-full")
            with ui.element("div").classes("any-env-path"):
                text("b", ".env")
                text("span", str(self.svc.env.env_path))

    @ui.refreshable_method
    def credentials(self) -> None:
        status = self.svc.credential_status(self.system_select.value, self.env_select.value, self._selected_ids())
        with ui.element("div").classes("any-cred"):
            with ui.element("div").classes("any-cred-tile"):
                ui.icon(icon("key-round")).props('aria-hidden="true"')
            with ui.element("div").classes("flex flex-col gap-1 min-w-0"):
                ui.label("Login credentials").classes("any-cred-title")
                if status is None:
                    ui.label("No login entry in systemData.json for this system/environment.") \
                        .classes("any-cred-line is-warn")
                elif not status:
                    ui.label("No credentials needed.").classes("any-cred-line")
                for item in status or []:
                    ok = item["set"]
                    with ui.element("div").classes("any-cred-key"):
                        ui.icon(icon("circle-check" if ok else "triangle-alert")) \
                            .classes("is-set" if ok else "is-missing").props('aria-hidden="true"')
                        text("code", item["key"])
                        if ok:
                            ui.label("set")
                        else:
                            is_pw = "pass" in item["key"].casefold() or "pwd" in item["key"].casefold()
                            ui.input(placeholder="not in .env - enter for this run only",
                                     password=is_pw, password_toggle_button=is_pw,
                                     value=self.entered.get(item["key"], ""),
                                     on_change=lambda e, k=item["key"]: self.entered.update({k: e.value or ""})) \
                                .props(f'dense outlined autocomplete="off" aria-label="{item["key"]}" '
                                       f'data-testid="cred-{item["key"]}"').classes("any-cred-input")
                if status and any(not c["set"] for c in status):
                    ui.label("Values typed here are used for this run only if the key is not in .env. "
                             "They are kept in memory, never saved.").classes("any-cred-line")
                    if self.svc.vault.configured():
                        problem = self.svc.vault.blocker()
                        ui.label(problem or f"Anything still missing is fetched from the secret store "
                                 f"({self.svc.vault.provider}) when you run.") \
                            .classes("any-cred-line" + (" is-warn" if problem else "")) \
                            .props('data-testid="vault-note"')

    def _build_tests(self) -> None:
        with ui.element("section").classes("any-card").props('aria-label="Tests"'):
            with ui.element("div").classes("any-card-head"):
                with ui.element("div").classes("any-head-left"):
                    text("h2", "Tests", "any-title")
                    with ui.element("span").classes("any-count-pill") \
                            .props('data-testid="tests-pill"') as self.count_pill:
                        self.pill_selected = text("b", "")
                        text("span", " of ")
                        self.pill_total = text("b", "")
                        text("span", " selected")
                with ui.element("div").classes("any-head-right"):
                    from webapp.ui.scope import compact
                    compact(self.layout)
                    from webapp.ui.operations import quick
                    workbench.action("Quick repeat", lambda: quick(self))
                    workbench.action("Presets", lambda: workbench.presets(self))
                    workbench.action("Readiness", self.readiness)
                    ui.switch("Selected only", value=True, on_change=lambda e: self._set_selected_only(e.value))
                    ui.element("div").classes("any-vdivider").props('aria-hidden="true"')
                    icon_button("rotate-cw", "Reload tests", lambda: self.reload_catalog())
            self.tests_view()
            with ui.element("div").classes("any-launch"):
                with ui.element("div").classes("any-formula").props('aria-live="polite" data-testid="run-formula"'):
                    self.f_tests = text("b", "")
                    self.f_tests_word = text("span", "")
                    text("span", "×", "op").props('aria-hidden="true"')
                    self.f_browsers = text("b", "")
                    self.f_browsers_word = text("span", "")
                    text("span", "=", "op").props('aria-hidden="true"')
                    with ui.element("span").classes("res"):
                        self.f_runs = text("b", "")
                        self.f_runs_word = text("span", "")
                with ui.element("div").classes("any-launch-right"):
                    self.run_helper = ui.label("Select at least one test and one browser").classes("any-helper")
                    ui.button("Plan", icon=icon("list-checks"), color=None,
                              on_click=lambda: open_plan(self.system_select.value, self.env_select.value,
                                                         self.view_run, run_settings=self.run_settings)) \
                        .props('flat unelevated no-caps data-testid="plan-open"').classes("any-btn is-38") \
                        .tooltip("Run what matters: the test cases worth running in the time you have")
                    with ui.button(on_click=self.start_run, color=None) \
                            .props('unelevated no-caps data-testid="run-button"') \
                            .classes("any-run") as self.run_button:
                        self.run_icon = ui.icon(icon("play-solid")).props('aria-hidden="true"')
                        self.run_label = ui.label("Run")
                        self.run_badge = ui.label("0").classes("any-run-badge").props('aria-hidden="true"')
        self._update_counts()

    @ui.refreshable_method
    def tests_view(self) -> None:
        choices = folder_choices(folder_of(t.file) for t in self._tag_matched())
        if self.folder not in choices:
            self.folder = ALL_FOLDERS  # the tags changed and that folder has none of their tests
        matched, chosen = self._selection()
        selected = {id(t) for t in matched}
        checked = {id(t) for t in chosen}
        if self.catalog.errors or any(t.duplicate for t in self.catalog.tests):
            with ui.element("div").classes("any-notes"):
                for err in self.catalog.errors:
                    ui.label(f"Could not read {err}").classes("any-err-line")
                dupes = sorted({t.test_id for t in self.catalog.tests if t.duplicate})
                if dupes:
                    ui.label(f"Duplicate test IDs: {', '.join(dupes)}").classes("any-warn-line")
        rows = []
        for i, t in enumerate(self.catalog.tests):
            if self.show_selected_only and id(t) not in selected:
                continue
            name, code = split_test_id(t.test_id)
            shown_tags = visible_tags(t.test_id, t.tags)
            rows.append({"key": i, "run": id(t) in checked, "match": id(t) in selected, "test_id": t.test_id,
                         "name": name, "code": code, "description": t.description, "tag_list": shown_tags,
                         "tags": ", ".join(shown_tags), "file": t.file, "steps": t.steps})
        all_on = bool(matched) and len(chosen) == len(matched)
        some_on = bool(chosen) and not all_on
        if choices:
            with ui.element("div").classes("any-folder-filter"):
                ui.label("Folder").classes("any-muted text-sm")
                ui.select(choices, value=self.folder, on_change=lambda e: self._set_folder(e.value)) \
                    .props('outlined dense options-dense aria-label="Folder filter" data-testid="folder-filter" '
                           f'dropdown-icon="{icon("chevron-down")}" popup-content-class="any-menu"').classes("w-64")
                ui.label("Only the tests of this folder are run.").classes("any-muted text-xs")
        with ui.element("div").classes("any-table-wrap").props('tabindex="0"'):
            per_page = self.rows_per_page["tests"]
            sort_by, descending = self.tests_sort
            # open on the page of the first ticked test, whatever page the list was on before it was rebuilt
            page = table_pages.first_marked_page(rows, "run", per_page, sort_by, descending)
            table = ui.table(rows=rows, row_key="key", columns=[
                {"name": "run", "label": "", "field": "run", "align": "center",
                 "headerClasses": "any-col-check", "classes": "any-col-check"},
                {"name": "test_id", "label": "Test case", "field": "test_id", "align": "left", "sortable": True},
                {"name": "tags", "label": "Tags", "field": "tags", "align": "left"},
                {"name": "file", "label": "File", "field": "file", "align": "left", "sortable": True},
                {"name": "steps", "label": "Steps", "field": "steps", "align": "right", "sortable": True},
            ], pagination={"rowsPerPage": per_page, "page": page, "sortBy": sort_by, "descending": descending},
                on_pagination_change=self._tests_paged).classes("w-full")
            styled_table(table, len(rows))
            table.add_slot("header-cell-run", f'''
                <q-th :props="props" class="any-col-check"><span class="any-check-hit">
                  <input type="checkbox" class="any-check" aria-label="Select all tests matching the tags"
                         title="Select all / none" {"" if matched else "disabled"}
                         :checked="{str(all_on).lower()}" :indeterminate.prop="{str(some_on).lower()}"
                         @change="() => $parent.$emit('toggle_all')">
                </span></q-th>''')
            table.add_slot("body-cell-run", '''
                <q-td :props="props" class="any-col-check"><span class="any-check-hit" @click.stop>
                  <input type="checkbox" class="any-check" :checked="props.value" :disabled="!props.row.match"
                         :title="props.row.match ? '' : 'Not matched by the selected tags or the folder'"
                         :aria-label="(props.value ? 'Selected: ' : 'Not selected: ') + props.row.test_id"
                         @change="() => $parent.$emit('toggle_test', props.row.test_id)">
                </span></q-td>''')
            table.on("toggle_test", lambda e: self._toggle_test(e.args))
            table.on("toggle_all", lambda _: self._toggle_all())
            table.add_slot("body-cell-test_id",
                           f'<q-td :props="props">{test_case_template("!props.row.run")}</q-td>')
            table.add_slot("body-cell-tags", '''
                <q-td :props="props"><div class="any-tags">
                  <span v-for="t in props.row.tag_list" :key="t" class="any-tag">{{ t }}</span>
                </div></q-td>''')
            table.add_slot("body-cell-file", f'''
                <q-td :props="props"><span class="any-file">{svg("braces")}{{{{ props.value }}}}</span></q-td>''')
            table.add_slot("body-cell-steps", f'''
                <q-td :props="props" class="any-num">
                  <button type="button" class="any-details-chip"
                          :aria-label="'Show the ' + props.value + ' steps of ' + props.row.test_id"
                          title="Show the steps of this test case"
                          @click.stop="() => $parent.$emit('show_steps', props.row)"
                  >{svg("list-checks")}{{{{ props.value }}}}</button>
                </q-td>''')
            table.classes("is-clickable")
            table.on("rowClick", lambda e: self._show_steps(e.args[1]))
            table.on("show_steps", lambda e: self._show_steps(e.args))
        self._update_counts()

    def _build_run(self) -> None:
        with ui.element("section").classes("any-card ap-current").props('aria-labelledby="current-run-title"'):
            with ui.element("div").classes("any-run-head"):
                with ui.element("div").classes("any-run-id"):
                    self.status_tile = ui.element("div").classes("any-tile tone-idle")
                    with self.status_tile:
                        self.status_icon = ui.icon(icon("circle-play")).props('aria-hidden="true"')
                    with ui.element("div").classes("min-w-0"):
                        text("h2", "Current run", "any-eyebrow").props('id="current-run-title"')
                        self.headline = ui.label("Idle").classes("any-headline").props('aria-live="polite"')
                        with ui.element("div").classes("any-meta") as self.meta:
                            with ui.element("span"):
                                text("span", "Run")
                                self.meta_id = text("span", "", "v")
                                icon_button("copy", "Copy run ID", self._copy_run_id, "is-24")
                            with ui.element("span"):
                                text("span", "Target")
                                self.meta_target = text("span", "", "v")
                            with ui.element("span"):
                                text("span", "Tags")
                                self.meta_tags = text("span", "", "v")
                with ui.element("div").classes("any-run-actions"):
                    from webapp.ui.operations import queue
                    self.pinned = ui.switch("Keep selected", value=False)
                    workbench.action("Work queue", lambda: queue(self))
                    self.pause_button = ui.button("Pause", icon=icon("pause"), color=None,
                                                  on_click=lambda: pause_run(self.run_id or "")) \
                        .props('flat unelevated no-caps data-testid="pause-run"').classes("any-btn is-38") \
                        .tooltip("Stop before the next step, look at or change things, then resume. "
                                 "Needs Pause on failure turned on when the run starts.")
                    self.cancel_button = ui.button("Cancel", icon=icon("square-solid"), color=None,
                                                   on_click=self.cancel_run) \
                        .props('unelevated no-caps data-testid="cancel-run"').classes("any-cancel")
                    self.clear_button = ui.button("Delete run…", icon=icon("trash-2"), color=None,
                                                  on_click=self.clear_runs) \
                        .props('flat unelevated no-caps data-testid="clear-runs"').classes("any-btn is-38 is-danger") \
                        .tooltip("Delete the logs and reports of this run, or of all finished runs")
                    self.summary_button = ui.button("Report", icon=icon("chart-column"), color=None,
                                                    on_click=self.open_summary) \
                        .props('flat unelevated no-caps data-testid="run-report"').classes("any-btn is-38")
                    self.report_button = ui.button("Allure", icon=icon("external-link"), color=None,
                                                   on_click=self.open_report) \
                        .props('flat unelevated no-caps data-testid="allure-report"').classes("any-btn is-38")
            self.progress_view(None)
            self.message_view("")
            self.debug_view(None)
            self.failure_view(None, [])
            with ui.element("div").classes("any-table-wrap").props('tabindex="0"'):
                self.results_table = ui.table(rows=[], row_key="nodeid",
                                              pagination={"rowsPerPage": self.rows_per_page["results"]},
                                              on_pagination_change=lambda e: self._remember_rows("results", e.value),
                                              columns=RESULT_COLUMNS).classes("w-full")
                styled_table(self.results_table, 0, wide=True)
                result_slots(self.results_table)
                self.results_table.on("rowClick", lambda e: self._open_details(e.args[1]))
                self.results_table.on("details", lambda e: self._open_details(e.args))
            with ui.element("div").classes("any-console").props('aria-label="Console output"'):
                with ui.element("div").classes("any-console-head"):
                    with ui.element("div").classes("any-console-title"):
                        ui.icon(icon("terminal")).props('aria-hidden="true"')
                        ui.label("Console output")
                        with ui.element("span").classes("any-live") as self.live_badge:
                            ui.element("span").classes("dot").props('aria-hidden="true"')
                            ui.label("live")
                    self.console_button = ui.button("Console log", icon=icon("file-text"), color=None,
                                                    on_click=self.open_console) \
                        .props('flat unelevated no-caps data-testid="console-log"').classes("any-con-btn")
                self.log_view = ConsoleView(max_lines=LOG_LINES_SHOWN)
        self._update_buttons(None)

    @ui.refreshable_method
    def progress_view(self, run: Run | None) -> None:
        with ui.element("div").classes("any-progress"):
            if not run:
                return
            counts = run.counts()
            results = list(run.results.values())
            done = sum(v for k, v in counts.items() if k != "running")
            total = max(run.expected, len(results))
            pending = max(total - len(results), 0)
            placeholder = "queued" if run.active else "not run"
            legend_counts = {**counts, placeholder: pending}
            finished = [r.duration for r in results if r.outcome != "running" and r.duration > 0]
            test_time = sum(r.duration for r in results if r.outcome != "running")
            with ui.element("div").classes("any-summary"):
                with ui.element("div").classes("any-legend"):
                    with ui.element("span"):
                        text("b", f"{done}/{total or '?'}")
                        text("span", "done")
                    for key, swatch, word in LEGEND:
                        n = legend_counts.get(key, 0)
                        if n or key in ("passed", "failed"):
                            with ui.element("span").props(f'title="{LEGEND_HELP[key]}"' if key in LEGEND_HELP else ""):
                                ui.element("span").classes(f"any-swatch sw-{swatch}").props('aria-hidden="true"')
                                text("b", str(n))
                                text("span", word)
                    if not counts:
                        ui.label("Starting..." if run.active else "No test results recorded.").classes("any-muted")
                with ui.element("span"):
                    text("span", "Test time ")
                    text("b", f"{test_time:.2f}")
                    text("span", " s")
            segments = [(r.test_id, r.outcome, r.duration) for r in results] + [("", placeholder, 0.0)] * pending
            if not segments:
                return
            avg = (sum(finished) / len(finished)) if finished else 10.0
            dense = len(segments) > DENSE_BAR_RUNS
            described = []
            with ui.element("div").classes("any-bar" + (" is-dense" if dense else "")) as bar:
                for test_id, outcome, seconds in segments:
                    name = split_test_id(test_id)[0] if test_id else ""
                    has_time = outcome not in ("running", "queued", "not run") and seconds > 0
                    label = fmt_seconds(seconds) if has_time else ("running…" if outcome == "running" else
                                                                  placeholder if not test_id else outcome)
                    weight = seconds if has_time else avg
                    seg_tone = tone(outcome) if outcome not in ("queued", "not run") else "idle"
                    tip = f"{test_id or placeholder}: {outcome}" + (f", {fmt_seconds(seconds)}" if has_time else "")
                    described.append(tip)
                    with ui.element("div").classes(f"any-seg seg-{seg_tone}") \
                            .style(f"flex: {max(weight, 0.01):.3f} 1 0").props(f'title="{tip}"'):
                        text("span", name, "n")
                        text("span", label, "d")
            bar.props(f'role="img" data-testid="duration-bar" aria-label="{"; ".join(described)}"')

    @ui.refreshable_method
    def message_view(self, message: str) -> None:
        if not message:
            return
        m = ALLURE_RE.match(message)
        title, body, path = (m.group("title"), m.group("body"), m.group("path")) if m else (message, "", None)
        with ui.element("div").classes("any-callout").props('role="status"'):
            ui.icon(icon("triangle-alert")).props('aria-hidden="true"')
            with ui.element("div").classes("any-callout-body"):
                ui.label(title).classes("any-callout-title")
                if body:
                    with ui.element("div").classes("any-callout-text"):
                        # `backticked` text and ENV_VAR names render as inline code
                        for i, part in enumerate(re.split(r"`([^`]+)`|\b([A-Z][A-Z0-9]*_[A-Z0-9_]+)\b", body)):
                            if part:
                                text("span" if i % 3 == 0 else "code", part)
                if path:
                    with ui.element("div").classes("any-callout-box"):
                        ui.label("Raw results").classes("any-eyebrow")
                        ui.label(path).classes("any-callout-path")
                        copy_button(path, "Copy raw results path", "is-28")

    @ui.refreshable_method
    def debug_view(self, run: Run | None) -> None:
        if run and run.paused:
            debug_banner(run, self.jump, self.has_unsaved, self.on_fixed)
        elif run:
            debug_note(run)

    @ui.refreshable_method
    def failure_view(self, run: Run | None, rows: list[dict]) -> None:
        if run:
            if not run.active and any(r["outcome"] in ("failed", "error") for r in rows):
                from webapp.ui.operations import repair
                workbench.action("Investigate failures", lambda: repair(self, run))
            failure_panel(run, rows, open_details=self._open_details, jump=self.jump,
                          show_in_log=self.log_view.find, turn_on_headless=self._turn_on_headless,
                          rerun=self._rerun_test)

    def _rerun_test(self, test_id: str, browser: str) -> None:
        """Re-run: just this test case again as a new run, shown here as soon as it starts."""
        again = rerun_test(self.run_id or "", test_id, browser)
        if again is not None:
            self.view_run(again.id)
            self.history.refresh()

    def _turn_on_headless(self) -> None:
        self.headless.value = True
        ui.notify("Headless is on for the next run. Click Run to try again.", type="positive")

    @ui.refreshable_method
    def history(self) -> None:
        runs = self.svc.runs.list()[:25]
        rows = [{
            "id": r.id, "status": r.status, "system": r.config.system, "env": r.config.env,
            "tags": ", ".join(r.config.tags), "browsers": ", ".join(r.config.browsers),
            "result": " ".join(f"{k}:{v}" for k, v in sorted(r.counts().items()))
            + (f" · debugged ({r.debug_pauses}x paused)" if r.debug_pauses else ""),
            "started": (r.started_at or r.created_at).replace("T", " "),
        } for r in runs]
        if not rows:
            ui.label("No runs yet.").classes("any-muted px-6 pb-5 text-sm")
            return
        with ui.element("div").classes("any-table-wrap").props('tabindex="0"'):
            table = ui.table(rows=rows, row_key="id", pagination={"rowsPerPage": self.rows_per_page["history"]},
                             on_pagination_change=lambda e: self._remember_rows("history", e.value), columns=[
                {"name": "started", "label": "Started", "field": "started", "align": "left", "sortable": True},
                {"name": "status", "label": "Status", "field": "status", "align": "left"},
                {"name": "system", "label": "System", "field": "system", "align": "left"},
                {"name": "env", "label": "Env", "field": "env", "align": "left"},
                {"name": "tags", "label": "Tags", "field": "tags", "align": "left"},
                {"name": "browsers", "label": "Browsers", "field": "browsers", "align": "left"},
                {"name": "result", "label": "Result", "field": "result", "align": "left"},
            ]).classes("w-full is-clickable")
            styled_table(table, len(rows))
            table.classes("is-clickable")
            table.add_slot("body-cell-started", '<q-td :props="props" class="any-num">{{ props.value }}</q-td>')
            table.add_slot("body-cell-status", f'<q-td :props="props">{status_pill_template()}</q-td>')
            table.add_slot("body-cell-result", '<q-td :props="props" class="any-num">{{ props.value }}</q-td>')
            table.on("rowClick", lambda e: self.view_run(e.args[1]["id"]))

    def _build_history(self) -> None:
        with ui.element("section").classes("any-card").props('aria-label="Run history"'):
            with ui.element("div").classes("any-history-head"):
                text("h2", "Run history", "any-title")
                ui.label("Click a run to view its results and log.").classes("any-muted")
            self.history()

    def _tag_matched(self) -> list:
        return self.catalog.select(self.tags_select.value or [])

    def _selection(self) -> tuple[list, list]:
        """(tests the tags and the folder filter match, those of them still checked in the Tests table)."""
        matched = [t for t in self._tag_matched() if in_folder(folder_of(t.file), self.folder)]
        return matched, [t for t in matched if t.test_id not in self.excluded]

    def _selected_ids(self) -> list[str]:
        """The checked tests, for the logins they need: none while the tab is still being built."""
        if not hasattr(self, "tags_select"):
            return []
        return [t.test_id for t in self._selection()[1]]

    def _set_folder(self, folder: str) -> None:
        self.folder = folder or ALL_FOLDERS
        self.tests_view.refresh()

    def _toggle_test(self, test_id: str) -> None:
        if test_id in self.excluded:
            self.excluded.discard(test_id)
        else:
            self.excluded.add(test_id)
        self.tests_view.refresh()

    def _toggle_all(self) -> None:
        matched, chosen = self._selection()
        ids = {t.test_id for t in matched}
        if len(chosen) == len(matched):
            self.excluded |= ids
        else:
            self.excluded -= ids
        self.tests_view.refresh()

    def _update_counts(self) -> None:
        if not hasattr(self, "f_tests"):
            return
        matched, chosen = self._selection()
        selected = len(chosen)
        browser_count = max(len(self.browsers_select.value or []), 1)
        self.planned_runs = selected * browser_count
        self.pill_selected.text = str(selected)
        self.pill_total.text = str(len(matched))  # the tests the selected tags match, not every test of the system
        self.count_pill.props(f'title="{len(matched)} of the {len(self.catalog.tests)} test cases in '
                              f'{self.catalog.system or "this system"} match the selected tags"')
        self.f_tests.text = str(selected)
        self.f_tests_word.text = " " + plural(selected, "test")
        self.f_browsers.text = str(browser_count)
        self.f_browsers_word.text = " " + plural(browser_count, "browser")
        self.f_runs.text = str(self.planned_runs)
        self.f_runs_word.text = " " + plural(self.planned_runs, "run")
        self.run_badge.text = str(self.planned_runs)
        self.credentials.refresh()  # the checked tests decide which logins are asked for
        if hasattr(self, "cancel_button"):  # the run card is built after the tests card
            self._update_buttons(self._run())

    def _on_tags_change(self) -> None:
        self._sync_tags_placeholder()
        self.tests_view.refresh()

    def _sync_tags_placeholder(self) -> None:
        # Quasar shows an input placeholder even next to chips; only show it while no tag is selected
        if self.tags_select.value:
            self.tags_select.props(remove="placeholder")
        else:
            self.tags_select.props('placeholder="Select tags"')

    def _on_browsers_change(self) -> None:
        self.tests_view.refresh()

    def _step(self, delta: int) -> None:
        current = int(self.workers.value or WORKERS_MIN)
        self.workers.value = min(max(current + delta, WORKERS_MIN), WORKERS_MAX)

    def _on_debug_change(self) -> None:
        if self.debug.value and int(self.workers.value or 1) > 1:
            self.workers.value = 1  # a paused test holds the run: one at a time
            ui.notify("Pause on failure runs one test at a time: Parallel workers set to 1.", type="info")
        if self.debug.value and self.headless.value:
            ui.notify("Headless is on: the browser will have no window to look at (you get a picture of the page "
                      "instead). Turn Headless off to see it.", type="info", timeout=6000)

    def _on_pause_before_change(self) -> None:
        if str(self.pause_before.value or "").strip() and not self.debug.value:
            self.debug.value = True

    def _on_workers_change(self) -> None:
        value = int(self.workers.value or WORKERS_MIN)
        self.workers_minus.set_enabled(value > WORKERS_MIN)
        self.workers_plus.set_enabled(value < WORKERS_MAX)

    def _show_steps(self, row: dict) -> None:
        open_test_steps(self.system_select.value, row)

    def _open_details(self, row: dict) -> None:
        run = self._run()
        if run:
            open_test_details(run, row)

    def _copy_run_id(self) -> None:
        if self.run_id:
            ui.clipboard.write(self.run_id)
            ui.notify("Copied", type="positive", timeout=1200)

    def _show_idle(self) -> None:
        tile_tone, tile_icon, headline = IDLE_LOOK
        self.status_tile.classes(replace=f"any-tile {tile_tone}")
        self.status_icon.name = icon(tile_icon)
        self.headline.text = headline
        self.meta.set_visibility(False)

    def on_system_change(self) -> None:
        self.excluded.clear()
        self.folder = ALL_FOLDERS
        envs = self.svc.systems.environments(self.system_select.value)
        self.env_select.set_options(envs, value=envs[0] if envs else None)
        self._sync_compare()
        self.reload_catalog(system_changed=True)
        self.credentials.refresh()

    def reload_catalog(self, system_changed: bool = False) -> None:
        self.catalog = self.svc.catalog.load(self.system_select.value)
        current = self.tags_select.value or []
        if system_changed:  # tags of the previous system (e.g. LEAP) don't carry over
            current = self.catalog.tags_for(current, self.system_select.value)
        self.tags_select.set_options(sorted(set(self.catalog.all_tags()) | set(current), key=str.casefold),
                                     value=current)
        self.tests_view.refresh()

    async def _load_rows_per_page(self) -> None:
        """Apply the rows per page this browser saved for the Control tables."""
        try:
            saved = await ui.run_javascript(
                f"try {{ return JSON.parse(localStorage.getItem({table_pages.STORAGE_KEY!r}) || '{{}}') }}"
                " catch (e) { return {} }", timeout=5)
        except Exception:  # noqa: BLE001 - the browser did not answer: keep the defaults
            return
        rows = table_pages.clean_rows(saved)
        if rows == self.rows_per_page:
            return
        self.rows_per_page = rows
        self.results_table.pagination = {**self.results_table.pagination, "rowsPerPage": rows["results"], "page": 1}
        self.tests_view.refresh()
        self.history.refresh()

    def _remember_rows(self, table: str, pagination: dict) -> bool:
        """Keep the rows per page picked in one of the tables, here and in the browser. True when it changed."""
        value = pagination.get("rowsPerPage") if isinstance(pagination, dict) else None
        if not isinstance(value, int) or value not in table_pages.ROWS_CHOICES or value == self.rows_per_page[table]:
            return False
        self.rows_per_page[table] = value
        ui.run_javascript(f"localStorage.setItem({table_pages.STORAGE_KEY!r}, "
                          f"{json.dumps(json.dumps(self.rows_per_page))})")
        return True

    def _tests_paged(self, e) -> None:
        pagination = e.value if isinstance(e.value, dict) else {}
        sort = (pagination.get("sortBy") or None, bool(pagination.get("descending")))
        resized = self._remember_rows("tests", pagination)
        if resized or sort != self.tests_sort:  # a new page size or order: go back to the first ticked test
            self.tests_sort = sort
            self.tests_view.refresh()

    def _set_selected_only(self, value: bool) -> None:
        self.show_selected_only = value
        self.tests_view.refresh()

    async def readiness(self):
        await workbench.check(self)

    def _options(self) -> dict[str, object]:
        return {
            "headlessMode": bool(self.headless.value),
            "browserConfigMaximized": bool(self.maximized.value),
            "slowmo": int(self.slowmo.value or 0),
            "pageWaitUntil": self.wait_until.value or "load",
            "recording": bool(self.recording.value),
            "tracing": bool(self.tracing.value),
            "snapshots": bool(self.snapshots.value),
            "a11yScan": bool(self.a11y.value),
            "stepCapture": bool(self.step_capture.value),
            "selfHeal": bool(self.heal.value),
            "retryFailed": int(self.retries.value or 0),
            "LOG_LEVEL": self.log_level.value or "INFO",
            "debugOnFailure": bool(self.debug.value),
            "debugPauseBefore": str(self.pause_before.value or "").strip() if self.debug.value else "",
        }

    def run_settings(self) -> dict[str, object]:
        """Browsers and options as on this tab now, for a run started from the Generator (pause options left out)."""
        options = {k: v for k, v in self._options().items() if k not in ("debugOnFailure", "debugPauseBefore")}
        typed = {k: v for k, v in self.entered.items() if v}  # login values typed on this tab: memory only
        return {"browsers": list(self.browsers_select.value or []), "options": options, "credentials": typed}

    async def start_run(self) -> None:
        system, env = self.system_select.value, self.env_select.value
        if not all(guard("run", "start run", system=system, env=e)
                   for e in dict.fromkeys([env, *(self.compare_select.value or [])])):
            return
        tags = self.tags_select.value or []
        browsers = self.browsers_select.value or ["chrome"]
        matched, selected = self._selection()
        if not selected:
            ui.notify("No test cases match the selected tags." if not matched else "No test cases are checked.",
                      type="warning")
            return
        # All checked -> no ID filter (same payload as before); a subset of what the tags match (unticked tests, or
        # one folder) -> run only those IDs
        test_ids = sorted({t.test_id for t in selected}) if len(selected) < len(self._tag_matched()) else []
        original = workbench.request(self)
        original_envs = list(self.compare_select.value or [])
        threshold = int(getattr(self.svc.settings, "run_confirm_threshold", 0) or 0)
        if threshold and len(selected) * len(browsers) >= threshold and not await confirm_big_run(
                tests=len(selected), browsers=len(browsers), system=system or "", env=env or "",
                groups=sorted({folder_of(t.file) or "(top level)" for t in selected}),
                runs_so_far=self.svc.runs.list()[:60], test_ids=[t.test_id for t in selected]):
            return
        test_ids_run = [t.test_id for t in selected]
        status = self.svc.credential_status(self.system_select.value, self.env_select.value, test_ids_run)
        if status is None:
            ui.notify("No login entry in systemData.json for this system/environment.", type="negative")
            return
        also = list(self.compare_select.value or [])
        for other in also:  # the same logins may differ per environment: check each one
            other_status = self.svc.credential_status(self.system_select.value, other, test_ids_run)
            if other_status is None:
                ui.notify(f"No login entry in systemData.json for {other}.", type="negative")
                return
            status = [*status, *(c for c in other_status if c["key"] not in {x["key"] for x in status})]
        typed, missing, vault_errors = await nrun.io_bound(
            self.svc.prepare_credentials, self.system_select.value, [self.env_select.value, *also], self.entered,
            not (self.runner_select.value or ""),  # a remote runner uses its own secret store
            test_ids_run)
        if workbench.request(self) != original or list(self.compare_select.value or []) != original_envs:
            ui.notify("Selection changed during setup. Review and start again.", type="warning")
            return
        for key, why in vault_errors.items():
            ui.notify(f"{key} could not be fetched from the secret store: {why}", type="warning", timeout=8000)
        if missing:
            ui.notify(f"Missing credentials: {', '.join(missing)} - add them to .env, type them in "
                      "Login credentials or put them in the secret store; login steps may fail.",
                      type="warning", timeout=8000)
        config = RunConfig(system=self.system_select.value or "", env=self.env_select.value or "",
                           tags=list(tags), browsers=list(browsers),
                           workers=int(self.workers.value or 1), options=self._options(), test_ids=test_ids,
                           runner=self.runner_select.value or "")
        if self.limit_workers and not config.runner:
            from webapp.services.capacity import capacity
            _, _, _, allowed = capacity(self.svc.settings.workspace, config)
            if not allowed:
                ui.notify("Capacity unavailable. Wait or switch off the limit in Readiness.", type="warning")
                return
            config.workers = allowed
        try:
            runs = self.svc.runs.start_compared(config, also, expected=len(selected) * len(browsers),
                                                credentials=typed)
        except (ValueError, RuntimeError) as e:
            runs = getattr(e, "accepted_runs", [])
            if not runs:
                ui.notify(str(e), type="negative")
                return
            with workbench.window("Partial comparison").body:
                ui.label(str(e))
                ui.label("Started · " + ", ".join(f"{r.config.env} ({r.id})" for r in runs))
                ui.label("Not started · " + ", ".join(e.pending_envs))
                ui.label("Select only the remaining environments before retrying.")
        run = runs[0]
        for started in runs:
            audit("run.start", started.id, system=config.system, env=started.config.env, tags=config.tags,
                  **({"entered_credentials": sorted(typed)} if typed else {}),
                  **({"compare_with": run.id} if started is not run else {}))
        if len(runs) > 1:
            ui.notify(f"Started {len(runs)} runs to compare: " + ", ".join(r.config.env for r in runs)
                      + ". Open Compare in History when they finish.", type="info", timeout=6000)
        position = self.svc.runs.queue_position(run.id)
        if config.runner:
            names = [r["name"] for r in self.svc.runners.list() if self.svc.runners.accepts(config.runner, r["name"])]
            online = any(self.svc.runners.online(n) for n in names)
            target = config.runner.replace("label:", "a runner labelled ") if config.runner.startswith("label:") \
                else f"runner {config.runner}"
            ui.notify(f"Run {run.id} sent to {target}" + ("" if online else
                      " (offline: it waits until a runner connects)"), type="info" if online else "warning")
        else:
            ui.notify(f"Run {run.id} queued (#{position}); it starts when a slot is free" if position
                      else f"Run {run.id} started", type="info" if position else "positive")
        self.view_run(run.id)
        self.history.refresh()

    def cancel_run(self) -> None:
        cancel_run(self.run_id or "")

    async def clear_runs(self) -> None:
        """Clear this run's logs and reports, or every finished run's, and leave the card empty for the next run."""
        deleted = await clear_runs(self._run())
        if not deleted:
            return
        if self.run_id in deleted or self._run() is None:
            self._clear_view()
        self.history.refresh()

    def runs_cleared(self) -> None:
        """After Clear all: empty the card of a run that is gone and show the run that was kept, if any."""
        if self._run() is None:
            self._clear_view()
            kept = next(iter(self.svc.runs.list()), None)  # only a run in progress or waiting survives
            if kept:
                self.view_run(kept.id)
        self.history.refresh()

    def _clear_view(self) -> None:
        self._projection.clear()
        self.run_id = None
        self.log_pos = 0
        self.last_signature = ()
        self.log_view.clear()
        self.log_view.set_active(False)
        self.progress_view.refresh(None)
        self.message_view.refresh("")
        self.debug_view.refresh(None)
        self.failure_view.refresh(None, [])
        self.results_table.rows = []
        styled_table(self.results_table, 0, wide=True)
        self.results_table.update()
        self._show_idle()
        self._update_buttons(None)

    def save_defaults(self) -> None:
        if not guard("settings", "save defaults"):
            return
        values = {
            "systemConfig": self.system_select.value or "",
            "envConfig": self.env_select.value or "",
            "runTags": self.tags_select.value or [],
            "browsers": self.browsers_select.value or ["chrome"],
            **self._options(),
        }
        for key in ("debugOnFailure", "debugPauseBefore"):  # never defaults: a scheduled run would wait for nobody
            values.pop(key, None)
        try:
            self.svc.env.save(values)
        except (ValueError, OSError) as e:
            ui.notify(f"Could not save .env: {e}", type="negative")
            return
        audit("config.save", ", ".join(sorted(values)))
        ui.notify("Saved as defaults in .env", type="positive")

    def open_summary(self) -> None:
        run = self._run()
        if run and not run.active and self.svc.runs.write_summary(run):
            ui.navigate.to(f"/runs/{run.id}/report.html", new_tab=True)

    def open_report(self) -> None:
        run = self._run()
        if run and run.report_status == "ready":
            ui.navigate.to(f"/runs/{run.id}/allure-report/index.html", new_tab=True)
        elif run:
            ui.notify(run.report_message or f"Report is {run.report_status or 'not ready'}.",
                      type="warning", timeout=10000, multi_line=True)

    def open_console(self) -> None:
        if self.run_id:
            ui.navigate.to(f"/runs/{self.run_id}/console.log", new_tab=True)

    def _run(self) -> Run | None:
        return self.svc.runs.get(self.run_id) if self.run_id else None

    def view_run(self, run_id: str) -> None:
        self._projection.clear()
        self.run_id = run_id
        self.log_pos = 0
        self.last_signature = ()
        self.log_view.clear()
        self.tick()

    def _follow_new_run(self) -> None:
        """A run started elsewhere takes over the card once the run on it is over."""
        current = self._run()
        if current is not None and (current.active or self.pinned.value):
            return
        newest = next((r for r in self.svc.runs.list() if r.active and not r.trigger), None)
        if newest is not None and newest.id != self.run_id:
            self.view_run(newest.id)

    def tick(self) -> None:
        self._follow_new_run()
        self._sync_runners()
        run = self._run()
        self._update_buttons(run)
        if not run:
            return
        first_look = self.log_pos == 0
        lines, self.log_pos = run.log_since(self.log_pos)
        if lines:
            self.log_view.push(shown_lines(lines, run.log_offset if first_look else 0))

        counts = run.counts()
        signature = (run.status, run.report_status, len(run.results), tuple(sorted(counts.items())),
                     tuple(r.step for r in list(run.results.values())),
                     (run.paused or {}).get("seq"), (run.paused or {}).get("notice"), (run.paused or {}).get("info"),
                     run.debug_pauses)
        if signature == self.last_signature:
            return
        was_active = bool(self.last_signature) and self.last_signature[0] in ACTIVE
        self.last_signature = signature

        tile_tone, tile_icon, headline = RUN_LOOK.get(run.status, IDLE_LOOK)
        if run.paused:
            tile_tone, tile_icon, headline = "tone-fail", "triangle-alert", "Paused: waiting for you"
        self.status_tile.classes(replace=f"any-tile {tile_tone}")
        self.status_icon.name = icon(tile_icon)
        self.headline.text = headline
        self.meta.set_visibility(True)
        self.meta_id.text = run.id
        self.meta_target.text = f"{run.config.system} / {run.config.env}" + (
            f" on {run.claimed_by or run.config.runner}" if run.config.runner else "")
        self.meta_tags.text = ", ".join(run.config.tags)
        self.log_view.set_active(run.active)
        self.progress_view.refresh(run)
        report_problem = run.report_message if run.report_status == "failed" else ""
        self.message_view.refresh(run.error or report_problem)
        self.debug_view.refresh(run)
        if run.active and len(run.results) >= 100:
            rows = result_rows(run, self._projection)
        else:
            self._projection.clear()
            rows = result_rows(run)
        self.failure_view.refresh(run, rows)
        self.results_table.rows = rows
        styled_table(self.results_table, len(rows), wide=True)
        self.results_table.update()
        if was_active and not run.active:
            self.history.refresh()
            ui.notify(f"Run {run.id} finished: {run.status}",
                      type="positive" if run.status == "passed" else "warning")

    def _update_buttons(self, run: Run | None) -> None:
        busy = any(r.active for r in self.svc.runs.list())
        # While a run is in progress, Run adds the new one to the queue
        self.run_button.set_enabled(self.planned_runs > 0)
        self.run_helper.set_visibility(self.planned_runs == 0)
        if busy != self._busy:
            self._busy = busy
            self.run_icon.name = icon("list-plus" if busy else "play-solid")
            self.run_label.text = "Queue" if busy else "Run"
        self.cancel_button.set_visibility(bool(run and run.active))
        self.pause_button.set_visibility(bool(run and run.status == "running" and not run.paused))
        self.live_badge.set_visibility(bool(run and run.active))
        self.clear_button.set_visibility(not (run and run.active) and any(not r.active for r in self.svc.runs.list()))
        self.summary_button.set_enabled(bool(run and not run.active))
        self.report_button.set_enabled(bool(run and run.report_status == "ready"))
        self.report_button.set_visibility(self._allure or bool(run and run.report_status == "ready"))
        self.console_button.set_enabled(bool(run))
