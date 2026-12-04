# AutoPlay training: Source and Evidence Appendix

This appendix records where every fact in the training came from, how the screenshots were made, what was run, and what could not be verified.

Related: [Training deck](AutoPlay_User_Training.pptx) · [Deck as PDF](AutoPlay_User_Training.pdf) · [Application User Guide](AutoPlay_Application_User_Guide.md) · [Console Feature Reference](AutoPlay_Console_Feature_Reference.md) · [End-to-End Workflow Diagram](AutoPlay_End_to_End_Workflow_Diagram.png)

## 1. Method

1. **The real application was started** from this repository (branch `main`, commit `b932fa2`) with `python -m webapp`, in a Linux cloud container, using NiceGUI 3.19.0, Playwright 1.63.0 (Chromium) and Python 3.13.18.
2. **A demo target was built for the training:** two static pages served at `http://127.0.0.1:8765`. `index.html` has a "Register a customer" link (`#startRegistration`). `register.html` has first name, last name, email, phone, a state select (NY/CA/TX), a terms checkbox, a Submit button (`#submitBtn`) and a hidden "Registration complete" message (`#done`).
3. **A separate demo workspace was used** (system `DEMO`, environment `dev`, `base_url` http://127.0.0.1:8765), with `rand_gen_rules.json` copied from the repository. The NYBE workspace was not touched.
4. **Everything was done through the real UI**, driven by Playwright scripts that click, type and select like a user: pages created with New page and From page, the test case built in the test editor, runs started with the Run buttons, the pause panel used as a user would. Two edits were made outside the UI on purpose, to produce a failure for the troubleshooting module: `submitButton`'s locator was changed to `#submitButton` in the page file, and later its identity block was removed. The fix was restored while the run was paused.
5. **Screenshots** were captured from the running app at 1600 px width. Red numbered markers were drawn from the elements' real bounding boxes (Playwright `bounding_box()`), or for a few images from coordinates measured on the same screenshot. Crops only remove surrounding space; nothing was retouched or drawn to look like the app.
6. **Facts not visible on screen** (setup steps, settings, button behaviour in the help) were taken from the repository files listed in section 3.

## 2. Runs executed

| Run ID | Result | Started (container time) | What it shows |
|---|---|---|---|
| 20261204-103739-f43b | passed | 2026-12-04 10:37:39 | First run, started from the Generator (Run), 11.9 s |
| 20261204-104204-d16b | passed | 2026-12-04 10:42:04 | Broken locator rescued by element identity (fallback 1) |
| 20261204-104404-e929 | failed | 2026-12-04 10:44:04 | Broken locator and no identity: "element(s) not found" |
| 20261204-104543-0782 | passed (debugged, 2 pauses) | 2026-12-04 10:45:43 | Pause on failure, fix saved while paused, Run the step again |
| 20261204-104958-76c4 | passed | 2026-12-04 10:49:58 | Clean re-run after the fix, 13 s |

Real log line for the identity fallback (run d16b):

```text
WARNING  utils.element_identity:element_identity.py:172 [identity] submitButton: its locator found nothing; used fallback 1 {'role': 'button', 'name': 'Submit registration'} (100%)
```

Real error for the failure (run e929):

```text
Failed: Failure: click on Element 'submitButton' failed action_helper.check_element_ready.
 Exception: Locator expected to be visible
Error: element(s) not found
  - Expect "to_be_visible" locator("#submitButton") with timeout 30000ms
```

## 3. Repository sources read

| File | Used for |
|---|---|
| `README.md` | Product summary |
| `setup.ps1`, `start.cmd` | Installation and start-up steps (read, not executed) |
| `.env.example` | Run defaults, notification and AI settings |
| `docs/help/web/getting-started.md` | Start the app, AUTOPLAY_* settings |
| `docs/help/web/control-tab.md` | Run setup, Tests panel, Plan, Pause on failure buttons and limits |
| `docs/help/web/generator-tab.md` | Step actions table, Run from step, Check, Pages |
| `docs/help/web/element-identity.md` | Identity, fallback, drift, promote |
| `docs/help/framework/form-data.md` | formData values (null, ENV., DICT., DATA., confirmtext) |
| `docs/help/framework/executables.md` | `index=N` select values |
| `docs/help/framework/custom-fields.md` | CUSTOMFIELD_WAIT |
| `docs/help/framework/system-data.md` | systemData.json (base_url, logged_in_check) |
| `docs/help/framework/helper-scripts.md` | capture_pages.py, check_pom.py |
| `docs/help/troubleshooting/common-problems.md` | Common and setup problems |
| `webapp/ui/control.py` | Exact labels: browsers list, log levels, retry choices, console buttons |
| `webapp/ui/console_view.py`, `console_view.js` | Console panel behaviour (Jump to latest, memory limit) |
| `webapp/ui/generator.py` | Generator sections and test IDs used to drive the UI |

## 4. Screenshot inventory

| File | Shows | Size (px) | Markers |
|---|---|---|---|
| [a01_top_bar.png](images/a01_top_bar.png) | Top bar of every page (raw, no markers) | 1600×112 | 0 |
| [c01_control_overview.png](images/c01_control_overview.png) | Control tab, full page, after the first passed run | 1600×1523 | 6 |
| [c01b_tests_panel.png](images/c01b_tests_panel.png) | Run setup target fields and Tests panel | 1600×350 | 9 |
| [c02_browser_artifacts.png](images/c02_browser_artifacts.png) | Browser & artifacts panel expanded | 320×580 | 12 |
| [c03_steps_popup.png](images/c03_steps_popup.png) | Steps popup of TC-DEMO-001 (cropped dialog) | 1100×304 | 0 |
| [c04_plan_dialog.png](images/c04_plan_dialog.png) | Plan dialog (opened, closed with Escape) | 832×260 | 0 |
| [c05_run_live.png](images/c05_run_live.png) | Run 20261204-104404-e929 in progress | 1230×880 | 8 |
| [c06_test_details.png](images/c06_test_details.png) | Test details of passed run 20261204-103739-f43b | 1100×290 | 0 |
| [c07_what_went_wrong.png](images/c07_what_went_wrong.png) | Failed run 20261204-104404-e929: What went wrong panel | 1230×520 | 8 |
| [c08_report.png](images/c08_report.png) | HTML report of run 20261204-103739-f43b (report.html) | 1100×575 | 0 |
| [c08b_failure_details.png](images/c08b_failure_details.png) | Test details of failed run 20261204-104404-e929 | 1100×920 | 0 |
| [c09_console_toolbar.png](images/c09_console_toolbar.png) | Console toolbar with Errors only + Find 'submitButton' | 1201×434 | 7 |
| [c10_recovered_pass.png](images/c10_recovered_pass.png) | Run 20261204-104543-0782 passed after 2 pauses | 1230×360 | 0 |
| [c11_pause_on_failure.png](images/c11_pause_on_failure.png) | Run 20261204-104543-0782 paused on submitButton, after saving the fix | 1230×770 | 15 |
| [c12_clean_pass.png](images/c12_clean_pass.png) | Clean re-run 20261204-104958-76c4 passed | 1230×790 | 0 |
| [g01_generator_pages_empty.png](images/g01_generator_pages_empty.png) | Generator Pages section before any page | 1600×1000 | 10 |
| [g02_new_page_dialog.png](images/g02_new_page_dialog.png) | New page dialog (HomePage) | 528×342 | 3 |
| [g03_page_editor.png](images/g03_page_editor.png) | Empty HomePage in the page editor | 1224×795 | 11 |
| [g04_page_settings.png](images/g04_page_settings.png) | Page settings of RegistrationPage | 1224×795 | 4 |
| [g05_scan_dialog.png](images/g05_scan_dialog.png) | From page scan of register.html: 7 elements | 1600×1000 | 6 |
| [g06_page_fields.png](images/g06_page_fields.png) | RegistrationPage fields with autoGen rules | 1224×851 | 7 |
| [g07_field_all_keys.png](images/g07_field_all_keys.png) | All keys of successMessage (contains) | 656×776 | 2 |
| [g08_page_json.png](images/g08_page_json.png) | RegistrationPage JSON view | 1224×851 | 1 |
| [g10_new_test_dialog.png](images/g10_new_test_dialog.png) | New test case dialog | 528×422 | 4 |
| [g11_test_editor.png](images/g11_test_editor.png) | Empty test editor for TC-DEMO-001-Registration | 1224×795 | 15 |
| [g12_steps.png](images/g12_steps.png) | Both steps of TC-DEMO-001 (from the inline-run capture) | 1190×760 | 10 |
| [g13_check.png](images/g13_check.png) | Check result | 1224×795 | 2 |
| [g14_saved.png](images/g14_saved.png) | Saved toast | 1224×795 | 1 |
| [g15_test_json.png](images/g15_test_json.png) | Test case JSON view | 1224×851 | 1 |
| [g16_inline_run.png](images/g16_inline_run.png) | Inline run from the Generator: passed (run f43b) | 1600×680 | 6 |
| [g20_studio.png](images/g20_studio.png) | Studio with the demo home page open, link picked | 1600×700 | 6 |
| [g21_data_sets.png](images/g21_data_sets.png) | Data sets section (empty) | 1600×250 | 0 |
| [g22_common_actions.png](images/g22_common_actions.png) | Common actions section (empty) | 1600×250 | 0 |
| [g23_recorder.png](images/g23_recorder.png) | Recorder switch on (Record button) | 1600×250 | 0 |
| [h01_history.png](images/h01_history.png) | History with failed run 104404-e929 selected | 1600×1640 | 11 |
| [j01_new_journey.png](images/j01_new_journey.png) | New journey dialog, filled in | 640×450 | 0 |
| [j02_journeys.png](images/j02_journeys.png) | Journeys list after saving 'Customer registration' | 1600×308 | 0 |
| [j03_confidence.png](images/j03_confidence.png) | Confidence tab | 1600×548 | 0 |
| [j04_map.png](images/j04_map.png) | Map tab (cropped to map + screens) | 1600×395 | 0 |
| [j05_releases.png](images/j05_releases.png) | Releases tab (empty state) | 1600×588 | 0 |
| [j06_monitors.png](images/j06_monitors.png) | Monitors tab (empty state) | 1600×408 | 0 |
| [j07_impact.png](images/j07_impact.png) | Impact tab | 1600×508 | 0 |
| [j08_schedules.png](images/j08_schedules.png) | Schedules tab (empty state) | 1600×408 | 0 |
| [j09_automations.png](images/j09_automations.png) | Automations tab (empty state) | 1600×688 | 0 |
| [j10_help.png](images/j10_help.png) | Help tab, Getting started | 1600×788 | 0 |
| [x01_search_palette.png](images/x01_search_palette.png) | Search palette (Ctrl+K) with 'Regis' | 680×548 | 0 |
| [x02_ai_assist.png](images/x02_ai_assist.png) | AI assist settings dialog | 640×506 | 0 |
| [x03_runners.png](images/x03_runners.png) | Runners dialog | 1100×310 | 0 |
| [x04_clear_all.png](images/x04_clear_all.png) | Clear all confirmation (cancelled) | 640×342 | 0 |

## 5. Verified and not verified

**Verified in the running app:** start-up; every tab and dialog shown; New page, Page settings, From page scan, field editing, Save; New test case, steps, Check, Save, JSON view; Run from the Generator and from the Control tab; Console output with Show, Find and the full log; Details, HTML report, History, Flaky tests, Why it failed; the identity fallback; Pause on failure with a fix saved while paused, Run '<field>' again, Run the step again; journey creation; Confidence and Map; Studio click-to-pick; Search, AI, Runners and Clear all dialogs (opened, then closed or cancelled).

**Not verified (documentation or scripts only):**

| Item | Why |
|---|---|
| `setup.ps1`, `start.cmd`, desktop shortcut | Windows-only scripts; the training ran on Linux |
| Allure report | Allure CLI not installed (the app reported this at start-up) |
| AI assist features | Needs `ANTHROPIC_API_KEY`; not set |
| Remote runners | Needs a second machine |
| Schedules, monitors, release checks, automations, deploy hooks | Need time, a pipeline or a release environment; only their pages were shown |
| Recorder recording, data sets, common actions | Sections opened; not used in the demo |
| Fix on the live page, Continue in Studio, Save state here, Jump to step | Buttons shown in the pause panel; their behaviour is described from the help page |
| Logins and credentials | The demo portal has no sign-in |
| NYBE systems | Their hosts are not reachable from the training environment |

**Display note:** on the Map tab, the counters and colour legend above the map showed as plain text ("2screens", "failinguntestednewtested") in this build. The training shows it as it rendered.

## 6. Re-creating the evidence

The demo portal, workspace and capture scripts live outside the repository, in the session's scratch folder, and are not part of the deliverables. To repeat the walk-through, serve any two-page site, create a system for it in `Data/systemData.json`, and follow the 20-step script in the deck (module 12) or the User Guide.
