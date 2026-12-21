# Generator Tab

Edit the workspace JSON directly from the browser. Pick a **System** at the top; it applies to both editors.

Every editor has a **Form / JSON** toggle. The form covers the common keys; the JSON view shows and edits everything. Keys the form does not know are always kept.

## Test cases

1. Select a test on the left (search filters by ID, tags and file), or click **+** to create one in an existing or new file.
2. Edit ID, system, env, module, tags and description.
3. Add steps:
   - **+ Page** - runs a page object. Add form fields underneath.
   - **+ Common action** - runs shared steps from `Tests/com`. Optional **Override** `screen|field|value`.
   - **+ Reusable test** - runs another test case in its own browser context.
4. Reorder with the arrows, duplicate or remove steps.
5. **Check** lists problems, **Save** writes the file, **Run** runs just this test, **Debug** runs it and keeps the browser open if a step fails, **From step...** runs part of it. Less frequent actions are under **More**: go back to the saved version, the file's history, the test case's timeline, copy as a new test case, quarantine, the step format, and delete.

A line under the toolbar says how a run from here will go (*Runs on dev in chromium, headless (no window), using the settings on the Control tab*) with **Change in Control**. **Run**, **Debug** and **From step** use the browsers and Browser & artifacts options shown on the Control tab at that moment (what you changed there, saved or not), so a run from here goes the way a run from Control would. The pause options are the exception: they come from the Debug button, not from the Control toggles. Where the Control tab sets nothing, the saved defaults in `.env` apply.

**Problems.** *Errors* (they block saving) are listed first and stay open; *warnings* (saving is allowed) are folded. A problem that names a step has **Go to step N**. A refused save leaves its reasons in the list.

**Your place and your work.** Leaving the Generator for another tab and coming back leaves the section and the open test case or page as they were; after a reload the browser reopens what it had open last. A reload or closing the tab with unsaved changes (in a test case, a page, a data set or a common action) asks first.

**Debug** (next to **Run**) runs the open test case and, if a step fails, keeps the browser open: fix the test case or a page here, save, and resume in the same browser (see *Pause on failure* in the Control tab help).

**Run** (and **From step...**) run only the open test case, on its environment with the browsers, options and typed logins the Control tab shows, and show the run right here under the toolbar: its status, each result with where it failed, **Details** (screenshot, DOM, trace, log), the last lines of the console, **Cancel** while it runs and **Report** when it is ready. You stay on the test case to fix it and run it again. **Open in Control** shows the same run on the Control tab; the Control tab's own test selection is not used.

### Form fields on a page step

Each row is a field, an **action** and (for some actions) a value. The action menu offers only what fits the field:

| Action | Saved as | Meaning |
|---|---|---|
| Fill / Select option | `"value"` | Types or selects this value. |
| Choose option | `"No"` | For a field whose locator has `{value}` (see below): the test says which option. |
| Click, Double-click, Hover, Check | `"click"`, `"dblclick"`, `"hover"`, `"check"` | Does that to the field. |
| Generate a value | `null` | Uses the field's `autoGen` rule on the page (buttons and checkboxes just click). |
| Verify text | `{"type": "confirmtext"}` | Checks the field's text against `contains` on the page. |
| Press key | `{"type": "keyboard", "value": "Enter"}` | Sends a key. |
| Wait (seconds) | `{"type": "wait", "value": "2"}` | Pauses. |
| Custom (JSON) | `{...}` | Any other explicit action. |

Picking a field starts it with the natural action (a button as **Click**, a text box as **Fill**, a `{value}` field as **Choose option**). The **{ }** button next to a value inserts `ENV.NAME` (a `.env` variable, name only) or `DICT.name` (a value saved earlier in the test). The small box at the end repeats the action N times (`name|ELoop(N)`); to use the same field twice in a step, repeat it as `next`, `next|`, `next||`. **+ All page fields** adds the fields of the page that are not on the step yet, one answer for each Yes/No question (see below): clicks as **Click**, text fields as **Generate**.

**Yes/No questions.** A question answered by clicking Yes or No is two fields on a page (`Franchise_Yes`, `Franchise_No`). In a step they show as one row, **Franchise** with a **Yes | No** choice, and **+ All page fields** adds one of the two (No). The step keeps the same entry as ever (`"Franchise_No": "click"`); the choice only changes which of the two it names. A pair is two fields named `<Question>_Yes` and `<Question>_No` on the same page.

The files keep the same JSON as before; the menu is only a clearer way to write it.

**Open page** (the arrow icon on a page step) jumps to that page in the Pages tab.

**Occurrence (index)** appears on page steps whose page has fields marked `indexed`. It lets one set of fields serve a repeated section: the second row, the second principal. See *Form Data and Page Mapping* for how to set it up.

### Run from a step

For a long flow, debugging step 90 should not mean repeating steps 1 to 89. **From step...** (next to **Run**) runs part of the test case, starting the browser in a saved state:

- **From step / To step** pick the range. Steps are the top-level steps of the test case (a common action is one step).
- **Saved state after step N-1** starts the browser as it was after the step before: cookies, local and session storage and the page address. It signs in only if that session has expired, opens the saved address, and runs from step N. The option appears once an earlier run saved that state.
- **Sign in, then open this URL** (prefilled from the step's page) and **Sign in only** start fresh when no state is saved.
- **Save the state after each step I run** makes the run write those states, so the next run can resume from any step it passed. Run the whole test once with this ticked (From step 1) to create them.

The state is what the portal keeps in the browser or on its own server (a session, a saved draft). It cannot restore text typed into a form that the portal has not saved yet, so a flow whose progress lives only in the page cannot be resumed this way: start the step from a URL instead, or split the flow so each step ends where the portal saves.

Saved states contain session cookies. They stay in the run's folder, are never served by the web app, and are deleted with the run (History > Delete). The newest run's state is used for each step. Under the hood these are the run options `runFromStep`, `runToStep`, `resumeCheckpoint`, `startUrl` and `saveCheckpoints` (one test case only), which the run API accepts as well.

### Check (validation)

Warnings do not block saving:

- page not found in `Pages/<SYSTEM>`
- field not on the selected page
- a `{value}` field without the option to choose, or a step `index` on a page with no `indexed` fields
- common action or reusable test not found
- no tags (the Control tab cannot run it) or no steps

Errors (missing ID, malformed steps, the same field twice) block saving.

## Data sets

A **data set** keeps the values a test types in one file (`Data/TestData/<name>.json`) so a test case can run against many sets and the test itself holds no addresses or numbers. The **Data sets** tab edits them:

- **+** creates a file; the list shows how many sets each has and which test cases use it.
- The grid has **one row per set and one column per key**. The **defaults** row applies to every set; an empty cell falls back to it. **+ Set**, **+ Column**, duplicate and remove work on rows and columns; **Form / JSON** switches to the raw file. Values are text.
- **Export** (download icon) saves the file as CSV, which opens in Excel. **Import** (upload icon) replaces the sets and columns with those of a `.csv` or `.xlsx` file: the first row holds the keys, the first column the set names, and a row named `#defaults` the default values; an empty cell means *not set here*. Nothing is written until you click **Save**. Excel numbers are read as written (a zip code with a leading zero should be formatted as text in Excel, or it is already lost there).
- In a test case, choose the **Data set** (below the ID row of the editor). The value menu (the **{ }** button next to a value) now offers *From the data set*, which writes `DATA.<key>`. **Check** warns if a file is missing, a `DATA.` key is not defined in every set, or the steps use `DATA.` values with no data set.
- The test case then runs once per set, as `TC-1[austin]`, `TC-1[dallas]`; each shows as its own result. A missing value stops the run with a message naming the set.

Details, including what a reused test or common action sees, are in *Form Data and Page Mapping*.

## Recorder

Record a test by clicking through the site instead of writing locators by hand. It is **off by default**: turn on the **Recorder** switch next to the section tabs (saved as `recorderEnabled` in `.env`), then click **Record**.

1. Pick the environment and start URL (the system's `base_url`), optionally starting logged in from `Data/session.json`, and click **Start recording**.
2. A Chromium window opens on this computer. Click and type through the flow, then close the window.
3. Review what was recorded: the fields (locators), the step's form data and any warnings, then pick a page (a new one, or an existing page to add fields to; fields with the same locator are reused) and a test file, and **Save page and test case**.

The whole recording becomes one page step; a field used again gets a pipe suffix (`q|`).

### Smart capture (the default)

**How to record > Smart capture** records with the full picture of every element you touch, so the test still finds it on the next run. At the moment of each click or entry the recorder notes the element's id, `name`, `data-testid` (also `data-test`, `data-cy`, `data-qa`), your site's ID attribute, `aria-label`, label text, placeholder, role and text, and every locator that could find it with how many elements that locator matches right then. It keeps the most stable one that matches **exactly one** element:

| Order | Kept as | Example |
|---|---|---|
| 1 | the site's own id attribute (found on the page) | `[data-automation-id='app_form_TaxPaid'] button:text-is('No')` |
| 2 | a test id | `[data-testid="phone-number"]` |
| 3 | a fixed id | `[id="email"]` |
| 4 | `name` (with the value for radios and checkboxes) | `input[name="contact"][value="phone"]` |
| 5 | `aria-label` | `input[aria-label="Search"]` |
| 6 | the label, matched exactly | `internal:label="Name"s` (does not also match *First name*) |
| 7 | the placeholder | `input[placeholder="Email address"]` |
| 8 | a button's or link's text, exactly | `internal:role=button[name="Continue"s]` |
| 9 | its place inside an element with a fixed id | `#billing > button` (two *Save* buttons on the page) |

- **Generated ids are never used**: ids with long numbers or hashes, framework prefixes (`mat-`, `mui-`, `ember`, `j_idt`, `react-select-`...) or React's `:r1:` change on every page load, which is the usual reason a recorded test fails the next day.
- **Field names come from what a person sees**: the label, `aria-label`, placeholder or `name` (`firstName`, `emailAddress`, `stateSelect`, `saveButton`), not from the locator.
- Clicks that only focus a text box are dropped; checkboxes and radios are recorded as *check*; a select records the option you picked; Enter is recorded as a key press; a value typed again before leaving the field keeps only the last value.
- A field it could only locate by its position on the page, or with an index, is listed in a warning to check before saving.
- What each element looked like is saved as its **locator profile** (`Data/locatorProfiles/<SYSTEM>.json`), so self-healing can find it from the first run if the page changes later.
- Password fields are never read, and passwords, PINs, one-time codes and tokens are not saved: the step gets `ENV.<FIELD>` instead (for example `"password": "ENV.PASSWORD"`) and the review says which key to add to `.env` (or the secret store). A user name is kept as typed.

**Playwright codegen** (the other choice) keeps the locators codegen writes, as before; an `exact=True` locator now stays exact.

### Multi-screen flows (wizard mode)

For a long flow with a "Save & Continue" button on every screen, open **Multi-screen flows** in the Record dialog:

- **Split into one page per screen** - a click on one of the listed buttons (default: `Save & Continue`, `Save and Continue`, `Next`, `Continue`, `Submit`) ends the screen. Each screen becomes its own page and its own `screen` step, so the report names the screen that failed and each page stays small. Only the first page navigates (it gets the start URL); the others pick up where the previous screen left off. Button names are matched exactly (case-insensitive), so a `Next month` button does not end a screen. Name each page in the review before saving; names that already exist get the new fields merged in.
### The site's own element ids (found for you)

Many applications put their own identifier on elements, for example `data-automation-id="app_form_Zip"` or `data-qa="checkout-pay"`, often with the same prefix on every value. Locators built on it are the most stable ones a site offers. **You do not need to know or type it**: smart capture and **From page** look at the page and take a `data-*` attribute to be the site's id attribute when at least three elements carry it, nearly all of its values are different, and they are not generated (long numbers, hashes). One whose name says it is an identifier (`id`, `key`, `qa`, `test`, `cy`, `e2e`, `auto`, `hook`, `ref`, `field`...) is preferred. The prefix every value shares, up to a separator (`_ - . :`), is left out of the field names (`app_form_Zip` becomes `Zip`). The review says what was found. Several choices inside one marked element (Yes / No) are named after both (`TaxNotPaidNo`).

**Advanced: override what is detected** lets you name the attribute and the prefix yourself; that is also how to give them to **Playwright codegen**, which cannot detect them.

Check the fields and locators in the review: the recorder can only turn into fields what codegen writes. Not converted: assertions (`expect`), actions inside iframes, and later navigations (they are reported as warnings). Values typed into fields that look like passwords or codes are **not saved**; use `ENV.<KEY>` values instead.

The recorder only works when the web app listens on this machine (`AUTOPLAY_HOST=127.0.0.1`), because the browser opens where the app runs.

## Pages

The page list has a **Folder** filter when the pages sit in more than one folder, and the test list has one for the suite's folders; the test list shows each test's description under its ID. A page name that two files share is flagged: a screen is found by its file name alone, so a step that uses it fails (naming both files) until one of them is renamed.

1. Select a page on the left, or **+** to create one (optional folder). The list shows how many tests and common actions use each page (**Used by**).
2. **Page settings**: `path` (added to the system base URL) or `fullpath` (absolute URL) to navigate on entry; title check; error locators / texts.
3. **Fields**: name, type, locator, index and autoGen rule. **{ }** edits all keys of a field (role, name, nested, tableId, waitForNewTab, picker, ...), including **indexed**. Use the filter on large pages. A field that no test uses is shown in italics.
4. **From page** scans the live page and proposes fields (see below).
5. **Components**: the shared components the page uses (a header, an address block defined once for many pages), and **Shared component** to let other pages use this one. See [Shared page components](../framework/page-components.md).

Page names must be unique within a system; the list marks duplicates (the last one loaded wins at run time).

**Used by** (under the page title) lists the tests that use the page; click one to open it.

### Maintain: rename and tidy

The **Maintain** menu works on the whole page and the tests that use it:

- **Rename page...** renames the file and updates every `screen` (and `override`) that names it, in tests and common actions.
- **Rename a field...** renames it on the page and in every step that uses it, keeping pipe suffixes.
- **Move fields into a component...** moves the chosen fields into a new shared component that the page then uses; their names stay, so no test changes.
- **Tidy up this page...** finds fields that are exactly the same (merged into one, with `name`, `name|`, `name||` in the steps that used several), fields no test uses (removed), redundant `autoGen: "click"` on buttons, links, checkboxes and radios, and fields that differ only by `index` (a hint to use `indexed` and a step index).
- **Check all locators on the live page...** opens the page once in headless Chromium and resolves every field the way a run does: *found*, *not found*, *hidden*, *several matches* (set `index`), *index too high*, or *not checked* (fields whose option comes from the test, table cells, nested chains, `DICT.`/`ENV.` values). Problems are listed first; **Problems only** can be turned off. It checks what is in the editor, saved or not. After a site change it turns "the nightly run failed somewhere" into a short list. A page you reach by clicking through earlier screens shows its later fields as not found or hidden: that describes the page as loaded, not always a broken locator.
- **Suggest fixes** (in that dialog, when fields are *not found*, *hidden* or *index too high*) scans the live page and ranks the elements that could replace each one, by what the field still says: its name, its old locator (a renamed id such as `#zip-code` → `#applicantZipCode` scores high), its label, placeholder or text, and its type. Up to three suggestions per field are listed with a score and the reason; elements a working field already uses are left out. **Use** puts the locator into the field in the editor (type, autoGen and the other keys are kept); nothing is saved until you click Save. A field with no good match says so. Treat a suggestion as a lead to check, not a fix: a redesign can move a label to a different field.

Rename and Tidy each ask you to **Preview** first: it lists the files that would change and writes nothing. **Apply** then changes all of them, or none: if a file changed on disk since the preview, or a write fails, every file is left as it was. Save or revert your edits before using it. Renaming or deleting a used field by typing in the field list does not update tests; Save warns you.

### From HTML: build the fields and the first step from pasted HTML

**From HTML** (next to **From page**) needs no browser and no login. Paste the page's HTML (`tools/compact_html.py` shrinks it) and **Build**:

- the fields, as a person would write them: a Yes/No question as `Question_Yes` and `Question_No` (clicked through their labels), checkboxes through their label, a date picker typed key by key with a date rule, a split SSN as three fields, a date in three selects, an upload as its "Choose a file" label, a list of radio options one field each, a table of records as one field that picks a row by its text;
- names and locators from the site's own id attribute, and an autoGen rule where the label says which fits (checked against the placeholder: an EIN with no hyphen in its placeholder gets digits only);
- two steps: what the page requires, each question answered No; and every question answered Yes with what that reveals filled in. What the page hid when it was captured (`data-hidden`) is named with the question that probably reveals it (assumed from the page order).

Tick **Add** for the fields to put on the open page and **Step** for the fields in the first step; the names can be changed, and the steps follow. **Add steps to the open test** appends the first step and the common action that moves on to the test case you have open (save the page first, so the step can find it). Everything the builder could not decide is listed above the fields: required fields no rule fits, a list with Add New links, a page without buttons.

**What the pages already have.** Build also compares the fields with every page of the system, in headless Chromium with JavaScript and the network off: a page's field is the same as a built one when its locator finds the same element in the pasted HTML, however either is written (`#id`, `label[for=...]`, a long `nth-child` path; a label counts as the control it labels). Then:

- A field the open page already has is marked **existing** with its name (`on applicantInfoQuestionsPage as AppInfoQuestion3`): it is not added again, and the steps use its name and its own value (a click, or `null` when its autoGen gives the value). Only the new fields are ticked to **Add**; a new field whose name is taken gets a number.
- When the HTML is another page (its title, else the most fields found), a line says so with **Open <page>**: it opens that page and builds again there.
- The page's fields that are on the HTML but were not built from it (a Save & Continue the page already has, for example) are listed under **Also on <page> and in this HTML**, ticked for the step when they move on: the step then ends by clicking it instead of the common action.
- A field that is also on other pages says `also on <page>.<field>` (a candidate for a shared component).
- An existing field that holds its element by its place in the page (`nth-child`, a long `>` chain, an indexed XPath), when the HTML gives a sturdier locator, offers **Replace its locator** (off): ticked, the field keeps its name and settings and gets the new locator, so no test changes.

**From a test case.** **From HTML** in the test case's Steps does it all from there: paste and Build, check the **Page** it found (or pick **New page...** with a folder and name), then **Add step to this test**. The step is added with the page's existing fields and the new ones are added to that page (opened in Pages, not saved): Save the page and then the test.

How a site is built is a profile of data, not code. The built-in **OPA** (Oracle Policy Automation) profile (`data-attributeid`, `boolRadioY_`, `label.radio_label`, `hasDatepicker`, `fileUpload_button`) is used when the HTML looks like that site; change it, or add one for another site, in `Data/pageConventions.json`:

```json
{"*":    {"required_class": "mandatory"},
 "MYSYSTEM": {"autogen_by_label": [["\\bnickname\\b", "name"]],
              "buttons": {"save & continue": "Save and continue"}}}
```

`"*"` applies to every system, a system's entry wins over it, and both win over the built-in profile. A list replaces the built-in list (copy the entries you want to keep); an object is merged key by key. The keys are `id_attribute`, `name_strip`, `required_class`, `hidden_attr`, `hidden_classes`, `yes_no`, `radio_label_class`, `checkbox_label_class` (several classes separated by spaces), `datepicker_class`, `upload`, `split_inputs`, `parts`, `date_autogen`, `time_autogen`, `datetime_autogen`, `autogen_by_label`, `buttons`, `default_common_action`, `test_id_attrs`, `unstable_ids`, `locator_attrs`, `section_title_classes`, `button_fields`, `forward_buttons`, `link_fields`, `icon_fields`, `nav_markers`, `loader_markers`, `grid_role` and `grid_action_class`. A file with a mistake is reported and the built-in profile is used.

The built-in **Angular** profile is used when the HTML has `ng-version`, `_ngcontent-` or `formcontrolname` (Angular with Kendo UI or Angular Material, as the LEAP screens are built):

- **Names and locators.** A field is located by its `formcontrolname`. Ids the libraries generate (`k-<uuid>`, `mat-mdc-checkbox-3`, `datepicker-1`) are never used; a test id (`data-testid`, `data-test`, `data-cy`, `data-qa`) wins over everything, then `name`, a fixed `id` and `aria-label`. A box with only a label before it (`<label>Status</label> ... <input readonly>`) is located from that label: `xpath=(//label[normalize-space()='Status'])[1]/following::input[1]`. The same label in a second section is named after the section title (`h2`-`h6`, `legend`, `.form-title`, `.card-header`).
- **Read-only values** (`readonly`) are fields of kind *readonly*: there to be read and checked, never typed, never in the step. Disabled controls and what the page hides (`hidden`, `.d-none`) are left out of the step too.
- **Dropdowns.** A component dropdown is a `dropdown` field: the step gives the option's text, `"QueueDropdown": "Renewal"` (or `"index=0"`, `DICT.KEY`, `ENV.NAME`). A Kendo DropDownList or Material `mat-select` is opened with a click; a box you type in (Kendo ComboBox, AutoComplete, MultiSelect, an `aria-autocomplete` input) is typed to filter; then the option is clicked in the popup. A MultiSelect (or `aria-multiselectable`) takes several options, `"A|B"` or a list, and the list is closed after. A native `<select multiple>` takes a list: `"Languages": ["en", "fr"]`. A switch (`role="switch"`) is a click; each tab of a tab strip (`role="tab"`) is a click field named `<Text>Tab`.
- **Grids.** A Kendo grid gives, per filterable column, a filter field and its operator dropdown (`IDFilterOperator`: "Is equal to"), a select-all box, and a field per column for the first data row's cell. What is done to one row among many is found by a cell whose text is exactly the step's value: the row picker (`"SelectRow": "DICT.InitAppID"`), the record's link (`IDLink`), every action icon and status icon seen on any row (`"Edit": "DICT.InitAppID"` clicks `.k-grid tr:has(:text-is('<id>')) [title='Edit']`). The whole cell must match, so `NA-0081-23-1` never picks `NA-0081-23-140537`; when several rows match, the first is used (`index` 0). A row is found by two cells with `"Edit": "Albany && High"`, and several rows are ticked with a list: `"SelectRow": ["DICT.App1", "DICT.App2"]` (one click each). Filter the grid first (or page to the row) when the row may not be on the first page. The pager gives `FirstPage`, `PreviousPage`, `NextPage`, `LastPage`, `GoToPage` (`"GoToPage": "3"`) and `ItemsPerPage`. With several grids on a page, each grid's fields are named by the grid (`FeesInformationLicenseName`, `DocumentGridView`) and carry `"within"`: the grid they belong to, so the field's own locator stays short and every field of one grid is looked for only inside it. The grid is held by the first of: a component of the site's own that holds only it (`app-document-grid .k-grid`), a fixed id on the grid or an ancestor (`#fees-grid`, `#fees .k-grid`), the section title just before it (`xpath=//*[normalize-space()='Fees Information']/following::kendo-grid[1]`), a column only it has (`.k-grid:has([role='columnheader'][aria-label='License Name'])`), its position (`:nth-match(.k-grid, 2)`). To point a field at another grid, change only its `within`; `within` works on any field, not only grids. `CUSTOMFIELD_SEARCHREFRESH`, `CUSTOMFIELD_SAVEFIELD` and the other custom fields that name a field keep to its `within` too, and the locator check (Check, Locator health) looks inside it; a row field is checked against every row. A grid that had no records when captured gives only its filters, and says so.
- **Links and icons.** A link outside the navigation and the data tables is a `link` field (`NewApplication`); an element with a `title` and no text (an Edit pencil, a sidebar entry) is a click field (`BusinessEditIcon` - repeated ones are named by their section and held by `index`).
- **Navigation.** The header menu (`nav`, `header`, `app-header`, `.navbar`) is left out and counted in a note: it is the same on every screen, so it belongs in one page of its own (`Misc/DashboardNavigation`).
- **Dialogs.** Buttons in a dialog (`role="dialog"`, `<dialog>`, Kendo and Material dialogs, `.modal`) are held by the dialog (`DialogYes`) and never taken as the forward button. A dialog is only in the HTML while it is open: an empty dialog host is reported, so capture the page with it open.
- **Title check.** The page heading (`h1.page-header`, or the page's only `h1`) becomes `titleLocator` / `titleContains` (the text before a colon, so "Application Details: <record>" checks "Application Details"); **Add selected fields** sets it when the page has none, and the run then waits for the right screen before it fills anything.
- **Dates and masks.** A native `type="date"` box gets an ISO date (`%Y-%m-%d`), set at once. A Kendo DatePicker / DateRangePicker or Material date picker is typed key by key with a date (`date_autogen`), a TimePicker with a time (`time_autogen`, `03:30 PM` style), a DateTimePicker with both (`datetime_autogen`). A masked box (`kendo-maskedtextbox`, `mask`) is typed key by key.
- **Uploads.** A file input is a `document` field (`[formcontrolname='file']`); a Kendo Upload's hidden input, whose id the library generates, is held by its component and position (`kendo-upload input[type='file']`, `index`) and named by its section (`DocumentsUpload`).
- **Buttons** become fields (`button:text-is('Download PDF')`, `input[type='button'][value='Next']`), and the main step ends by clicking the forward one (`forward_buttons`, in order: Save & Continue, Next, Continue, Submit, Save).
- A page with a loading indicator (`app-loader`, `k-loading-mask`, a Material spinner) says to start the step with `CUSTOMFIELD_WAITWHILELOADING`.

### From page: add fields by scanning

**From page** opens the page in headless Chromium on this machine and lists the buttons, inputs, links, checkboxes and menus it can see, with a proposed name, type and locator for each. Locators are checked with the same rules a run uses; one that matches several elements gets the `index` of the element it was proposed for. If the site marks its elements with an id attribute of its own, the scan finds it (see *The site's own element ids*): elements inside such a container are located through it, names leave out the prefix the values share, and several choices in one container (Yes / No) are named after both. **Advanced** overrides what is found. Tick what you want and **Add selected fields**; the page stays unsaved until you Save. Fields already on the page are marked and not added twice. Only what is visible is listed, and not elements inside iframes.

## Safety

- If a file changed on disk after you opened it (another tab, a teammate, `git pull`), saving is refused - click **Revert** to reload.
- Writes are atomic and keep the file's indentation.
- Leaving an editor with unsaved changes asks first.

## Edit history

Every save of a page, a test file or a data set keeps the version it replaces, in `.history/` in the workspace (git-ignored; the last 40 versions of each file). Click **History** in the editor (the clock icon for a data set) to pick a version, see what differs from the file now (red lines were removed, green lines added) and **Restore this version**. A restore is itself a save, so the version it replaces is kept and it can be undone the same way. It also brings back test cases you deleted (a test file's history covers all its cases). The first save of a file can show the whole file as changed when the editor re-indents it.

## Common actions

A **common action** is a list of steps that many test cases call by name (for example *login as applicant*): `{"commonAction": "login as applicant"}`. They live in `Tests/com/*.json` and the **Common actions** tab edits them:

- The list shows each action's file, number of steps and how many test steps call it. **+** creates one in a file of your choice.
- The editor shows the action's steps as JSON (`{"steps": [{"screen": "<page>", "formData": {...}}]}`), who calls it, and **Values a test can change**: every field of its steps, with the `override` text a test step uses to use another value for one call (`"override": "<page>|<field>|<value>"`; `"loop": N` repeats the call).
- **Check** reports errors that block saving (a step without a `screen`, `formData` that is not an object) and warnings (a page or field that does not exist in any system).
- **Rename** changes the name and every test step that calls it, after showing how many calls will change. The old versions of those files stay in **History**, which is also how you undo a change to an action.
- **Delete** is refused while a test calls the action.

