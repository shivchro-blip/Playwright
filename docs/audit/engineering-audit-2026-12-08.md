# Engineering audit: run-settings consistency, concurrent writes, secret files

Date: 2026-12-08. Scope: the whole repository except `workspace/` (project test data, excluded on request) and the
generated `AutomationLite/` folder (rebuilt from the audited code by `tools/build_lite.py`).

Starting point: PR #101 fixed one broken implementation (a run started from the Generator ignored the settings on
the Control tab and used `.env` instead). This audit looked for the same root cause, and for unrelated defects,
everywhere else.

## Method

- **Every way a run starts**, traced end to end: Control Run, Control Plan, Generator Run / Debug / From step,
  History Re-run, failure-panel Re-run, journeys, monitors, schedules, change impact, automations, deploys, the
  REST API (`/runs`, `/plans/run`, `/runs/{id}/rerun`, ...), the remote-runner protocol and `webapp.cli_run`.
- **Every endpoint** of `webapp/api.py` and `webapp/runner_api.py`: authentication dependency, role check, and for
  scoped roles the `authorize()` call with the system and environment acted on.
- **Static analysis** over all 188 Python source files of `webapp/`, `utils/`, `pages/`, `tools/` (37,000 lines):
  ruff with the CI rules (E, F, W) plus bugbear (B), bandit-style security rules (S) and async rules (ASYNC);
  every finding triaged by reading the code.
- **Patterns searched repository-wide** once a defect was found: other writers of shared files, other files that
  hold secrets, other places that read `.env` while a page holds newer settings.
- **Dependencies:** `pip-audit -r requirements-lock.txt`.
- **Tests:** the full unit and end-to-end suites on `main` (baseline) and on this change.

Not in this repository, so not audited: databases or Supabase (the only database is the local SQLite results index,
queried with bound parameters), mobile apps, cloud infrastructure.

## Findings fixed

| ID | Severity | Where | Root cause and impact | Fix | Verification |
|---|---|---|---|---|---|
| RUN-01 | P1 | `webapp/ui/plan_dialog.py` `open_plan`; `webapp/state.py` `start_tests` | Same defect as PR #101: **Plan > Run** on the Control tab started the run with the saved defaults, not the browsers and options the tab showed. A planned run could fail where the tab's own Run passed. | Plan passes the Control tab's `run_settings()` (browsers, options, typed logins) to `start_tests`. | unit `test_a_planned_run_takes_the_control_tab_options_and_typed_logins`; e2e `test_plan_a_run_in_a_budget_and_run_it` (Slow-mo set on the tab reaches `run.json`) |
| RUN-02 | P1 | `webapp/ui/generator.py` `TestEditor._start_run`; `webapp/ui/control.py` `run_settings`; `webapp/state.py` `launch` | Login values typed in **Login credentials** on the Control tab (for this session only) never reached runs started from the Generator or from Plan: their sign-in failed, or used other values, while the same test passed from Control. | `run_settings()` includes the typed values (memory only); `launch(typed_credentials=...)` hands them to `prepare_credentials`, where `.env` still wins. | unit `test_what_the_caller_passes_wins_over_the_saved_defaults_and_typed_logins_reach_the_run` |
| RUN-03 | P2 | `webapp/state.py` `Services.launch` | `launch()` copied only the *Browser* and *Artifacts* groups of `.env`. **Retry failed tests** and **Console log level** saved as defaults were silently dropped for journeys, monitors, change impact, automations, deploys and the plans API (retries are a pytest flag, not a variable the suite reads from `.env`). | `SAVED_RUN_OPTIONS` names every option "Save as defaults" writes; `saved_run_options()` corrects or leaves out a hand-edited value the run would refuse (`LOG_LEVEL=info`), so it can never stop a run from starting. | unit `test_a_run_without_the_control_tab_keeps_the_saved_retries_and_log_level`, `test_a_hand_edited_saved_value_never_stops_a_run_from_starting` |
| RUN-04 | P2 | `webapp/services/run_manager.py` `RunManager.rerun` | **History > Re-run** (and the API re-run) dropped the remote runner: a run made on a lab machine was repeated on the app's own machine, against other network access and browsers. `rerun_test` kept it: inconsistent. | `runner=cfg.runner` kept. | unit `test_a_rerun_stays_on_the_runner_of_the_run_it_repeats` |
| RUN-05 | P1 | `webapp/api.py` `rerun` | `POST /api/v1/runs` refuses *Pause on failure* (a script would wait for nobody), but `POST /runs/{id}/rerun` of a run that had it brought it back: a pipeline re-run paused on its first failure and held the run slot up to 30 minutes. | `rerun(run_id, without_pause=True)` from the API; a person's Re-run in the app is unchanged. | unit `test_an_api_rerun_of_a_run_that_paused_on_failure_does_not_pause` (real router), `test_a_scripted_rerun_drops_the_pause_options_a_person_keeps_them` |
| RUN-06 | P3 | `webapp/cli_run.py` | The help says command-line runs start with the saved defaults, but a saved **Retry failed tests** was ignored. | `--retries N`, default `retryFailed` from `.env`. | unit `test_command_line_retries_default_to_the_saved_choice`; `docs/help/web/ci.md` |
| RUN-07 | P3 | `docs/help/web/control-tab.md`, `generator-tab.md`, `history-and-reports.md` | After PR #101 two help pages still said Generator runs use "your saved browser options". | Help pages describe what each entry point uses now. | read |
| DATA-01 | P1 | `webapp/services/json_files.py` `write_json` | The editors' optimistic-concurrency check ("changed on disk since you opened it") was not atomic with the write: two saves made from the same version at the same moment (two people, UI plus API worker thread) **both passed the check; the second silently undid the first**. All writers also shared one `<name>.tmp`, so one could move the other's half-written file into place or fail with `FileNotFoundError`. | `path_lock()` (one lock per file) around check and write; `atomic_write_text()` with a temporary file of its own. | unit `test_two_saves_from_the_same_version_do_not_both_win` (**2 winners on `main`**, 1 now); `test_atomic_writes_of_one_file_never_leave_a_mixed_or_temporary_file` |
| DATA-02 | P2 | `webapp/services/heals.py` (locator profiles at the end of every run, heal decisions), `webapp/services/recorder.py` | Unlocked read-modify-write of `Data/locatorProfiles/<system>.json` and `Data/heals.json`: runs finishing together (or a recording) dropped each other's profiles; two decisions at once lost one. | Same per-file lock and atomic write. | covered by DATA-01 tests (same primitive); unit suite |
| DATA-03 | P2 | `webapp/services/private_files.py` `write_private` | Shared `<name>.tmp`, deleted before each write: two writers (users, `.env` saves) could delete or move each other's temporary file. | Temporary file of its own, still created `0600` with `O_EXCL`. | unit `test_private_files_written_at_once_stay_private_and_whole` (**fails on `main`**) |
| DATA-04 | P3 | `webapp/services/monitors.py` state, `utils/quarantine.py`, `RunManager.debug_command` | Same shared temporary name: two quick clicks on a paused run's buttons could fail the second with `FileNotFoundError`. | `atomic_write_text` / own temporary name. | unit suite; e2e debug-pause tests |
| SEC-06 | P2 | `utils/checkpoints.py` `save_checkpoint` | Saved browser states (the tested site's **session cookies**) were written with the default mode and made `0600` afterwards: another account on the machine could read them in that window. The rest of the app's secret files are created private (security audit M2). | Created `0600` with `O_EXCL`. | unit `test_the_state_file_is_created_readable_by_this_account_only` (**fails on `main`**) |
| SEC-07 | P2 | `webapp/control/tenants.py` `set_token` | Same window for the control plane's tenant **service tokens** (`secrets.env`). | `write_private(..., 0o600)`. | unit `test_service_tokens_are_created_private_not_made_private_afterwards` |

## Checked and sound (no change)

- **API authorization:** the router requires a signed-in user or token (`require("view")`); every write or run
  endpoint has its own permission; every `scoped=True` endpoint (13) calls `authorize()` for the system and every
  environment it acts on (`/runs` checks each `also_envs`, `/impact/run` each system). Viewer is the lowest role,
  so reading is open to every account by design (no per-user records, no IDOR surface).
- **Path traversal:** workspace paths go through `safe_path()` (name pattern, no `..`, resolved under the base).
- **Command injection:** no `shell=True`, `os.system` or `os.popen`; git refs for change impact are validated and
  cannot start with `-`; the secret-store command is an argument list.
- **XSS:** the HTML report escapes every value (`_e`).
- **XML:** workbook import refuses any DTD before parsing.
- **SQL:** the results index uses bound parameters; only constant column lists are interpolated.
- **Dependencies:** `pip-audit -r requirements-lock.txt`: no known vulnerabilities.
- **Static-analysis findings left as they are:** B023 closures in `tests/dynamic_test_suite.py` and
  `ai_assist.py` run inside the loop iteration (no late binding); B008 is FastAPI's `Depends`; S105 "passwords"
  are token prefixes; blocking file reads in the engine's async code (ASYNC230/240) run in a one-test-per-process
  engine where they cost microseconds.

## Remaining risks and conditions

| ID | Severity | What | What is needed |
|---|---|---|---|
| OPS-01 | Medium | PR #101's `pull_request` CI never started on its own (CI was dispatched by hand on the same commit). Branch protection could not be read with this token (HTTP 403), so it is unknown whether red or missing checks block a merge (previous audit PROC-01). | A repository admin: require Lint, the three Tests jobs and Dependency audit on `main`. |
| PERF-01 | Info | No load test was run, so no claim is made about 100 or 1,000 users. The app is one NiceGUI process; runs are subprocesses limited by `max_concurrent` with a queue of 20. | A load test against a staging install if many people will share one app. |
| ENG-15 | Low | Run IDs are the second plus 4 hex characters; a clash (1 in 65,536 for two runs in the same second) would end in an unhandled `FileExistsError`. | Accepted; not seen in practice. |
| TEST-01 | Low | `tests/e2e/test_impact.py` failed once in the full parallel e2e run on this change (the Screens drop-down option did not appear within 30 s, line 80). No impact code or test changed; it then passed 3 of 3 times alone and 2 of 2 in a parallel batch, and passed in the `main` baseline. Cause not established, so left unchanged. | Watch CI; capture a trace if it recurs. |
| WS-01 | Info | Earlier audit items about the committed project workspace (DATA-01..03 of 2026-11-29) were out of scope. | — |

## Verdict

**CONDITIONALLY READY.** No known critical or high defect remains in the audited code; the condition is OPS-01
(enforced CI on `main`). Evidence: the test results in the pull request of this change.
