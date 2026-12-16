# AutoPlay team guide

## From a first test to a repeatable run

1. In Generator open **Workspace guide** for the selected system. The text download lists internal names, files, references, schedules and coverage. Review it before sharing. Counts are static analysis. Dynamic fields may appear unused.
2. Search **Pages → Locator library** by name or selector. Check the tests that depend on a field. Identical selectors on different screens can be intentional. Prefer roles with names, labels or stable test IDs. Insert a copy or a template, edit the placeholder and review the draft before saving. Inspect the existing healing suggestions manually.
3. In a test, use tag suggestions or keep typing custom tags. Bulk tags previews changes to one file and checks the version again on save. Preview data locally. Sensitive keys are masked, but arbitrary data can contain identifying information.
4. In Control select the environment, tags, browsers and tests. **Readiness** expands data variants, checks references and shows serial time from past runs. The optional endpoint check sends a HEAD request. A denial or timeout is inconclusive. The local memory limit is off by default. It only reduces workers, uses a 2 GiB reserve and estimates 1.5 GiB per worker plus 256 MiB each for video, tracing and step capture. Other processes and concurrent runs can invalidate that estimate. Start small.
5. Save a preset. Loading restores the selection for review. Tag-based selections follow new matching cases. A subset uses test IDs. Typed credentials are excluded. History presets use startup defaults for omitted controls. Ctrl+K opens the command palette where you can pin frequent destinations.
6. In History open **Run summary** and **Trends**. For grouped failures choose **Investigate**, compare the last passing evidence, and enter an owner and a short resolution. Never put credentials in notes. Use the existing quarantine workflow only after review. **Run failed tests** starts separate batches by browser and data variation. If the queue fills, check which runs started before retrying.
7. In the full edition, use Map to filter the most recent results by environment. Use Impact to review changed tests and critical journeys before launching a selection.

Preferences are per login. Local mode shares the local identity. Team notes and review requests are stored alongside the runs directory. Drafts stay in server memory, keyed to the browser, user and file version. Only the most recent 32 drafts under 500 KB are recoverable. A restart clears them. Save important changes.

## Scheduling and notifications

Open **Schedules → Calendar & queue** in the full edition. Forecast times use the server clock. Overlaps compare identical runner targets and use one minute without history. The first 100 starts are displayed. Missed starts are hints based on the latest recorded run and current cron. Confirm before running once. Administrators can move a waiting job next without interrupting running work.

Submit cron and tag changes for an existing schedule. A separate administrator with run access can approve, reject or roll back. This needs two signed-in identities. Editing the schedule file invalidates pending approvals and rollback. Resubmit after reviewing the current file. Existing direct edits remain available to schedule editors.

Use the existing schedule channels or run-finished automation for Slack, Teams or email. Set AUTOPLAY_NOTIFY_TRACES=1 in the server process only if the HTTPS report host enforces access controls and recipients should have trace access. Links are limited to available traces for the first three failures. Generic JSON notifications keep their original schema.

## Isolated CI jobs (full edition)

**Control → Readiness → Export CI workflow** downloads a new GitHub Actions file. It does not install a workflow. Review the Linux browser selection, credentials, test data, artifact permissions and retention before enabling it. The export uses the full matching tag set and headless CLI defaults with one worker per job. It does not copy Control overrides or secrets. Triggers are manual unless you provide a UTC cron. Browser binaries and pip downloads use separate caches.

For a local dry plan, from a Git checkout with a configured workspace, substitute your own system, environment and tags.

~~~shell
python -m webapp.ops plan --system GOOGLE --env dev --tags GOOGLE --parts 2 --independent --folder batch
~~~

Only confirm independence when accounts and data are isolated. Related cases and shared data sets stay together, which can reduce the number of parts. Add --base REVISION for an advisory impact list. Unknown changes retain the full selection. Use the existing Impact interface to run a reviewed subset.

Copy batch/plan.json to a separate checkout of the same commit for each part. Run one command per actual zero-based index, for example:

~~~shell
python -m webapp.ops run --folder batch --index 0
~~~

Gather the part-N directories under the original batch folder. Run the following command and open batch/index.html with all subdirectories intact.

~~~shell
python -m webapp.ops combine --folder batch
~~~

Exit codes are 0 for pass, 1 for test failure and 2 for missing or inconsistent results. Preserve reports as private artifacts. Use a fresh folder for each new plan. Existing workflows, CLI flags and runner defaults remain in effect.

## Getting more from the team tools

- **Suggest tags and environments** ranks reusable tags by words in the test ID and description, tags used together, nearby cases in the same file and overall frequency. Apply only the tags you need. Existing tags and custom entries stay in the draft.
- **Readiness** refreshes its local estimate every three seconds. It divides the CPU and memory allowance across comparison environments and caps the suggestion at the number of executions per environment. Accepting a suggestion changes the Control form. The separate automatic limit can only reduce workers at launch.
- **History** shows the first eight causes inline. On larger runs search all causes and open the selected group. Compare earlier failures and passes for the same browser and data variant or open the wider test timeline.
- **Workspace guide** refreshes while open after in-app workspace changes and completed runs. Download regenerates the handover from disk, including recent status by environment and, in the full edition, journey owners. Review the names before sharing. No file is published automatically.

## Generator and Control workflow

1. In Generator open a saved case. Use **Focus layout** to bring the steps forward. **Review draft** compares
   the current structure with the saved file, lists static dependants and suggests similar cases by step
   targets and field names. Similarity is a hint, not evidence that two tests behave identically.
   Opening another case uses the usual unsaved-change prompt. **Review page** checks shared field impact.
   Dynamic references can be missed. Save still checks the file version.
2. **Preview run** shows the draft target and browser/data expansion. In Control use **Readiness** to check
   the selected run and comparison targets. Investigate unresolved references before launching.
   The previews are advisory and do not grant access or change runner settings.
3. Save a preset and star it for the command palette. **Quick repeat** compares current test IDs against
   IDs captured on save. Older presets may lack this baseline. Check browser and data variants separately.
   In local mode preferences belong to the shared local login. Loading a preset never starts the run.
4. **Work queue** lists active work. Pin a run to stop automatically following the next job. Turn off **Keep
   selected** to resume. **Execution monitor** uses the selected run. Timing comparisons match configuration,
   not input file contents. Free memory and disk sampling is optional, local only, every five seconds.
   Closing the monitor discards the samples. No scheduler or worker setting changes.
5. **Investigate failures** groups evidence. The first failure received can differ from the first failure
   in wall-clock order and is unavailable after restart. Compare with the last pass before inspecting a
   shared field. Review group retry before launching. If some batches were accepted, check their IDs
   before retrying outstanding batches.
6. Open **Workspace guide → Practice a repair** for a simulated exercise with no live execution.

The focus switch is temporary. History reads console tails on demand, leaving complete logs on disk.
Run `python -m tools.benchmark_workspace` to compare synthetic log retention and warm result projection
at 100, 1,000 and 10,000 rows. Projection excludes artifact discovery, history lookup, transport and rendering.
