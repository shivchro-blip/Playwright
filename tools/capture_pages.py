"""Capture an application page by page: write each page's POM and the test steps for it, with no HTML to copy.

You sign in and move through the application yourself, in a visible browser. On each page, answer its questions the
way the test should answer them (Yes or No, tick boxes), then press Enter here. The tool reads the page as it is
now and writes:

  * the page object  workspace/Pages/<SYSTEM>/<FOLDER>/<FOLDER>_<PageName>.json  (an existing one only gets new fields)
  * the step         appended to workspace/Tests/<SYSTEM>/MasterRegressionSuite/<CODE>/<TEST-ID>.json

The step has no hardcoded data: required text fields use an autoGen rule (null), a required dropdown picks its
first real option ("index=N"; "Other" on an address chooser), a list of records picks its first row, a Yes/No
question or checkbox is clicked as you left it, and "Validate address" follows a page that has that button.
Only what is visible and editable right now is used, so a field a later answer reveals is captured by revealing
it and typing m (more shown on the same page): its fields join the page object and that page's step.

The tool never clicks, types into or submits the application unless you pass --fill, and then only fills the
fields of the step with generated values; you still press the page's own Save & Continue.

Usage (from the folder that holds `tools` and `workspace`, with the project's Python):
    python tools/capture_pages.py --system MYSYSTEM --folder Forms --code APP100 --test-id TC_MYSYSTEM_APP100_001
Options:
    --url URL            open this address first (otherwise open the application yourself)
    --module NAME        "module" of a new test case (default: licenses)
    --prefix-steps FILE  a JSON list of steps (for example the login steps) put first in a new test case
    --fill               also fill each captured page with generated values, so the flow can move on
    --no-prefix          name pages by their heading only (default: <FOLDER>_<PageName>)
    --workspace DIR      the workspace (default: AUTOPLAY_WORKSPACE or ./workspace)
At the prompt: Enter = capture this page, a name = capture it under that name, m = the same page with more shown
(adds the new fields to its step), u = undo the last capture's steps, q = quit.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "tools")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import compact_html  # noqa: E402
from webapp.services import html_page, page_conventions  # noqa: E402

GRAB_JS = """() => { const el = document.querySelector('#main-content') || document.querySelector('#controls-div')
                              || document.body; return el.outerHTML; }"""
STATE_JS = """el => { const c = el.control || el; const s = getComputedStyle(el); const r = el.getBoundingClientRect();
  return {visible: r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none',
          enabled: !c.disabled, readonly: !!c.readOnly, checked: !!c.checked}; }"""
OPTIONS_JS = "el => [...el.options].map(o => [o.value, o.text.trim()])"
ROW_PICKER = re.compile(r"tr:has\(label:has-text\('\{value\}'\)\)")
PLACEHOLDER_TEXT = re.compile(r"(?i)^-*\s*select")
DEFAULT_ACTION = "Save and continue"
PROMPT = "\n[Enter] capture  [name] capture as name  [m] more shown, same page  [u] undo  [q] quit > "
GUESSES = [  # a required text box no rule fits: (label pattern, rule), the first match wins
    (r"percent|%", "getIntBetween(1, 100)"),
    (r"\byear\b", "getIntBetween(2022, 2026)"),
    (r"number of|how many|total number|count", "getIntBetween(1, 6)"),
    (r"comment|explain|describe|details|reason", "desc"),
]
FALLBACK_RULE = "word"


@dataclass
class Settings:
    workspace: Path
    system: str
    folder: str
    code: str
    test_id: str
    module: str = "licenses"
    prefix_steps: list = field(default_factory=list)
    fill: bool = False
    prefix: bool = True  # page names start with the folder: <FOLDER>_<PageName>

    @property
    def test_path(self) -> Path:
        return (self.workspace / "Tests" / self.system / "MasterRegressionSuite" / self.code
                / f"{self.test_id}.json")


@dataclass
class Result:
    name: str = ""
    pom_path: Path | None = None
    steps: list = field(default_factory=list)
    added_fields: list = field(default_factory=list)
    notes: list = field(default_factory=list)


def screen_name(st: Settings, base: str) -> str:
    """The page's name as the test and the file know it: the folder first (DOSNOTARY_ApplicantInformation)."""
    if not st.prefix or base.startswith(f"{st.folder}_"):
        return base
    return f"{st.folder}_{base}"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def first_row(locator: str) -> str:
    """A list of records picked by a row's text becomes "the first row" (no data in the test)."""
    return ROW_PICKER.sub("tbody tr:first-child", locator)


def pick_option(options: list, label: str) -> str | None:
    """The generic choice in a dropdown: "Other" on an address chooser (saved addresses depend on earlier data),
    else the first option that is a real choice (not the "- Select One -" or "Select" prompts, not the value 0)."""
    if "address" in label.lower() and any(text.lower() == "other" for _, text in options):
        return "Other"
    for index, (value, text) in enumerate(options):
        if value not in ("", "0") and not PLACEHOLDER_TEXT.match(text):
            return f"index={index}"
    return None


def guess_rule(label: str) -> str:
    for pattern, rule in GUESSES:
        if re.search(pattern, label, re.I):
            return rule
    return FALLBACK_RULE


def live(page, cfg: dict):
    """(locator, state) of the one element a field's locator finds on the page now; state None when none."""
    loc = page.locator(cfg["locator"])
    count = loc.count()
    if count == 0:
        return loc, None, 0
    first = loc.nth(cfg["index"]) if isinstance(cfg.get("index"), int) and cfg["index"] < count else loc.first
    return first, first.evaluate(STATE_JS), count


def analyse(page, st: Settings, name_hint: str = "") -> tuple[html_page.PageDraft, dict, dict, list]:
    """The page as it is now: (draft, POM fields to write, step formData, notes). Nothing on the page is changed."""
    notes: list = []
    html = page.evaluate(GRAB_JS)
    try:
        html = compact_html.compact(html)
    except Exception as e:  # compacting is only to shrink; the builder can read the raw page
        notes.append(f"Could not compact the page ({e}); used it as it is.")
    profile, profile_notes = page_conventions.load(st.workspace, st.system, html)
    notes += profile_notes
    draft = html_page.build(html, profile)
    notes += [n for n in draft.notes if "Add New" in n]  # the rest is decided from the live page below

    fields: dict = {}
    form: dict = {}
    groups: dict = {}  # a Yes/No pair or option group -> [(field, state)]
    for f in draft.fields:
        cfg = dict(f.cfg)
        if f.kind == "row":
            cfg["locator"] = first_row(cfg["locator"])
        loc, state, count = live(page, cfg)
        if state is None or not state["visible"] or not state["enabled"]:
            continue  # not on the page now, hidden, or disabled: capture again once it is shown
        if count > 1 and not isinstance(cfg.get("index"), int):
            notes.append(f"{f.name}: its locator finds {count} elements; the first one is used.")
        if f.kind in ("text", "upload", "split") and state["readonly"]:
            continue
        if f.kind in ("choice", "option"):
            fields[f.name] = cfg
            if f.group not in groups:
                form[("group", f.group)] = None  # the answer's place in the step: page order
            groups.setdefault(f.group, []).append((f, state))
            continue
        if f.kind == "row":
            fields[f.name] = cfg
            form[f.name] = "click"
            continue
        if f.kind == "checkbox":
            fields[f.name] = cfg
            if state["checked"]:
                form[f.name] = "click"
            continue
        if f.kind == "select":
            fields[f.name] = cfg
            if not f.required:
                continue
            if cfg.get("autoGen"):
                form[f.name] = None
            elif not f.preselected or "address" in f.label.lower():  # a chooser's "Other" is set, not left to chance
                choice = pick_option(page.locator(cfg["locator"]).first.evaluate(OPTIONS_JS), f.label)
                if choice:
                    form[f.name] = choice
                else:
                    notes.append(f"{f.name}: no real option to choose; fill it in by hand.")
            continue
        if f.required and not cfg.get("autoGen") and f.kind == "text":
            cfg["autoGen"] = guess_rule(f.label)
            notes.append(f"{f.name} ({f.label or 'no label'}): no rule fits, so it uses '{cfg['autoGen']}'; "
                         "change it in the page file if the field needs something else.")
        fields[f.name] = cfg
        if f.required and cfg.get("autoGen"):
            form[f.name] = None
    ordered: dict = {}
    for key, value in form.items():
        if isinstance(key, tuple):  # one answer per question: the one that is ticked, else No, else the first
            members = groups[key[1]]
            ticked = [m for m, s in members if s["checked"]]
            no = [m for m, _ in members if m.option == "No"]
            ordered[(ticked or no or [members[0][0]])[0].name] = "click"
        else:
            ordered[key] = value
    form = ordered
    for button in page.locator("button").all():  # "Use Physical Address"-style shortcuts: fields, never steps
        if not button.is_visible():
            continue
        text = (button.inner_text() or "").strip()
        if re.fullmatch(r"Use .+ Address", text):
            fields["".join(w.capitalize() if w.islower() else w for w in re.findall(r"\w+", text))] = {
                "locator": f"button:text-is('{text}')", "type": "click"}
    return draft, fields, form, notes


def find_pom(st: Settings, name: str) -> Path | None:
    found = sorted((st.workspace / "Pages" / st.system).rglob(f"{name}.json"))
    return found[0] if found else None


def save_pom(st: Settings, name: str, fields: dict, result: Result) -> None:
    path = find_pom(st, name) or st.workspace / "Pages" / st.system / st.folder / f"{name}.json"
    page = read_json(path) if path.exists() else {"fields": {}}
    have = page.setdefault("fields", {})
    for key, cfg in fields.items():
        if key not in have:
            have[key] = cfg
            result.added_fields.append(key)
        elif have[key].get("locator") != cfg.get("locator"):
            result.notes.append(f"{key}: kept the existing field in {path.name}; its locator differs from this page's.")
    if result.added_fields or not path.exists():
        write_json(path, page)
    result.pom_path = path


def load_test(st: Settings) -> dict:
    if st.test_path.exists():
        return read_json(st.test_path)
    description = (f"Complete the {st.code} application from start to finish with generated data, choosing the "
                   "first available option wherever a page offers a list.")
    return {"testCases": [{"testCaseID": st.test_id, "description": description, "system": st.system, "env": "dev",
                           "module": st.module, "tags": [st.system, st.code, "smoke", st.test_id],
                           "steps": list(st.prefix_steps)}]}


def add_steps(st: Settings, steps: list) -> int:
    doc = load_test(st)
    doc["testCases"][0]["steps"].extend(steps)
    write_json(st.test_path, doc)
    return len(doc["testCases"][0]["steps"])


def drop_steps(st: Settings, count: int) -> None:
    doc = load_test(st)
    del doc["testCases"][0]["steps"][len(doc["testCases"][0]["steps"]) - count:]
    write_json(st.test_path, doc)


def fill_page(page, fields: dict, form: dict, rand, notes: list) -> None:
    """Fill the step's fields on the live page with generated values (the page's own button is left to the person)."""
    for name, value in form.items():
        cfg = fields[name]
        try:
            loc = page.locator(cfg["locator"]).first
            kind = cfg.get("type")
            if value == "click" or kind in ("click", "checkbox", "radio"):
                loc.click(timeout=5000)
            elif kind == "select":
                if str(value).startswith("index="):
                    loc.select_option(index=int(value[6:]), timeout=5000)
                else:
                    loc.select_option(str(rand.generate_field_value(cfg["autoGen"]) if value is None else value),
                                      timeout=5000)
            elif kind == "fileChooserDocument":
                notes.append(f"{name}: an upload is not filled; choose a file by hand.")
            else:
                text = str(rand.generate_field_value(cfg["autoGen"]) if value is None else value)
                if cfg.get("typeKeys"):
                    loc.press_sequentially(text, timeout=5000)
                else:
                    loc.fill(text, timeout=5000)
        except Exception as e:  # keep going: the person sees what was left and fixes it in the browser
            notes.append(f"{name}: could not fill it ({type(e).__name__}: {str(e).splitlines()[0][:90]}).")


def merge_form(st: Settings, name: str, new: dict, count: int) -> list:
    """The same page, with more shown now: the new fields join the page's step (`count` = the steps of the capture
    before, used to place a step when that page had nothing to fill). Returns the screen step."""
    doc = load_test(st)
    steps = doc["testCases"][0]["steps"]
    target = next((x for x in reversed(steps[max(0, len(steps) - count):]) if x.get("screen") == name), None)
    if target is None:
        target = {"screen": name, "formData": {}}
        steps.insert(max(0, len(steps) - count), target)
    target["formData"].update(new)
    write_json(st.test_path, doc)
    return [target]


def capture(page, st: Settings, name: str = "", rand=None, merge: tuple = ()) -> Result:
    """Capture the page as it is now: write its POM and add its steps to the test. `name` overrides the heading.
    `merge` = (name, steps of the last capture): the same page with more shown, so its new fields are added to the
    page object and to that page's step instead of starting a new step."""
    draft, fields, form, notes = analyse(page, st)
    result = Result(notes=notes)
    if merge:
        result.name = merge[0]
        save_pom(st, result.name, fields, result)
        doc = load_test(st)
        had = next((x["formData"] for x in doc["testCases"][0]["steps"] if x.get("screen") == result.name), {})
        new = {k: v for k, v in form.items() if k not in had}
        result.steps = merge_form(st, result.name, new, merge[1])
        if st.fill and rand is not None:
            fill_page(page, fields, new, rand, result.notes)
        return result
    result.name = name or (draft.page_name if draft.page_name and draft.page_name != html_page.NO_PLACEHOLDER_NAME
                           else "")
    if not result.name:
        result.notes.append("The page has no heading: pass a name (type it at the prompt).")
        return result
    result.name = screen_name(st, result.name)
    save_pom(st, result.name, fields, result)
    action = draft.common_action or DEFAULT_ACTION
    if page.locator("button[title='Address Validate']").count():
        validate = [{"commonAction": "Validate address"}]
    else:
        validate = []
    steps = [{"screen": result.name, "formData": form}] if form else []
    if not form:  # a page with nothing to fill is only moved on from
        result.notes.append("Nothing on this page needs filling in; only the common action moves on.")
    result.steps = steps + validate + [{"commonAction": action}]
    add_steps(st, result.steps)
    if st.fill and rand is not None:
        fill_page(page, fields, form, rand, result.notes)
    return result


def show(result: Result) -> None:
    if not result.steps:
        print("  NOT CAPTURED: " + "; ".join(result.notes))
        return
    print(f"  page {result.name}: {result.pom_path}  (new fields: {', '.join(result.added_fields) or 'none'})")
    for step in result.steps:
        print("  step " + json.dumps(step))
    for note in result.notes:
        print("  note: " + note)


def run(st: Settings, url: str = "") -> int:
    from playwright.sync_api import sync_playwright

    rand = None
    if st.fill:
        from utils.rand_gen import RandGen
        rand = RandGen(str(st.workspace / "Data" / "rand_gen_rules.json"), str(st.workspace))
    history: list[int] = []
    last = ("", 0)  # the last captured page and how many steps it added
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=bool(os.getenv("CAPTURE_PAGES_HEADLESS")))  # headless: tests only
        page = browser.new_context(no_viewport=True).new_page()
        if url:
            page.goto(url)
        print("Sign in and open the first page yourself; answer its questions the way the test should, then capture.")
        print("Nothing is clicked or typed for you" + (" except the fields of each captured page (--fill)." if st.fill
                                                       else "."))
        while True:
            answer = input(PROMPT).strip()
            if answer.lower() == "q":
                break
            if answer.lower() == "u":
                if history:
                    drop_steps(st, history.pop())
                    print("  removed the steps of the last capture (its page file is kept).")
                continue
            if answer.lower() == "m":
                if last[0]:
                    show(capture(page, st, "", rand, merge=last))
                else:
                    print("  nothing captured yet.")
                continue
            result = capture(page, st, answer, rand)
            if not result.steps and not answer:
                answer = input("  Name for this page (CamelCase, no spaces): ").strip()
                if answer:
                    result = capture(page, st, answer, rand)
            show(result)
            if result.steps:
                history.append(len(result.steps))
                last = (result.name, len(result.steps))
        browser.close()
    print(f"\nTest case: {st.test_path}")
    print(f"Next: python tools/check_pom.py {st.workspace / 'Pages' / st.system} "
          f"{st.workspace / 'Tests' / st.system / 'MasterRegressionSuite'} --strict")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="capture_pages.py", description="Capture an application page by page.")
    ap.add_argument("--system", required=True)
    ap.add_argument("--folder", required=True, help="folder under Pages/<system> for new pages")
    ap.add_argument("--code", required=True, help="the test's folder and second tag, for example APP100")
    ap.add_argument("--test-id", required=True)
    ap.add_argument("--module", default="licenses")
    ap.add_argument("--url", default="")
    ap.add_argument("--prefix-steps", default="")
    ap.add_argument("--fill", action="store_true")
    ap.add_argument("--no-prefix", action="store_true")
    ap.add_argument("--workspace", default="")
    args = ap.parse_args(argv[1:])
    workspace = Path(args.workspace or os.getenv("AUTOPLAY_WORKSPACE") or ROOT / "workspace")
    prefix = read_json(Path(args.prefix_steps)) if args.prefix_steps else []
    if isinstance(prefix, dict):
        prefix = prefix.get("steps", [])
    st = Settings(workspace, args.system, args.folder, args.code, args.test_id, args.module, prefix, args.fill,
                  not args.no_prefix)
    return run(st, args.url)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
