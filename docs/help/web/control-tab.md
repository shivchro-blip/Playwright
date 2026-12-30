# Control Tab

## Run setup

| Control | What it does |
|---|---|
| **System** | Folder under `Tests/` and `Pages/`, and the entry in `systemData.json`. |
| **Environment** | Environment key under that system in `systemData.json` (base URL, login). A test case's own `"env"` wins over this. |
| **Tags** | Only test cases with at least one matching tag run (case-insensitive). No tags = nothing runs. Type to add a tag that is not in the list. |
| **Browsers** | `chrome`, `msedge`, `chromium`, `firefox`, `webkit`. Each selected test runs once per browser. |
| **Parallel workers** | More than 1 runs tests in parallel with pytest-xdist. Live framework prints are hidden in parallel mode; results still update. The console log then holds step logs for **failed tests only**; set `logPassedTests=true` in `.env` to add the passed ones (see *Parallel runs* under common problems). |
| **Retry failed tests** | Run a test that failed again, once or twice (pytest-rerunfailures). The retry is **traced** even when *Playwright trace* is off, so the attempt that shows the problem has a trace. A test that passes only on a retry is reported as *Passed on retry* and counts as **flaky** in History. |
| **Also run on** | Pick one or more other environments of the system to run the same tests there too, as separate runs started together. When they finish, **Compare** in History opens with the other environment already chosen: *new failure* means a test fails on the later environment that passed on the earlier one. (REST API: `"also_envs": ["test"]`.) |
| **Run on** | Shown once remote runners exist (see *Remote runners*): this machine, one runner, or any runner with a label. |
| **Console log level** | What the run prints: *Errors only*, *Warnings and errors*, *Info* (default) or *Debug*. It sets pytest's console level and the framework loggers together (`LOG_LEVEL`, `TestSuiteLoggerLevel`, `PageLoggerLevel`, `FormHandlerLoggerLevel`), so it takes precedence over per-module levels in `.env` for runs started here. Result lines (PASSED/FAILED) always show. *Save as defaults* keeps the choice. |

**Browser & artifacts**: headless, maximized window, slow-mo, page wait condition, video recording, Playwright trace, snapshots, the accessibility scan and self-healing locators (see *Self-healing locators*). These apply to this run only.

**Accessibility scan** checks the page after every screen step for basic problems a tester can raise: images without alt text, form fields, buttons and links without a name, a missing page title or language, duplicate ids, positive tabindex, empty or skipped headings, and focusable elements inside `aria-hidden`. Each finding is logged as `[a11y] <screen>: ...` and attached to the test as *Accessibility: <screen>* (JSON, under the test's details); one is reported once per page however many steps stay on it. It never fails a test and does not check colour contrast, so it is a quick screen, not a full audit.

**Login credentials** lists the env var names the selected system/environment needs and whether each is set in `.env`. When a checked test calls a test of another system (a portal test that has an application approved in LEAP, for example), that system's names are listed too. Values are never shown.

A variable that is **not** set in `.env` or the environment gets a box: type the value there and it is used for the next runs of this page session only. Values from `.env` always win, so the box is a fallback. Typed values are held in memory, never written to disk or to `.env`, masked in the console and test messages, and not sent to AI assist. A re-run of the same run reuses them, and so do runs started from the Generator and from **Plan**; scheduled runs, journeys, monitors and change-impact runs do not (they use `.env` only), and they are gone when the app restarts.

**Save as defaults** writes the current selections into `.env` so the app (and command-line runs) start with them. Credentials and other lines in `.env` are left untouched.

## Tests panel

Preview of what will run: test case, tags, file and step count. **Selected only** hides tests that do not match the tags. Duplicate test IDs are flagged. The count at the top reads "N of M selected": M is the number of test cases the selected tags match (hover it to see how many test cases the whole system has), and N is how many of those are still ticked. Untick a test to leave it out of the run; it stays unticked when you change tags.

The table opens on the page that holds the first ticked test, also after you tick or untick one or change the order. The **Rows per page** you pick in the Tests, results and Run history tables is kept in your browser, so it stays the same after a run or a reload.

**See a test case's steps.** Click a test case (or the step count at the end of its row) to open its steps in a popup: step number, what it is (a page, a common action, a reused test or an API request) and, for a page, the names of the fields it fills. The values are not shown. It reads the test case's file as it is now, so you do not need the Generator just to look. The checkbox in the row only ticks or unticks the test; it does not open the popup.

When a test case has a description, it is shown under its ID. A tag that only repeats a test's own ID is not shown in the table (it says nothing the ID does not), but every tag, ID tags included, is offered in the **Tags** picker, so a single test can be run by picking its ID tag.

**Folder.** When the matching tests sit in two or more folders of the suite, a **Folder** filter above the table narrows the run to one folder (each folder shows how many tests it has). Only the tests of that folder are run, and the counts, the Run button and the run itself follow the filter. It goes back to all folders when you change system or tags.

**Asking before a big run.** A run of 10 or more test runs (tests x browsers) asks first: how many, where (system and environment), from which folders, and about how long (from how long these tests took in earlier runs here). Cancel leaves everything as it was. Change the number with `AUTOPLAY_RUN_CONFIRM_THRESHOLD` (0 never asks); a run started from the Generator, a schedule or the API does not ask.

## Run what matters (Plan)

**Plan** (next to Run) picks the test cases worth running in the time you have, on the chosen system and
environment, and says why each one is in or left out:

| Risk | Why it counts |
|---|---|
| The change breaks it / reaches it | With **Change since** a git commit or branch: the test cases the change reaches (see Change impact) |
| Critical journey | Always in, even past the budget: the plan says when they alone go over it |
| High journey, journey | Business weight from Journeys |
| Failed in its last run | On this environment |
| Flaky lately | Its result changed back and forth in recent runs |
| Never run here / not run for days | Unknown risk |

After the critical journeys' test cases, the rest are taken by risk per second of run time until the budget is spent;
a test case's time is its median duration in recent runs (or the system's typical test time when it has none).
**Left out** lists the rest with the reason ("over the budget", "nothing points to a risk"), and a risky test case
that did not fit is named at the top. **Run these N** starts a run of exactly the planned test cases, with the
browsers, Browser & artifacts options and typed logins this tab shows at that moment (as **Run** would).

From CI, for a pull request within a time budget:

```
curl -X POST <app>/api/v1/plans/run -H "Authorization: Bearer <token>" -H "Content-Type: application/json" \
     -d '{"system": "PORTAL", "env": "uat", "budget_minutes": 10, "base": "origin/main"}'
```

`POST /api/v1/plans` returns the plan without running it.

## Current run

- Status badge, progress bar and per-status counts. **Failed** means a step or check in the test failed; **error** means the test could not run to a result at all (the browser would not start, a setup problem, a crash). Hover a status to see this.
- Results table: one row per test and browser, with duration and the failure message.
- **What went wrong**, above the results, when a test fails: each failed test with where it stopped and its error, and **Details**, **Open test case**, **Re-run** and **Show in log** (the console jumps to that test's lines). **Re-run** starts a new run of just that test case, on the browser it failed on, with the same system, environment, tags, settings and typed logins, and shows it here. When every failure has one cause that belongs to the whole run, it is said once with what to do: the browser could not start (turn on **Headless**, there is a button), the site could not be reached, or signing in failed.
- Live log of the run's console output: the last 1500 lines, with a note saying how many earlier lines are not shown (the full log is under **Console log**). **Show** filters to *Warnings and errors* or *Errors only*; **Find** (Enter and Shift+Enter, or the arrows) steps through matches; **Wrap lines** and **Copy** do what they say. Scroll up while a run is going and the console stays where you are; **Jump to latest** brings you back. The log is not read out line by line by a screen reader; the status line above it is.
- **Pause** (beside **Cancel**, while a test is running) stops the test before its next step, with the browser open, instead of writing `CUSTOMFIELD_PAUSE` into the test case. The run then shows the paused panel: look around, change and save the test case or a page if you like, and press **Run this step** to go on (or **Run to the end** to stop pausing, or **Skip this step**). It needs **Pause on failure** turned on when the run starts; without it, Pause says so. It waits between steps, not in the middle of one. When you go on, the test case is read again from disk, so steps you added at the end while paused run too (unless the run was set to stop at a step).
- **Cancel** stops the whole run, including browsers it started.
- **Delete run…** (before **Report**, shown once a run has finished; it was called *Clear*) deletes that run's console log, results, report, screenshots and traces, or those of every finished run, so the next run starts on a clean page. Runs in progress or queued are never deleted; it cannot be undone and needs the delete permission. The same button is in the History tab.
- **Allure report** opens the HTML report when the Allure CLI is installed (see *History and Reports*).

## Pause on failure: keep the browser open, fix the test, resume

A step that fails normally ends the test and closes the browser. With **Pause on failure** (Browser & artifacts here; the **Debug** button next to **Run** in the Generator, or a tick in **From step...**) the test **waits** instead, with its browser, the page as it was, and everything it saved earlier (`DICT` values, the login) still alive. The run shows **Paused: waiting for you**, with the step and field that failed, the error, a picture of the page, and:

| Button | What it does |
|---|---|
| **Open test case / Open page** | Jump to the Generator to fix the test case or the page (the field is filtered for you). Save the file. |
| **Continue in Studio** | Opens the Generator's Studio on this paused browser (Chromium browsers, not in Lite). Capture the next pages from where the test stopped, so you do not run steps 1 to N again for every page: pick elements, run each step on the live page, save the page, and its steps are **inserted into this test case** after the paused step. Stay in the Studio to capture the next page. The steps you captured have already run in this browser, so when you are done press **End the test** instead of resuming. |
| **Run '<field>' again** | Reads the test case, pages, common actions and reusable tests from disk again, runs the failed field again, and carries on, in the same browser. Fields before it do not run again. |
| **Run the step again** | The same, from the step's first field. Fields that clicked or submitted something run twice. |
| **Jump to step** (type the step number, then **Continue from this step**) | For when you did some steps **by hand** in the paused browser. The test leaves out every step before the number you typed and carries on from that step, in the same browser. Example: pause before step 5, do steps 5 to 9 yourself, type 10 and press **Continue from this step**. The number is the step's number in the test case (the one in the title: "Paused before step 5"), and the box starts at the next step. It works at a stop before a step and after a failure; the step you choose is not stopped at again. It is not offered while the sign-in is paused. |
| **Skip this field** | Leaves the failed field out and carries on with the next. |
| **End the test** | The failure stands: the test fails as usual and the browser closes. |

**Signing in pauses too.** If the sign-in before the first step fails (for example `logged_in_check` is missing from `systemData.json`), the run waits with **Try signing in again**; `systemData.json` and the sign-in steps are read again.

**Waiting fast.** A run with Pause on failure waits 30 seconds for a missing element, like any other run. To pause sooner, set `AUTOPLAY_DEBUG_FAST_FAIL_MS` (milliseconds); a page slower than that then pauses although a normal run would pass. When it pauses, you decide what to do from there.

**Step through.** Type step numbers (`3,5`) or `all` in **Pause before steps** (Control), tick **Pause before every step** in *From step...*, or choose **Step through** in the test case's **More** menu. The test waits *before* those steps: **Run this step**, **Skip this step**, **Run to the end** (no more stops), **Jump to step** (carry on from a later step after you did the steps in between by hand), or **End the test**. Edits you save are read again before the step runs.

**Saved values.** The paused panel lists what the test has saved so far (`DICT.InitAppID` and the like). Names that the steps still to run read and nothing has saved are listed first, ready to fill in. Change a saved one and press **Save**, or add one that is missing, then go on: the next steps read the new value. To check an application ID between the two parts of an end-to-end test, type the number of the second part's step in **Pause before steps**. To run the second part by itself, pause before step 1 and add the value it needs. Passwords and tokens are not listed.

**Fix on the live page** (Chromium browsers: chrome, msedge, chromium). The paused browser is looked at in place, on this machine only, without moving the page:

- **Check '<field>'** says what the field's current locator matches on the page as the test left it, with the matches outlined.
- **Suggest fixes** ranks elements of that page that could replace it; **Use** writes the new locator to the page file.
- **Click the picture** to pick the element the test should have used: it finds the most reliable locator for it. **Use this for '<field>'** replaces the field's locator, or **Add it and run again** adds it to the test as a new field *before* the failed one (name, action and value are asked) and runs again. The page and test files are saved with the same checks as the Generator's save, so a file someone else changed meanwhile is refused, not overwritten.

**While paused you can also** **Save state here** (the browser as it is becomes the start point for *Run from step N*, even after the run ends; it holds whatever the step had already done), see **how long it will wait** and **Keep waiting** in the last 5 minutes, and see **which files were saved since the pause** (the ones the run will read again).

**Runs that paused are not clean results.** They are left out of trends, flaky detection and comparison with the previous run, and marked *debugged* in History. **Control follows a run you started from the Generator** by itself when the run it shows is over.

What a fix can change while paused: page files (locators, fields), the test case's steps and form data, common actions, reusable tests. It cannot change `.env` values, logins, browser settings (headless, size, slow-mo) or the framework's own code: those need a new run. If the edited file cannot be read (half-saved JSON), the panel says so and the run keeps waiting. If you change the steps *before* the failed one, the resume point may not match: use **Run the step again**. If **Headless** is on there is no browser window, only the picture; turn Headless off to look and click in the browser.

Limits: it runs one test at a time (Parallel workers must be 1), on this machine only (not a remote runner), and only for runs you start yourself in the app: schedules, monitors, pipelines, the REST API and `.env` can never turn it on, and it is never saved by **Save as defaults**. A paused run holds the run slot, so other runs queue behind it. It waits up to 30 minutes (`AUTOPLAY_DEBUG_TIMEOUT_MINUTES`), then ends the test as failed; closing the browser window, or **Cancel**, ends it too. A run that paused is not a clean result: it is marked in its log and `run.json` (`debug_pauses`) and a pass after a fix is a pass of the fixed test.

## Clear all

**Clear all** (top bar, on every tab) deletes everything previous runs left behind so the next run starts clean. It first lists what will go and what stays, and you confirm. It needs the delete permission, and it is written to the Activity trail.

Deleted from disk, not only hidden:

- every finished run's folder under the runs folder: console log, results, report, screenshots, traces and saved states for *From step* (so a saved state is gone too), and its entry in History, Control and the Generator (the run shown under a test case's toolbar);
- leftover run folders no run owns (for example from a crash). Only folders named like a run and holding a run's files are touched;
- the suite's own files: `<workspace>/logs/automation.log*`, `logs/context_log_*.json`, and `reports/videos`, `reports/downloads`, `reports/screenshots` and `reports/traces` in the app's folder.

Kept: your tests, pages, data sets and input files (`Data/`), `.env` and settings, saved logins and the secret store, users and API tokens, the audit trail, schedules, monitors, release packs, quarantine and heal decisions, edit history, source code and dependencies. A run that is queued or running is kept with its folder, and the shared logs, videos, downloads, screenshots and traces are left alone until it ends, because a running test writes to them.

When it finishes, a message says how much was deleted and lists any file it could not delete (for example one another program has open) with the reason. A run whose folder could not be removed completely stays listed in History; close what uses the file and run Clear all again.

The **Delete run…** button next to **Report** still deletes just the run on show, or every finished run, without touching the shared files.

**Run strip.** While a run is going the top bar shows it on every tab (*Running 2 of 4 · SMOKE/dev*, *Paused: a test needs you*), and when it ends it stays with its result (*Failed: 2 of 4 tests*) until you open it (one click goes to Control) or dismiss it. It is hidden on Control, which shows the run in full. The first Tab stop on any page is **Skip to main content**.

Only one run at a time is allowed by default, because local runs drive real browser windows.

## Run one test from the Generator

In **Generator → Test cases**, the **Run** button runs only the open test case (on its environment, with the browsers, options and typed logins this tab shows) and shows the run right there, without leaving the test case: **Open in Control** shows the same run here.
