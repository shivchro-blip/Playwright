# AutoPlay: Application User Guide

A step-by-step guide for new users: install AutoPlay, start it, find your way around, build a test case in the Generator, run it from the Control tab, read the results, and fix failures.

Every screenshot in this guide was taken from a running AutoPlay instance (NiceGUI 3.19, Playwright 1.63.0, Python 3.13) against a small demo portal built for the training. Red numbered markers sit on the real element positions; the numbered list under each screenshot explains them. What could not be checked in the running app is listed in [section 12](#12-what-this-guide-verified).

Companion documents: [Console Feature Reference](AutoPlay_Console_Feature_Reference.md) · [End-to-End Workflow Diagram](AutoPlay_End_to_End_Workflow_Diagram.png) · [Source and Evidence Appendix](AutoPlay_Source_and_Evidence_Appendix.md) · [Training deck](AutoPlay_User_Training.pptx)

## Contents

1. [What AutoPlay is](#1-what-autoplay-is)
2. [Install and configure](#2-install-and-configure)
3. [Start the app](#3-start-the-app)
4. [Find your way around](#4-find-your-way-around)
5. [Build pages in the Generator](#5-build-pages-in-the-generator)
6. [Build a test case](#6-build-a-test-case)
7. [How pages and tests are stored](#7-how-pages-and-tests-are-stored)
8. [Run tests from the Control tab](#8-run-tests-from-the-control-tab)
9. [Read results and reports](#9-read-results-and-reports)
10. [Troubleshoot a failure](#10-troubleshoot-a-failure)
11. [The other tabs](#11-the-other-tabs)
12. [What this guide verified](#12-what-this-guide-verified)

## 1. What AutoPlay is

AutoPlay runs browser tests written as JSON. Python, pytest and Playwright do the work underneath. The web app is where you choose what to run, watch it live, and edit tests and pages. There is no code to write for a normal test.

| Building block | Where it lives | What it is |
|---|---|---|
| Pages (page objects, POM) | `Pages/<SYSTEM>/<Screen>.json` | One file per screen: its path and its fields (name, type, locator, optional `autoGen` rule) |
| Test cases | `Tests/<SYSTEM>/MasterRegressionSuite/...` | Ordered steps: `{screen, formData}` or `{commonAction}` |
| Runs | `runs/<run-id>/` | `console.log`, `report.html`, `run.json`, screenshots, traces, Allure results |
| Settings | `.env`, `Data/systemData.json`, `Data/rand_gen_rules.json` | Run defaults and secrets; base URL and login per environment; data generation rules |

Key terms: **System** (the application under test), **Environment** (dev, uat...), **Field** and **locator** (a named element and how to find it), **autoGen** (generated test data), **Tag** (the Control tab runs tests whose tags match), **Journey** (a business transaction and the tests that prove it).

## 2. Install and configure

> Verified by reading `setup.ps1`, `start.cmd`, `.env.example` and the Getting started help page. The script itself is Windows PowerShell and was **not executed** for this guide.

Once per machine, from the project folder (Python 3.12 or later must be on the PATH):

```powershell
powershell -ExecutionPolicy Bypass -File setup.ps1
```

The script creates `.venv`, installs the packages from `requirements-lock.txt` (each checked against its hash), installs Playwright Chromium, creates `.env` from `.env.example` if it is missing, and adds a **Start AutoPlay** desktop shortcut. It is safe to re-run after pulling updates.

Settings for the web app itself:

| Variable | What it sets |
|---|---|
| `AUTOPLAY_PORT`, `AUTOPLAY_HOST` | Where the app listens (default `127.0.0.1:8080`) |
| `AUTOPLAY_WORKSPACE` | Folder holding Pages, Tests and Data |
| `AUTOPLAY_RUNS_DIR` | Where each run's folder is written |
| `AUTOPLAY_DOTENV_PATH` | Which `.env` file to use |
| `AUTOPLAY_ALLURE_CMD` | Path to the Allure CLI, for the Allure report |

Run defaults in `.env` include `systemConfig`, `envConfig`, `runTags`, `browsers`, `headlessMode`, `slowmo`, `pageWaitUntil`, `recording`, `tracing` and `snapshots`. **Save as defaults** on the Control tab writes them for you.

**Secrets stay in `.env`.** Passwords, API keys and webhook URLs are never written into test or page files; steps refer to them as `ENV.<NAME>`.

If setup stops at *Installing Playwright Chromium* with `unable to get local issuer certificate`, see [section 10.3](#103-setup-problems).

## 3. Start the app

Double-click **Start AutoPlay** or run `start.cmd`; on any platform run `python -m webapp` from the project folder with the virtual environment active. The browser opens `http://127.0.0.1:8080`.

Real start-up lines from the training instance (it used port 8090 through `AUTOPLAY_PORT`):

```text
INFO webapp: workspace=.../train/demo_ws dotenv=.../train/demo.env
     runs=.../train/runs allure='allure' not found (reports disabled)
NiceGUI ready to go on http://127.0.0.1:8090
```

`allure not found` is a warning: the built-in **Report** still works.

The app opens on the **Control** tab:

![Control tab overview](images/c01_control_overview.png)

1. Top bar: tabs, Search, AI, Runners, Activity, Clear all, API
2. Run setup: target, execution, browser & artifacts
3. Tests: pick what to run, then Plan or Run
4. Current run: status, progress, results
5. Console output (the "console")
6. Run history

## 4. Find your way around

![Top bar](images/a01_top_bar.png)

| Tab | Use it to |
|---|---|
| Control | Pick tests, run them, watch the console |
| Confidence | See whether each environment is safe to release and working |
| Journeys | Group tests into business transactions |
| Releases | Make GO / NO-GO release checks |
| Monitors | Re-run safe journeys every few minutes |
| Impact | See which tests a change reaches |
| Map | See screens and how tests move between them |
| Generator | Create and edit pages and test cases |
| History | Past runs, flaky tests, compare, re-run |
| Schedules | Start runs on a timetable |
| Automations | When something happens, do something |
| Help | Built-in documentation |

Tools in the top bar: **Search** (Ctrl+K) finds pages, fields and test cases; **AI** turns on optional AI assist (off by default, needs `ANTHROPIC_API_KEY`); **Runners** registers remote machines; **Activity** is the audit trail; **Clear all** deletes run output only and lists what it keeps; **API** opens the REST API documentation.

![Search palette](images/x01_search_palette.png)

## 5. Build pages in the Generator

The Generator edits the workspace JSON files directly. Steps refer to pages by name, so create pages first.

![Generator](images/g01_generator_pages_empty.png)

1. System: which system's Pages/ and Tests/ you edit
2. Recorder switch (off by default)
3. Test cases section
4. Pages section (page objects)
5. Data sets section
6. Common actions section
7. Studio (capture pages live)
8. Search pages
9. + New page
10. Reload the list from disk

### 5.1 Create a page

Pages section, **+**. The page name becomes the file name and the screen name used in steps.

![New page dialog](images/g02_new_page_dialog.png)

1. Folder (optional)
2. Page name = file name = screen name
3. Create writes `Pages/DEMO/HomePage.json`

### 5.2 The page editor

![Page editor](images/g03_page_editor.png)

1. Form / JSON view of the same file
2. Maintain: rename or move fields safely
3. Revert to the saved file
4. History of this file
5. Save (writes the JSON file)
6. Page settings: path, title and error checks
7. Shared components
8. From HTML: paste HTML, get fields
9. From page: scan the live page
10. + Field: add one by hand
11. Learn identities (for self-healing)

### 5.3 Page settings

![Page settings](images/g04_page_settings.png)

1. `path`: added to the system's base_url
2. `fullpath`: an absolute URL instead
3. `titleContains`: check the page title
4. `errorLocators` / `errorContains`: fail the step when an error message shows

### 5.4 Scan the live page (From page)

**From page** opens the URL in headless Chromium and proposes a name, type and unique locator for everything a person can use. Rename, untick what you do not need, then **Add selected fields**.

![Scan dialog](images/g05_scan_dialog.png)

1. Page URL to open
2. Scan page
3. Proposed field name (rename it here)
4. Detected type
5. Proposed locator (unique on the page)
6. Add selected fields

### 5.5 Review fields, set autoGen, Save

![Page fields](images/g06_page_fields.png)

1. Field name (used by test steps)
2. Type: text, select, checkbox, button, link...
3. Locator (CSS, `text=`, role...)
4. Index: which match when several
5. autoGen rule: generated test data
6. Check locator on the live page
7. Save writes `RegistrationPage.json`

The **{ }** button shows every key of a field. For a message you want to verify, set `contains`:

![Field keys](images/g07_field_all_keys.png)

## 6. Build a test case

### 6.1 Create it

Test cases section, **+**: a unique test case ID and a file (or **+ New file...**).

![New test case](images/g10_new_test_dialog.png)

### 6.2 The test editor

![Test editor](images/g11_test_editor.png)

1. Form / JSON
2. Check: list problems
3. More: revert, file history, timeline, copy, quarantine, delete
4. Run just this test
5. Debug: run, pause if a step fails
6. From step...: run part of the test
7. Save
8. How a run from here will go
9. Problems: errors block saving, warnings do not
10. Test case ID
11. Tags: the Control tab runs tests by tag
12. + Page step
13. + Common action step
14. + Reusable test step
15. Plain words: describe steps in English

### 6.3 Add steps

![Steps](images/g12_steps.png)

1. Page used by step 1
2. Field + action (link: Click)
3. Page used by step 2
4. Generate a value: the field's autoGen rule
5. Select option, value NY
6. Click a checkbox / button
7. Verify text: checks `contains`
8. Open the page in Pages
9. Move / duplicate / remove step
10. Add: Page / Common action / Reusable test / Plain words

| Action in the menu | Saved as | What it does |
|---|---|---|
| Fill / Select option | `"value"` (select also `"index=N"`) | Types or selects this value |
| Generate a value | `null` | Uses the field's autoGen rule |
| Click, Double-click, Hover, Check | `"click"`, `"dblclick"`, `"hover"`, `"check"` | Does that to the field |
| Verify text | `{"type": "confirmtext"}` | Checks the field's text against `contains` |
| Press key | `{"type": "keyboard", "value": "Enter"}` | Sends a key |
| Wait (seconds) | `{"type": "wait", "value": "2"}` | Pauses |
| Value from .env | `"ENV.NAME"` | Reads a setting or secret |
| Saved earlier / data set | `"DICT.key"` / `"DATA.key"` | From earlier in the test / from a data set |

### 6.4 Check, Save and Run

**Check** lists problems; **Save** writes the file; **Run** runs just this test with your saved defaults.

![Inline run](images/g16_inline_run.png)

1. Run just this test
2. Inline result panel
3. Open in Control
4. Details
5. Console (this run's output)
6. Run status chip in the top bar

### 6.5 Other ways to get fields and steps

- **Studio**: open the real page, click what the test should use, and **Run step**; each step is added as it runs.

  ![Studio](images/g20_studio.png)

- **Recorder**: turn on the switch, press **Record** and click through the flow.
- **Data sets**: one test runs once per set of values (`DATA.key`), from `Data/TestData`.
- **Common actions**: shared steps in `Tests/com`, called as `{"commonAction": "Next"}`.
- **`tools/capture_pages.py`**: walk a long flow in a visible browser; page files and steps are written as you go (see the Helper scripts help page).

## 7. How pages and tests are stored

```text
workspace/
├─ Pages/<SYSTEM>/HomePage.json
│  └─ <folder>/<FOLDER>_<PageName>.json
├─ Tests/<SYSTEM>/MasterRegressionSuite/<code>/TC_<SYSTEM>_<CODE>_<NNN>.json
├─ Tests/com/commonActions.json
└─ Data/systemData.json · rand_gen_rules.json · TestData/
```

- Pages are found **by file name only**, anywhere under `Pages/<SYSTEM>`; screen names must be unique within a system.
- Tests are selected **by tag**.
- After editing pages or tests, run `python tools/check_pom.py <Pages dir> <Tests dir>`.

The page file and test file created in this guide (extracts):

```json
{
  "path": "/register.html",
  "titleContains": "Register",
  "fields": {
    "email": { "locator": "#email", "type": "text", "autoGen": "email" },
    "state": { "locator": "#state", "type": "select" },
    "submitButton": { "locator": "#submitBtn", "type": "button" },
    "successMessage": { "locator": "#done", "type": "text", "contains": "Registration complete" }
  }
}
```

```json
{ "testCases": [ {
  "testCaseID": "TC-DEMO-001-Registration",
  "system": "DEMO", "env": "dev", "module": "registration",
  "tags": ["DEMO", "smoke"],
  "steps": [
    { "screen": "HomePage", "formData": { "registerLink": "click" } },
    { "screen": "RegistrationPage", "formData": {
        "firstName": null, "lastName": null, "email": null, "phone": null,
        "state": "NY", "acceptTerms": "click", "submitButton": "click",
        "successMessage": { "type": "confirmtext" } } }
  ] } ] }
```

**How a step runs.** For `email: null` on `RegistrationPage`, the framework loads `Pages/DEMO/RegistrationPage.json`, reads the field (`#email`, autoGen `email`), generates a value from `rand_gen_rules.json` and fills it. The real console showed `{'type': 'fill', 'field': 'email', 'locator': '#email', 'value': 'fakeEmail5@its.com'}`.

**Element identity.** Fields captured with From page, the Recorder or Learn identities also store an `identity`: other ways to find the element. When we broke `submitButton`'s locator, the run still passed and logged:

```text
WARNING utils.element_identity: [identity] submitButton: its locator found nothing;
        used fallback 1 {'role': 'button', 'name': 'Submit registration'} (100%)
```

A run never changes the page file. Promote a fallback that keeps being used from the field's shield button.

## 8. Run tests from the Control tab

> There is **no tab called Console**. Tests run on the **Control** tab, and the console is its **Console output** panel. **Console log** opens the full file.

1. Pick **System** and **Environment**, then **Tags**. The Tests panel shows exactly what will run.

   ![Tests panel](images/c01b_tests_panel.png)

2. Optionally open **Browser & artifacts** for per-run options (headless, slow-mo, video, trace, Pause on failure, Pause before steps, accessibility scan, self-heal).

   ![Browser and artifacts](images/c02_browser_artifacts.png)

3. Click the step count to check a test's steps; use **Plan** to pick what matters in a time budget.

   ![Steps popup](images/c03_steps_popup.png)

4. Click **Run**. While it runs: **Pause** and **Cancel**, live counters and progress, and the `live` console. Run becomes **Queue**.

   ![Run in progress](images/c05_run_live.png)

5. When it finishes, read the status, counts, duration bar and results table.

   ![Passed](images/c12_clean_pass.png)

The console toolbar (shown with *Errors only* and a search):

![Console toolbar](images/c09_console_toolbar.png)

Every control is described in the [Console Feature Reference](AutoPlay_Console_Feature_Reference.md).

## 9. Read results and reports

- **Details** (per test): steps with results and times, the test log, a Timeline.

  ![Details](images/c06_test_details.png)

- **Report**: the built-in HTML report at `runs/<id>/report.html` (summary, trend after two runs, tests).

  ![Report](images/c08_report.png)

- **History**: all runs, filters, Trends, Flaky tests, Compare, Re-run, and "Why it failed" with a suggestion.

  ![History](images/h01_history.png)

| You see | Meaning |
|---|---|
| passed / failed / running | Test status |
| Recent dots | The test's last results |
| Flaky | Passed and failed in recent runs, changing at least twice |
| debugged (Nx paused) | The run paused for debugging; left out of trends and flaky detection |

## 10. Troubleshoot a failure

### 10.1 Diagnose

Use the same order every time: **What went wrong** → **Details** → **Show in log** → fix with **Open test case** / the page → **Re-run**.

![What went wrong](images/c07_what_went_wrong.png)

1. Run status
2. Duration bar (red = failed)
3. Where: page > field (action)
4. Why: the error message
5. Details
6. Open test case
7. Re-run
8. Show in log

![Failure details](images/c08b_failure_details.png)

In the real example, `RegistrationPage > submitButton (CLICK)` failed with `element(s) not found`: the locator was `#submitButton`, but the page has `#submitBtn`. The fix is to correct the locator in Generator › Pages › RegistrationPage and Save.

### 10.2 Fix while paused

Turn on **Pause on failure** (or use **Debug** in the Generator). A failing step waits with the browser open:

![Pause on failure](images/c11_pause_on_failure.png)

Fix and Save the file, then resume. **A lesson from the real session:** after fixing the locator, *Run 'submitButton' again* clicked Submit on a form that was empty again, so the run paused on `successMessage`. **Run the step again** refilled the fields and the run passed. Use *Run the step again* when earlier fields need to run again, and finish with one clean run without pausing.

![Recovered](images/c10_recovered_pass.png)

### 10.3 Common problems

| Message or symptom | Fix |
|---|---|
| No test cases match the selected tags | Tags are required; the test needs a matching tag and at least one step |
| Missing login data for system 'X' in env 'Y' | Add it to `Data/systemData.json`, or fix the test's `system` / `env` |
| Login fails / verification failed | Login credentials must show *set*; `logged_in_check` must match after login |
| Page Config: X not found | No `Pages/<SYSTEM>/X.json`; Generator › Check lists these |
| No Field Config for: X | The formData key is not a field of that page |
| Unable to confirm text on screen | Check the field's `contains` |
| File was changed on disk since you opened it | Revert, then re-apply your edit |
| Allure report button is disabled | Install the Allure CLI or set `AUTOPLAY_ALLURE_CMD` |

#### Setup problems

| Symptom | Fix |
|---|---|
| `unable to get local issuer certificate` while installing Chromium | `setup.ps1` retries with the Windows store; otherwise set `$env:NODE_EXTRA_CA_CERTS` to the company root certificate and re-run |
| Timeout downloading Chromium | Ask IT to allow `cdn.playwright.dev`, or set `$env:HTTPS_PROXY` |
| `pip install` certificate error | `setup.ps1` retries with `--trusted-host` (packages are hash-checked), or set `$env:PIP_CERT` |

Never set `NODE_TLS_REJECT_UNAUTHORIZED=0`.

## 11. The other tabs

| Tab | Screenshot | Summary |
|---|---|---|
| Journeys | [j02](images/j02_journeys.png), [new journey](images/j01_new_journey.png) | A business transaction and the tests that prove it; criticality, owner, "safe to monitor" |
| Confidence | [j03](images/j03_confidence.png) | Per environment: Ready / not, from journeys, release checks and monitors |
| Map | [j04](images/j04_map.png) | Screens and moves between them; untested, failing and new screens |
| Releases | [j05](images/j05_releases.png) | GO / NO-GO from critical and high journeys; deploy hook for pipelines |
| Monitors | [j06](images/j06_monitors.png) | Re-run safe journeys every few minutes and alert channels |
| Impact | [j07](images/j07_impact.png) | Tests and journeys a change reaches |
| Schedules | [j08](images/j08_schedules.png) | Runs on a timetable, with notifications |
| Automations | [j09](images/j09_automations.png) | When a deploy, a finished run or a monitor event happens, do something |
| Help | [j10](images/j10_help.png) | The documentation inside the app |

## 12. What this guide verified

**Verified in the running app:** start-up; every tab and dialog shown; creating two pages (New page, settings, From page scan, fields, Save); creating the test case, steps, Check, Save and JSON view; runs from the Generator and the Control tab (five runs); console output, filters and find; details and the HTML report; failure diagnosis, the identity fallback, Pause on failure, fix and recovery; journey creation; Confidence, Map, History and flaky detection; Studio click-to-pick.

**Not verified here (from scripts and documentation only):** `setup.ps1` and `start.cmd` (Windows scripts; the app was started with `python -m webapp`); the Allure report (CLI not installed); AI assist (needs an API key); remote runners, schedules, monitors, release checks and automations; Recorder recording, data sets and common actions (opened, not used); logins (the demo portal has none).

Details and sources: [Source and Evidence Appendix](AutoPlay_Source_and_Evidence_Appendix.md).
