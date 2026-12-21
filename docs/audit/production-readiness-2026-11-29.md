# Production-readiness audit — AutoPlay framework, web app and project workspace

Audited: `main` @ `2316995` (merge of #77), 29 Nov 2026. Scope: test engine (`tests/dynamic_test_suite.py`,
`utils/`), web app (`webapp/`: auth, REST and runner APIs, artifacts, subprocesses, integrations), data (workspace
JSON, autoGen rules, system data, common actions), tools, CI, dependencies. Method: static analysis (ruff security
and bug families, pip-audit), code reading of every entry point named below, reproduction of each suspected defect
(unit harness or real runs against the local SMOKE site), CI history, timing probes. Every fix below has a test that
fails on `main` and passes after the fix.

## Verdict

**Not production-ready as merged; ready once this change set is merged with green CI and the three data gaps are
closed.**

| Gate | Status |
|---|---|
| CI green on `main` | **Fails today** (3 e2e tests, every OS, since at least run #171). Fixed here: 2 product defects (focus return, lost "End the test") and 2 test races. |
| No known crash, hang or silent-wrong-result paths in the engine | 9 found, 9 fixed (below). |
| Security: no exploitable path for a signed-in non-admin | 1 medium (checkpoint cookies on Windows/macOS) fixed; guard-rail and cookie hardening done. |
| Repo workspace runnable from a clean checkout | **No**: the project's common actions, system data and one autoGen rule are not committed (DATA-01..03). Needs your real files. |
| Process | PRs #75–#77 merged on red checks. Turn on branch protection with required checks. |

## Findings

Severity: Critical = blocks release; High = wrong results or whole-suite outage; Medium = a feature broken or a
realistic security/a11y gap; Low = hardening, edge cases, hygiene.

### Fixed in this change set

| ID | Sev | Area | Defect and evidence (on `main`) | Root cause | Fix | Regression test |
|---|---|---|---|---|---|---|
| CI-01 | Critical | CI / Control / Generator / debugging | `main` red: 3 e2e tests fail on ubuntu 3.12, 3.14 and windows 3.14 (run 46071025211: "3 failed, 154 passed"); same 3 fail locally on `main` and on `de0e69e` (before #77). | (a) A11Y-01 below; (b) `test_steps_v2` reopened the More menu while the editor was still redrawing from the last format switch; (c) `test_debug_tools` measured the "fix" picture before it loaded and while the dialog was still growing in, so the click missed — and behind that, ENG-14. | (a), ENG-14: product fixes; (b)(c) tests wait for the redraw notice / a loaded, settled picture. | the 3 tests themselves |
| ENG-14 | Medium | Debugging (pause on failure) | "End the test" clicked while a paused test is resuming (e.g. right after "add the field and go on") is lost: the next pause deletes it on start, or ignores it as a command for an earlier pause; the run then waits the full pause timeout (30 min) with the browser open. Reproduced: run stayed "Running" 120 s after the click. | Commands are bound to one pause number; nothing kept an abort across pauses. | The app sends the test id with each command and keeps the last pause, so "End the test" is delivered even in the moment the test runs between pauses; an abort for an earlier pause of the same test ends its next pause (a stale retry/skip, or another test's abort, is still ignored). | `test_end_the_test_sent_while_the_test_went_on…`, `test_an_abort_waiting_when_the_pause_starts…` (both time out on `main`), `test_an_abort_for_another_test…`, `test_end_the_test_right_after_a_resume…`, e2e `test_add_a_field_from_the_live_page…` |
| A11Y-01 | Medium | Control, History | After closing a test's failure details with Esc, keyboard focus falls to `<body>` (debug probe: chip node replaced while the dialog is open; `activeElement` = BODY). WCAG 2.4.3. | The results table redraws its rows while the dialog is open, so the dialog's focus return targets a detached node. | On hide, if focus is lost, focus the same test's Details chip (`webapp/ui/test_details.py`). | `test_failure_details_open_from_the_keyboard_and_focus_comes_back` |
| UI-01 | Medium | Debugging (fix on the live page) | A slow "Suggest fixes" answer replaces a newer pick: the picked element and its "Use this" button appear, then vanish when the suggestions arrive (sampled: button present at 0 ms, gone at 200 ms, never back). `test_fix_the_locator_on_the_live_page…` fails alone on `main` this way (passes only when the suggestions happen to come first). | Check, suggest and pick all write the same results area; whichever finishes last wins. | Each request is numbered; only the newest one's answer is shown. | `test_fix_the_locator_on_the_live_page_then_run_again_and_mark_the_run` |
| A11Y-02 | Low | Web app | "Skip to main content" moved focus only after a round trip to the server (click → server → script), so it lagged under load and did nothing while the connection was down. | Handler on the server. | The link moves focus in the browser. | `test_failure_details_open_from_the_keyboard_and_focus_comes_back` (its skip-link step) |
| ENG-12 | High | Engine | One test file that is not valid JSON stops the whole run at collection (`ERROR collecting tests/dynamic_test_suite.py … JSONDecodeError`; zero tests run). Any workspace file saved with a BOM (some Windows editors) does the same — `systemData.json`, a test file — or breaks later: a page file at run time, `commonActions.json` (all its actions "not found"), login steps, API endpoints. The web app opens all of them fine. | No per-file error handling; the runner read workspace JSON as `utf-8` in 11 places, the web app as `utf-8-sig`. | `read_test_cases()`: per-file errors, each bad file becomes one failing test `test_unreadable_test_file[<file>#n]` with the reason, the rest run; every workspace read in the runner is `utf-8-sig` (identical for files without a BOM). | e2e `test_a_broken_test_file_fails_on_its_own…`, `test_files_saved_with_a_byte_order_mark_run` (both fail on `main`); unit `test_engine_robustness` (5) |
| ENG-13 | High | Engine | A test case without `testCaseID` in **any** system's files crashes every run at import (`KeyError` building reusable-test map / pytest ids). | IDs indexed unconditionally. | Left out with a reported problem. | same e2e test (`NoId.json`), unit tests |
| ENG-09 | High | API steps | `API_REQUEST` with `"url": "DICT.x"` always fails ("URL is invalid or empty"); body values `"DICT.x"` are silently sent as `null`. | Lookup kept the `DICT.` prefix (every other path strips it). | Strip the prefix; a body key never saved fails the step instead of sending null. | `test_dict_values_in_the_body…`, `test_a_dict_url…`, `…never_saved_fails…` |
| ENG-08 | Medium | API steps | `requests.get/post` without a timeout: a hung endpoint hangs the run until it is cancelled. | No timeout. | 120 s default, `"timeout"` per endpoint. | `test_requests_have_a_timeout` |
| ENG-01 | Medium | Engine | `"loop": "DICT.count"` on a common action: `TypeError: 'str' object cannot be interpreted as an integer` (`dynamic_test_suite.py:615`); a saved value is always text (`saveCount` stores `str(count)`). The field-level loop already did `int()`. | No conversion. | `steps_v2.loop_count()`: whole numbers as text accepted, clear message otherwise. | e2e `test_loop_from_a_saved_value…`; unit (12) |
| ENG-05 | Medium | Engine | A test case without `"module"` (or `"system"`) fails at start with `KeyError: 'module'`, although the `test_case` fixture falls back to the run's system; Basic-auth credentials ignored the run's system/env for such cases. | Hard indexing; fixtures disagreed. | Same fallback everywhere. | e2e `TC-ENGINE-NOMODULE` |
| ENG-02 | Low | Engine | `"override": "S|f|a|b"` (e.g. `DICT.first|DICT.last`) → "too many values to unpack"; malformed override → cryptic error; a step without `formData` → `KeyError`. | `split('|')` unpacked into 3. | `steps_v2.parse_override()`: value = everything after the 2nd `|` (then the fill's own `a|b` rules apply), clear error. | e2e (`left|DICT.times` fills "left 2"); unit (6) |
| ENG-11 | Low | Engine | `CUSTOMFIELD_SAVEFIELD` with a regex using `|` (alternation) or with no regex part crashes. | `split('|')` into exactly 3. | `split('|', 2)`, regex optional. | `test_savefield_*` |
| ENG-10 | Low | Engine | Save with a regex that matches nothing logged "saving raw value" but saved nothing (the later DICT use failed far away). | Misleading log. | Warning that nothing was saved (behaviour unchanged). | — (log text only) |
| ENG-06 | Medium | Engine (perf, secrets) | Context log: 4.2 ms per DICT get/set and growing (whole file re-read and rewritten + `inspect.stack()`), auth tokens written in plain text to `logs/context_log_*.json`, one non-JSON value corrupts the log for the rest of the test, and `caller` always said `set`/`get`. | Read-modify-write per entry; stack walk reading source; no masking. | In-memory log, serialise then write, `default=str`, token/password/secret-like keys masked, real caller: **0.57 ms/op**. Values used by tests are unchanged. | `test_tokens_and_passwords…`, `test_a_value_json_cannot_hold…`, `test_the_log_names_the_code…` |
| SEC-01 | Medium | Web app | Saved browser states (session cookies of the tested sites) under `/runs/<run>/checkpoints/` are meant never to be served; the guard was `"/checkpoints/" in path`, which `Checkpoints`, `\checkpoints\`, `checkpoints.`, `checkpoints%20`, `checkpoints::$INDEX_ALLOCATION` or `CHECKP~1` bypass on Windows/macOS (case-insensitive FS) — any signed-in viewer could download them. | String match on the raw path. | `is_checkpoint_path()`: per-segment normalisation (case, both slashes, trailing dots/spaces, streams) plus a real-path check under the runs folder. | `test_saved_browser_states_are_not_served_by_another_spelling` (6), `test_checkpoint_paths_are_found_by_the_real_folder` |
| SEC-02 | Low | autoGen code policy | The guard rail for `rand_gen_rules.json` snippets was bypassed by `import os as o; o.system(...)`, `os.path.os…`, `uuid.os`, `calendar.sys`, `json.codecs.open`, `gen.gi_frame.f_back.f_globals` (verified: `os.path.os.getcwd()` ran). File is only editable on disk, hence Low. | Only `os.<x>` by name was checked. | `os` only as `os.path.<name>`, no aliasing, block module/frame-reaching attributes. All 52 bundled snippets still pass. Still a guard rail, not a sandbox (documented). | `test_escapes_through_allowed_modules_are_refused` (8), `test_the_bundled_autogen_snippets_still_pass` |
| SEC-03 | Low | Web app | Session cookie never `Secure`, even behind HTTPS. | `https_only=False` hard-coded. | `Secure` when `AUTOPLAY_PUBLIC_URL` is `https://` (plain-http installs keep working). | `test_session_cookie_is_secure_only_when…` |
| TOOL-01 | Low | tools | `check_pom.py` with missing args or `--help` → `IndexError`. It also could not see DATA-01/02. | No usage handling. | Usage/exit 2, `--help`; new WARN checks: undefined common actions, unknown/invalid autoGen rules (`--strict` makes them errors). | `test_usage_instead_of_a_crash`, `test_undefined_common_actions…`, `test_no_warnings_when…` |

### Open — outside the code

The project-workspace items (DATA-01..03) are out of scope by the owner's decision: that workspace is kept locally, not in the repository. Branch protection (PROC-01) is a repository setting.

| ID | Sev | Area | Finding | Recommendation |
|---|---|---|---|---|
| DATA-01 | High | Repo workspace | `workspace/Tests/com/commonActions.json` is `{}` but the project's tests call 6 common actions 552 times (`Save and continue` 363, `Next` 90, `Validate address` 68, `Submit application` 22, `Proceed to payment` 5, `Proceed` 4). From a clean checkout every project test fails at its first common action. | Commit your real `commonActions.json` (or keep the project suite out of the repo). `python tools/check_pom.py workspace/Pages/<SYSTEM> workspace/Tests/<SYSTEM>/MasterRegressionSuite --strict` now fails until it is there. |
| DATA-02 | High | Repo workspace | autoGen rule `employerRegNum` (used by a project POM field, filled with null in one of the project's tests) is not in the committed `rand_gen_rules.json` → `Unknown autoGen rule`. | Commit the rule from your local file. |
| DATA-03 | High | Repo workspace | `Data/systemData.json` has no entry for the project's system; the project's runs stop with "Missing login data for system '<SYSTEM>'". | Commit the project's entry (URLs only; credentials stay in `.env`/vault). |
| PROC-01 | High | Process | #75–#77 were merged with failing required-looking checks. | Branch protection on `main`: require Lint, Tests (3 jobs), Dependency audit. |

### Fixed in the follow-up change set

| ID | Sev | Finding | Fix | Test |
|---|---|---|---|---|
| ENG-04 | Medium | 8-14 s of fixed idle time per test: `sleep(5)` before reading the sign-in token on every run of steps (nested tests too) and `uniform(3, 9)` before every browser. | The token is read once it is in storage and unchanged for 2 s, at the latest after the same 5 s (`token_wait_seconds`, `token_settle_seconds` per system; settle = wait gives the old fixed wait). Browsers start at once unless tests run in parallel (pytest-xdist workers), where the 3-9 s spread stays (`browserStartStagger`). | `test_run_timing.py` (19) |
| ENG-03 | Medium | A reusable test's `"env"` chose its Basic-auth credentials, but it signed in to the parent's environment, and its API steps used the parent's. | The environment goes through `run_steps`, the sign-in and `run_api_request`; a nested test inherits its caller's environment when it names none. | e2e `test_a_reusable_test_signs_in_to_its_own_environment` (fails on `main`) |
| SEC-04 | Low | `GET /logout` from another site signed people out; the failed-sign-in map was never pruned; scrypt ran on the event loop; per-IP throttling behind a remote proxy. | Cross-site `Sec-Fetch-Site` can't sign out (the app's own link still can); entries forgotten after the window, the map capped at 10 000; scrypt on a worker thread; `FORWARDED_ALLOW_IPS` documented for a proxy on another machine (uvicorn honours it; a local proxy is trusted already). | `test_a_link_on_another_site_cannot_sign_anyone_out`, `test_the_failed_sign_in_record_forgets_old_entries` |
| SEC-05 | Low | Webhook and issue-tracker URLs could reach the cloud metadata service. | `webapp/services/outbound.py`: metadata/link-local addresses refused (also when a name resolves to one); optional `AUTOPLAY_OUTBOUND_HOSTS` allow-list. | `test_outbound.py` (8) |
| PERF-02 | Low | Results uploads were written to disk on the event loop. | Each chunk is written on a worker thread. | remote-runner e2e tests |
| ENG-07 | Low | Dead, broken loaders in `utils/test_data_loader.py`. | Removed (`load_test_cases_from_json`, `load_api`; nothing used them). | unit suite |
| CI-02 | Low | Actions on deprecated Node 20. | `checkout@v5`, `setup-python@v6`, `cache@v5`, `upload-artifact@v5` (the first Node 24 majors). | CI |
| TEST-01 | Low | The sign-in throttle leaked between unit tests. | `tests/unit/conftest.py` clears it before each test. | unit suite |
| NIT | — | `SyntaxWarning: invalid escape sequence '\:'` from a recorder test fixture. | Escaped as real codegen writes it. | `test_recorder.py` with warnings as errors |
| CI-03 | Medium | e2e harness: two workers could get the same "free" port (`address already in use`, PR #78 CI on ubuntu 3.12), and a test read a page file before the app had saved it (Windows). | Each worker draws ports from its own range, and the app is started again on another port if one is taken; the test waits for the save. | PR #78 CI |
| UI-02 | Medium | "Fix on the live page" vanished after "Use this": the Generator reopened the fixed test and its run panel, where the dialog lived, was redrawn (only when that test was open). Found by PR #78 CI. | The dialog is made at the page's layout and removed when it closes (merged in #78). | `test_fix_the_locator_on_the_live_page…` |
| UI-03 | Low | Saving a monitor or journey after its list was redrawn (a check or run finished) raised "The parent element this slot belongs to has been deleted": no notice, no refreshed list. Found by PR #78 CI. | The rest of the save runs in the page's layout (merged in #78). | `test_monitors.py` |
| ENG-15 | Medium | Failure screenshots and traces of every web-app run went to one shared `./reports` folder: runs side by side mixed their files, and "Clear all" counted and deleted other runs' files. Found by PR #78 CI. | A run started by the web app writes them to its own folder (`runDir`); a command-line run still uses `./reports` (merged in #78). | `test_failure_screenshots_go_to_the_run_folder…`, `test_clear_all.py` |
| ASYNC-01 | Low | The legacy login (`utils/auth_helper.py`) called `time.sleep(2)` inside an async function: Playwright stood still for 2 s; API steps made their HTTP call on the event loop for up to the request timeout. | `await asyncio.sleep(2)`; the HTTP call runs on a worker thread. A unit test fails if any async function in `utils/`, `webapp/`, `pages/` or the suite calls `time.sleep` again. | `test_no_blocking_sleep_inside_async_functions` |
| SEC-06 | Low | The remote-runner API's record of refused tokens was never pruned (one entry per client address, kept forever). | Entries forgotten after the 5-minute window, record capped at 10 000, as for sign-ins. | `test_refused_runner_tokens_are_forgotten_after_the_window` |
| SEC-07 | Low | Excel uploads (data sets) are parsed with `xml.etree`. Not exploitable as is (expat neither fetches external entities nor allows runaway expansion; sizes are capped), but nothing stopped a DTD. | A workbook part that declares a DTD or an entity is refused; Excel never writes one. | `test_a_workbook_part_with_a_dtd_is_refused` |
| NIT-02 | — | `addWarn` was defined twice in `utils/dynamic_form_handler.py` (the import and an identical copy). | One definition (the import). | unit suite |

### Checked and sound (no change needed)

Passwords (scrypt, dummy hash for unknown users) and API/runner tokens (SHA-256, constant-time compare); role checks
on every REST route, scoped grants; Host allowlist and Origin check (incl. websocket); runner API (token per call,
run ownership, size limits); zip extraction (zip-slip, links, size); every subprocess uses an argv list, git refs
are validated; SQL is parameterised (ruff S608 hits are false positives); no raw-HTML sinks, help markdown is
sanitised; run options allow-listed and newline-sanitised, start URL scheme checked, credentials refused as options;
vault runs no shell; no secrets committed; `pip-audit` clean in CI. The project's POMs/tests: 82 screens, 0 errors in
`check_pom` (unused: two screens). Suite collection 0.5 s for 69 project tests,
identical before and after.

## Verification

| Suite | `main` (baseline) | After |
|---|---|---|
| Lint (CI config) | pass | pass |
| Unit | 759 passed | 816 passed (57 new) |
| End-to-end (4 workers, as CI) | 153 passed, 4 failed (3 deterministic + 1 load flake) | **160 passed, 0 failed** (3 new) |
| New e2e engine tests on `main` | fail (`TypeError` at `:615`, `KeyError: 'module'`, `JSONDecodeError` / `Unexpected UTF-8 BOM` at collection) | pass |
| New pause-protocol unit tests on `main` | 2 of 3 time out (abort lost) | pass |
| AutomationLite | — | rebuilt, `build_lite.py --check` clean |

Environment: Linux, Python 3.13, Playwright 1.64.1, Chromium; CI covers 3.12/3.14 and Windows.
