# AutoPlay: Console Feature Reference

Every control used to run tests and read their output, button by button.

> **There is no tab called "Console".** Tests run on the **Control** tab. The "console" is the **Console output** panel on that tab, with a **Console log** button that opens the full log file. History (per run) and the Generator (inline run result) also have console views.

Labels below are copied from the running app (NiceGUI 3.19 build used for the training). Descriptions come from using each control and from the Control tab help page (`docs/help/web/control-tab.md`). Where a control was not exercised, the table says so.

Related: [Application User Guide](AutoPlay_Application_User_Guide.md) · [Source and Evidence Appendix](AutoPlay_Source_and_Evidence_Appendix.md)

![Control tab overview](images/c01_control_overview.png)

## 1. Run setup (left panel)

| Control | Values / form | What it does | Exercised |
|---|---|---|---|
| System | dropdown | The application under test (from `Data/systemData.json`) | Yes |
| Environment | dropdown | Where it runs (dev, uat...): base URL and login | Yes |
| Tags | multi-select chips | Only tests with a matching tag run. Required | Yes |
| Browsers | multi-select: chrome, msedge, chromium, firefox, webkit | Each test runs once per selected browser | chromium only |
| Parallel workers | − / number / + | Tests side by side with pytest-xdist; 1 = one at a time. Must be 1 for Pause on failure | 1 only |
| Retry failed tests | No retry / Once / Up to twice | Re-runs a failed test; a retry is traced | Shown |
| Also run on | environment dropdown | Runs the same tests on another environment to compare | Shown |
| Console log level | Errors only / Warnings and errors / Info (default) / Debug (everything) | How much the run prints to the console | Info |
| Browser & artifacts | expandable panel | Per-run browser options (section 2) | Yes |
| Login credentials | status card | Which credential variables the system needs and whether each is set in `.env`; values never shown. Unset ones get a box for this session only | "No credentials needed" |
| Save as defaults | button | Writes the current selections into `.env`; credentials untouched | Shown, not clicked |

## 2. Browser & artifacts

![Browser and artifacts](images/c02_browser_artifacts.png)

| # | Option | What it does |
|---|---|---|
| 1 | Headless | Run without a browser window |
| 2 | Maximized window | Maximize the browser window |
| 3 | Slow-mo (ms) | Slow every action down by this many milliseconds |
| 4 | Page wait until | When a page counts as loaded (load, domcontentloaded...) |
| 5 | Record video | Keep a video of each test |
| 6 | Pause on failure | Wait with the browser open when a step fails (section 6). One test at a time, this machine only, up to 30 minutes |
| 7 | Pause before steps | Stop before these steps: `all` or numbers like `3,5` |
| 8 | Playwright trace | Keep a Playwright trace per test |
| 9 | Snapshots | Keep DOM snapshots |
| 10 | Accessibility scan | Log basic accessibility problems per screen; never fails a test |
| 11 | Step pictures | Keep a picture per step |
| 12 | Self-heal locators | Try to repair broken locators during the run |

These apply to the next run only, unless saved as defaults (Pause on failure is never saved).

## 3. Tests panel

![Tests panel](images/c01b_tests_panel.png)

| # | Control | What it does |
|---|---|---|
| 1-3 | System, Environment, Tags | See section 1 |
| 4 | N of M selected | M = tests the tags match; N = how many are ticked |
| 5 | Selected only | Hide tests that do not match the tags |
| — | Reload tests (↻) | Re-read the test files from disk |
| — | Select-all / row checkbox | Include or leave out tests. Unticked tests stay unticked when tags change |
| 6 | Steps chip (step count) | Opens the steps popup: each step's page and the fields it fills (values not shown) |
| 7 | Run formula | tests × browsers = runs |
| 8 | Plan | Picks tests worth running in a time budget, optionally since a git commit; critical journeys always in |
| 9 | Run (Queue) | Starts the run; shows Queue while another run is going. Asks first for 10 or more test runs |

Plan dialog: **Time budget (minutes)**, **Change since (git commit or branch)**, **Plan**, **Close**, **Run**.

## 4. Current run card

![Run in progress](images/c05_run_live.png)

| Control / element | When shown | What it does |
|---|---|---|
| Status (Running / Passed / Failed / Paused: waiting for you) | Always | State of the run |
| Run ID + copy icon | Always | Copies the run ID |
| Target, Tags | Always | What the run used |
| Pause | While running | Stop before the next step (needs Pause on failure at start) |
| Cancel | While running or paused | Stop the run |
| Delete run… | After the run | Delete this run's files, or all finished runs |
| Report | After the run | Opens `runs/<id>/report.html` |
| Allure | When the Allure CLI is found | Opens the Allure report. *Not exercised: CLI not installed* |
| done / passed / failed / running counters, Test time | Always | Live counts |
| Duration bar | Always | One bar per test; colour = result; striped while running |
| Results table: Status, Test case, Browser, Duration, Recent, Message, Details | Always | One row per test × browser; Details opens test details |
| Flaky badge | When detected | The test changed result at least twice recently |
| "This run paused N times…" banner | After a debugged run | Not a clean result: left out of trends, flaky detection and comparisons |

## 5. Console output panel

![Console toolbar](images/c09_console_toolbar.png)

| # | Control | What it does |
|---|---|---|
| 1 | Show | Everything / Warnings and errors / Errors only |
| 2 | Find | Highlights matches of the typed text and shows the match count |
| 3 | ↑ Previous match | Moves to the previous match |
| 4 | ↓ Next match | Moves to the next match |
| 5 | Wrap lines | Wraps long lines |
| 6 | Copy | Copies the shown lines |
| 7 | Console log | Opens the run's complete `console.log` in a new tab |
| — | live badge | Lines are streaming in |
| — | Jump to latest | Appears after you scroll up; returns to the newest line |

The panel keeps the last lines in memory; the `console.log` file always has them all.

### "What went wrong" (failed tests)

![What went wrong](images/c07_what_went_wrong.png)

| Button | What it does |
|---|---|
| Details | Opens test details: Failed at (screen, action, field number), screenshot, error, steps, traceback, screenshots, DOM snapshot |
| Open test case | Opens the test in the Generator |
| Re-run | Runs just this test again |
| Show in log | Filters the console to this failure |

## 6. Pause on failure panel

![Pause on failure](images/c11_pause_on_failure.png)

| # | Control | What it does |
|---|---|---|
| 1 | Paused: the browser is still open | Title of the panel |
| 2 | Step, field and error | Which step and field failed, and why |
| 3 | Picture | The page when it stopped (with Headless on there is no window) |
| 4 | Open test case | Opens the test in the Generator; Save your fix |
| 5 | Open page <Page> | Opens the page in the Generator with the field filtered |
| 6 | Continue in Studio | Capture the next pages from this paused browser (Chromium) |
| 7 | Fix on the live page | Check the field's locator on the page, get ranked suggestions, or click the picture to pick the element |
| 8 | Save state here | The browser state becomes the start point for *Run from step N* |
| 9 | Run '<field>' again | Re-reads files from disk, runs the failed field again, carries on |
| 10 | Run the step again | The same, from the step's first field (clicks run twice) |
| 11 | Skip this field | Leaves the field out and carries on |
| 12 | Jump to step | Step number to carry on from, after doing steps by hand |
| 13 | Continue from this step | Carries on from the step in the box |
| 14 | End the test | The failure stands; the browser closes |
| 15 | Saved since the pause | Files the run will read again when you resume |
| — | Waits mm:ss more | Time left before the test ends as failed (30 minutes) |

Real behaviour seen in the training: after fixing the locator, *Run 'submitButton' again* clicked Submit on a form that was empty again, and the run paused on the next field. *Run the step again* refilled the fields and passed. Use *Run the step again* when earlier fields must run again.

## 7. Other console views

| Where | Control | What it does |
|---|---|---|
| History › selected run | Console log | Opens that run's `console.log` |
| History › selected run | Console output (last 300 lines) | Expandable tail of the log |
| History › selected run | Re-run, Delete run…, Report, Compare | Re-run the same selection; delete; report; compare with another run |
| Generator › test case › Run | Console (in the inline result) | The run's output under the result |
| Test details | Test log, Timeline | The test's own log; its timeline |

## 8. Top-bar tools that affect runs

| Tool | What it does |
|---|---|
| Clear all | Deletes all run output (logs, results, reports, screenshots, traces, saved states) and lists what is kept; shows the size first |
| Runners | Registers remote machines (`python -m webapp.runner_agent`); pick them under *Run on*. *Not exercised* |
| Activity | Audit trail of who did what |
| Search (Ctrl+K) | Finds pages, fields and test cases |
