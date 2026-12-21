# Helper scripts (the `tools` folder)

Small scripts for the people who write pages and tests. They use only Python, so there is nothing to install.
Run every command in PowerShell from the folder that contains `tools` and `workspace` (for example
`C:\path\to\playwrightweb`).

## `compact_html.py`: shrink a page's HTML before you share it

Pasting a whole page is slow and mostly noise. This keeps only what a page object (POM) needs: the controls with their
`data-attributeid` / `data-opaid`, labels, buttons, tables, and which parts are hidden. It drops scripts, styles, the
site menu, help-tip boxes and the framework's hidden inputs, shortens the long hash at the end of ids, and trims long
dropdowns (the selected option is always kept).

Copy the page HTML, then run:

```powershell
Get-Clipboard -Raw | python tools\compact_html.py - | Set-Clipboard
```

The short version replaces what was on the clipboard: paste it where you need it. Other ways to run it:

```powershell
python tools\compact_html.py                       # reads and writes the clipboard itself (needs Python's tkinter)
python tools\compact_html.py page.html             # reads a file, writes page.compact.html and copies the result
python tools\compact_html.py page.html --max-options 40   # keep up to 40 options per dropdown (default 12)
python tools\compact_html.py page.html --keep-chrome      # keep the header, nav and footer
```

Copy the form (or the popup's `modal-content`), not the whole page, to get the smallest result.

## `html_to_step.py`: the test step for a page, from its HTML

Give it a page's HTML (the whole page or the `compact_html.py` result) and it finds which page object it is and writes
the step with the fields that are on that HTML. Run it with the project's Python (it uses Playwright, with JavaScript
and the network off, to look each field's locator up in the HTML the same way a run does):

```powershell
Get-Clipboard -Raw | .venv\Scripts\python tools\html_to_step.py -
.venv\Scripts\python tools\html_to_step.py page.html                 # reads a file and copies the step
.venv\Scripts\python tools\html_to_step.py page.html --system LEAP   # default: suiteConfig's systemConfig
.venv\Scripts\python tools\html_to_step.py page.html --page applicantInfoQuestionsPage   # skip the search
```

It prints the step, for example:

```json
{ "screen": "applicantInfoQuestionsPage", "formData": { "appInfoQuestion1": null, "AppInfoQuestion3": null, "saveAndContinue": "click" } }
```

- The page is the one whose `titleContains` is in the HTML's title; with none, the one with the most fields found.
- A field gets `null` (its `autoGen` gives the value) and the page's submit button gets `"click"`. A field with no
  `autoGen` also gets `null` and is listed: put its value in the step.
- Left out, and listed under the step: fields that are not on this HTML, fields that are there but hidden (they
  appear after another answer), a second field for the same control or the same radio question, and the page's
  controls that have no field in the page object yet (add them to the POM to fill them).

The step only lists fields the page object already has; it never makes up locators.

## `capture_pages.py`: capture an application page by page, with no HTML to copy

For a long flow (an application with many "Save & Continue" pages). Instead of copying each page's HTML out of the
browser, you walk through the application once and the tool writes the page objects and the test steps as you go.
It opens a **visible** Chromium window; you sign in and move through the application yourself, so your credentials
never pass through the tool. It never clicks or types in the application unless you pass `--fill`.

### How to use it

Run it with the project's Python, from the folder that holds `tools` and `workspace`:

```powershell
python tools\capture_pages.py --system MYSYSTEM --folder Forms --code APP100 --test-id TC_MYSYSTEM_APP100_001 --url https://your-test-site
```

1. A Chromium window opens (on `--url` when you give one). Sign in and open the first page yourself.
2. On each page, answer its questions the way the test should: click Yes or No, tick the boxes. Leave the text boxes
   empty; the step uses generated data for them.
3. Press **Enter** in the terminal. The tool prints the page file it wrote and the step.
4. Click the page's own **Save & Continue** and repeat on the next page. If required fields stop you from moving on,
   start the tool with `--fill`: it then also fills each captured page with generated values (the page's own button is
   still yours to press).

At the prompt:

| Type | What it does |
|---|---|
| **Enter** | Captures the page as it is now. |
| a **name** | Captures it under that name (use this when a page has no heading). |
| **m** | The same page with more shown: after an answer reveals new fields, reveal them and type `m`. The new fields join the page object and that page's step, with no second step or second common action. |
| **u** | Undoes the last capture's steps (its page file is kept). |
| **q** | Quits and prints the `check_pom` command to run. |

### What it writes

| Written | Where |
|---|---|
| The page object | `workspace\Pages\<SYSTEM>\<FOLDER>\<FOLDER>_<PageName>.json`. A page that already exists (any folder under the system) only gets the fields it lacks; existing fields are never changed, and a field whose locator differs is reported. |
| The steps | `workspace\Tests\<SYSTEM>\MasterRegressionSuite\<CODE>\<TEST-ID>.json`: a new test case with the tags `[<SYSTEM>, <CODE>, "smoke", <TEST-ID>]`, or appended to the one that is there. |

The page name is the page's heading with the folder in front (`DOSNOTARY_ApplicantInformation`), the same in the file
name and in the step's `screen`, so a screen name says which flow it belongs to. Pass `--no-prefix` to use the heading
alone. The step holds no data:

- a required text box uses its autoGen rule (`null`); when no rule fits the label the tool picks one (a number, a year,
  a percent, a description or a word) and says so in a note;
- a required dropdown picks its first real option (`index=N`, skipping "- Select One -", "Select" and the value 0); a
  chooser of saved addresses picks "Other", because the saved addresses depend on earlier data;
- a list of records to pick from picks its first row;
- a Yes/No question or a checkbox is clicked as you left it (a question you did not answer is No; an unticked box is
  left alone);
- `Validate address` follows a page that has that button, then the page's common action (`Save and continue` unless the
  page has another button, such as `Submit application`).

Shortcut buttons such as "Use Physical Address" become fields of the page (never steps).

### What to check afterwards

- **The notes.** Every rule the tool guessed is listed with its field; change it in the page file when the field needs
  something else.
- **The last page's action.** A page without a button row gets `Save and continue`; check the final page's action
  yourself (it may be `Submit application`).
- **The result.** Run `python tools\check_pom.py workspace\Pages\<SYSTEM> workspace\Tests\<SYSTEM>\MasterRegressionSuite --strict`
  (the tool prints this command when you quit).

### What it leaves out

Only fields that are visible and editable at that moment are used, so read-only, disabled and hidden fields stay out
until you reveal them and type `m`. `--fill` does not choose a file for an upload (do that by hand). Fields inside
iframes and pages that are not forms (a page of buttons, a list to start from) are not captured; write those by hand.

### Options

| Option | Meaning |
|---|---|
| `--system`, `--folder`, `--code`, `--test-id` | Required: the system, the folder under `Pages/<SYSTEM>` for new pages, the test's folder and second tag, and the test case ID. |
| `--url URL` | Open this address first (otherwise open the application yourself). |
| `--module NAME` | The `module` of a new test case (default `licenses`). |
| `--prefix-steps FILE` | A JSON list of steps (for example the login steps, with `ENV.<KEY>` values) put first in a new test case. |
| `--fill` | Also fill each captured page with generated values. |
| `--no-prefix` | Name pages by their heading only (default: `<FOLDER>_<PageName>`). |
| `--workspace DIR` | The workspace (default: `AUTOPLAY_WORKSPACE`, or `workspace`). |

## `fix_legal_names.py`: clean legal-name test data

The default `legalName*` rules built names from `faker.name()`, which can add titles, suffixes, periods and
apostrophes and made long names that the portal's name check refused. This rewrites only those generators in your
`rand_gen_rules.json`: one first name and one last name (letters only) plus the legal indicator, for example
`CARLA SMITH LLP`. It covers `legalName`, `legalNameLLC`, `legalNameLLP`, `legalNameCorporation`, `legalNameLimited`,
`legalNameLtd`, `legalNameIncorp` and `legalNameInc`.

```powershell
python tools\fix_legal_names.py "C:\path\to\playwrightweb\workspace\Data\rand_gen_rules.json"
```

Your other rules, the address list and your spacing are left as they are. A backup is saved next to the file as
`rand_gen_rules.json.bak`, the file is not written if the result would be invalid JSON, and running it again changes
nothing. A line it cannot find is reported as `NOTE: ... add it by hand`. Restart any open run afterwards, because a
run reads the rules when it starts.

## `build_lite.py`: rebuild the AutoPlay Lite folder (for developers)

AutoPlay Lite is the smaller edition for people who only run tests. It is the same code, rebuilt into the
`AutomationLite` folder. Rebuild it after changing code, before you commit:

```powershell
python tools\build_lite.py             # rebuild AutomationLite
python tools\build_lite.py --check     # change nothing; exit code 1 when the folder is out of date
python tools\build_lite.py --reset-workspace   # also replace AutomationLite's workspace (it is kept by default)
```
