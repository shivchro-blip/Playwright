# AutoPlay Lite

The small edition of AutoPlay for running tests that someone else wrote. Pick the system, environment and
tests on **Control**, press **Run**, watch the console and open the report and Allure when it ends.

| Section | What it is for |
|---|---|
| Control | Choose a system, environment and tests, press Run, follow the run live, open its report and Allure |
| History | Past runs, results, trends and re-runs |
| Generator | Look at and adjust test cases, pages, data sets and common actions (no Recorder, no Studio) |

## First time on a machine

1. Install Python 3.12 or newer (python.org) and tick "Add python.exe to PATH".
2. Double-click `setup.cmd` (creates `.venv`, installs the packages and the Playwright browser, and creates
   `.env`). Use it instead of `setup.ps1`: Windows refuses to run a downloaded .ps1 file directly.
3. Put the passwords your tests need in `.env` (never in a test file).
4. Put the shared test files in `workspace/` (`Tests/`, `Pages/`, `Data/`), keeping the folder layout.

## Every day

Double-click `start.cmd` (or the "Start AutoPlay Lite" desktop shortcut). The app opens at
http://127.0.0.1:8080.

## Run in a pipeline (CI/CD)

AutoPlay Lite has no command-line runner, REST API or scheduler of its own: your pipeline (GitHub Actions,
Jenkins, Azure DevOps ...) starts the tests and pytest runs them with the same engine as the Control tab.
`ci/github-actions-suite.yml` is a ready GitHub Actions workflow (on commit, on a schedule, and on demand with
choices): copy it to `.github/workflows/test-suite.yml` and change the lines marked `CHANGE`.

On any CI system, install and run:

```
python -m pip install --require-hashes -r requirements-lock.txt
python -m playwright install --with-deps chromium
python -m pytest tests/dynamic_test_suite.py -v --alluredir=out/allure-results --junitxml=out/junit.xml
```

Set these environment variables for the job (`.env` is not needed in CI):

| Variable | What it does |
|---|---|
| `systemConfig`, `envConfig`, `runTags` | System, environment and tags to run (the same choices as on Control) |
| `runTestIds` | Optional: only these test IDs, comma-separated |
| `browsers` | `chromium`, or `chrome`, `msedge`, `firefox`, `webkit` |
| `headlessMode` | `true` on a CI machine (it has no screen); `.env.example` has `false` |
| `AUTOPLAY_WORKSPACE` | The folder that holds `Tests`, `Pages` and `Data` |
| `username_env` / `password_env` names (`Data/systemData.json`) | Logins: set from the CI secret store |
| `runDir` | Optional: where failure screenshots, traces and logs go (upload this folder as an artifact) |

- The job fails when a test fails (pytest exits with 1). A quarantined test still runs, but its failure does not
  fail the job. Add `-n 4` for four parallel workers and `--reruns 1` to retry a failed test once.
- `junit.xml` works in every CI system. To read the Allure results as a report, install the Allure command-line
  tool on the runner.
- The site under test must be reachable from the runner: use a self-hosted runner inside your network for
  internal environments.
- Not in Lite: the Releases gate, change impact (`webapp.impact`), schedules, monitors, notifications, and the
  run folder with `report.html`. The pipeline's own triggers and artifacts take their place.

## For the person who maintains it

This folder is generated from the full AutoPlay repository: `python tools/build_lite.py` rebuilds it, and
`python tools/build_lite.py --check` tells whether it is up to date. Do not edit the code here; change the full
app and rebuild. `workspace/` is the only part that belongs to the team: a rebuild never overwrites it.
