"""Turn a page's HTML into a test step: find which page object (POM) it is and list the fields that are on it.

Usage, with the project's Python, from the folder that holds `tools` and `workspace`:
    Get-Clipboard -Raw | python tools\\html_to_step.py -          the HTML from the pipe (full or compact_html output)
    python tools\\html_to_step.py page.html                       the HTML from a file
    python tools\\html_to_step.py                                 the HTML from the clipboard (needs tkinter)
Options:
    --system SLA                     the system whose pages are searched (default: suiteConfig's systemConfig)
    --page applicantInfoQuestionsPage    use this page instead of searching
    --workspace path                 default: the workspace folder next to tools

The step is printed (and copied to the clipboard), e.g.
    { "screen": "applicantInfoQuestionsPage", "formData": { "appInfoQuestion1": null, "saveAndContinue": "click" } }
The report on stderr says which page was picked and why, and what was left out: fields that are not on this HTML,
fields that are hidden until another answer, two fields for one question, and controls the page object lacks.

Each field's locator is looked up in the HTML with Playwright (JavaScript and network off), the same way the
framework finds it. A field gets null (its autoGen gives the value), the page's submit button gets "click", and a
field with no autoGen gets null too, flagged in the report: put its value in the step.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils.page_components import ComponentError, expand, file_lookup, is_component, scan_screens  # noqa: E402

CLICK_TYPES = {"button", "link", "click", "checkbox", "radio"}
HIDE = "<style>[data-hidden], [hidden] { display: none !important; }</style>"
CONTROLS = ("input:not([type=hidden]), select, textarea, button, [role=combobox], [role=radio], [role=checkbox], "
            "[role=switch], [role=listbox]")
MARK = """(e, name) => {
    const was = e.getAttribute('data-h2s') || '';
    const mark = (x) => x && x.setAttribute('data-h2s', (x.getAttribute('data-h2s') || '') + name + ' ');
    mark(e);
    const input = e.tagName !== 'LABEL' ? e : e.htmlFor ? document.getElementById(e.htmlFor) : e.querySelector('input');
    mark(input);
    if (input && input.type === 'radio' && input.name) {  // the question is answered: its other choices are covered
        for (const other of document.querySelectorAll('input[type=radio]')) if (other.name === input.name) mark(other);
    }
    return was;
}"""
GROUP = """e => {
    let i = e;
    if (e.tagName === 'LABEL') i = e.htmlFor ? document.getElementById(e.htmlFor) : e.querySelector('input');
    return i && (i.type === 'radio') ? i.name : '';
}"""
SUBMIT = """e => (e.tagName === 'BUTTON' && (e.getAttribute('type') || '').toLowerCase() === 'submit')
    || (e.tagName === 'INPUT' && e.type === 'submit')"""
LEFT_OVER = """els => els.filter(e => !e.getAttribute('data-h2s')).map(e => {
    const lab = e.id ? document.querySelector(`label[for="${CSS.escape(e.id)}"]`) : e.closest('label');
    const text = (e.getAttribute('aria-label') || (lab && lab.textContent) || e.textContent || e.value || '')
        .replace(/\\s+/g, ' ').trim().slice(0, 70);
    return {tag: e.tagName.toLowerCase(), type: e.getAttribute('type') || '', id: e.id || '',
            name: e.getAttribute('name') || '', text};
})"""


def read_html(source: str | None) -> str:
    if source == "-":
        data = sys.stdin.buffer.read()
        try:
            return data.decode("utf-8-sig")
        except UnicodeDecodeError:
            return data.decode(errors="replace")
    if source:
        return Path(source).read_text(encoding="utf-8-sig", errors="replace")
    import tkinter
    root = tkinter.Tk()
    root.withdraw()
    try:
        return root.clipboard_get()
    finally:
        root.destroy()


def copy_to_clipboard(text: str) -> bool:
    try:
        import tkinter
        root = tkinter.Tk()
        root.withdraw()
        root.clipboard_clear()
        root.clipboard_append(text)
        root.update()
        root.destroy()
        return True
    except Exception:  # no display or no tkinter: the step is printed anyway
        return False


def default_system(workspace: Path) -> str:
    try:
        cfg = json.loads((workspace / "Data" / "suiteConfig.json").read_text(encoding="utf-8-sig"))
        return str(cfg.get("config", cfg).get("systemConfig") or "")
    except (OSError, ValueError, AttributeError):
        return ""


def load_pages(pages_dir: Path) -> tuple[dict[str, dict], list[str]]:
    """screen name -> page (components expanded); problems found on the way."""
    paths, duplicates = scan_screens(str(pages_dir))
    lookup = file_lookup(paths)
    pages, problems = {}, []
    for name in sorted(paths):
        try:
            data = lookup(name)
        except (OSError, ValueError) as e:
            problems.append(f"{name}: not readable ({e})")
            continue
        if not isinstance(data, dict) or is_component(data) or not isinstance(data.get("fields"), dict):
            continue
        try:
            pages[name] = expand(data, lookup)
        except ComponentError as e:
            problems.append(f"{name}: {e}")
    for name, files in duplicates.items():
        problems.append(f"{name} is defined by {len(files)} files; the framework uses the last one")
    return pages, problems


def title_text(page, locator: str, cache: dict) -> str:
    if locator not in cache:
        try:
            el = page.locator(locator)
            cache[locator] = " ".join((el.first.text_content() or "").split()) if el.count() else ""
        except Exception:
            cache[locator] = ""
    return cache[locator]


def look_up_fields(page, fields: dict) -> dict[str, dict]:
    """field -> {"visible": n, "all": n, "error": str} for every field the HTML can be asked about."""
    from playwright.sync_api import Error as PlaywrightError
    from webapp.services.locator_check import build_locator

    found = {}
    for name, cfg in fields.items():
        if not isinstance(cfg, dict):
            continue
        try:
            el, _ = build_locator(page, cfg)
            if cfg.get("index") is not None:
                el = el.nth(int(cfg["index"]))
            found[name] = {"locator": el, "all": el.count(), "visible": el.filter(visible=True).count(), "error": ""}
        except (ValueError, PlaywrightError) as e:
            found[name] = {"locator": None, "all": 0, "visible": 0, "error": str(e).split("\n")[0][:160]}
    return found


def pick_page(page, pages: dict[str, dict], wanted: str | None, note) -> tuple[str, dict] | None:
    if wanted:
        if wanted not in pages:
            note(f"No page '{wanted}' in this system.")
            return None
        return wanted, look_up_fields(page, pages[wanted]["fields"])
    cache: dict = {}
    by_title = []
    for name, data in pages.items():
        wanted_title = str(data.get("titleContains") or "").casefold()
        if wanted_title and wanted_title in title_text(page, data.get("titleLocator") or "h1", cache).casefold():
            by_title.append(name)
    candidates = by_title or list(pages)
    scored = []
    for name in candidates:
        found = look_up_fields(page, pages[name]["fields"])
        hits = sum(1 for f in found.values() if f["visible"])
        if hits:
            scored.append((hits, hits / max(len(found), 1), name, found))
    if not scored:
        note("No page object has a field on this HTML. Check --system, or build the page with Generator > From HTML.")
        return None
    scored.sort(key=lambda s: (s[0], s[1]), reverse=True)
    hits, ratio, name, found = scored[0]
    how = "its title matches" if by_title else "no page title matched, so by the most fields found: check it"
    note(f"Page: {name} ({how}; {hits} of {len(found)} fields are on this HTML)")
    for other in scored[1:4]:
        note(f"  also possible: {other[2]} ({other[0]} of {len(other[3])} fields)")
    return name, found


def build_step(page, screen: str, fields: dict, found: dict, note) -> str:
    form, missing, hidden, broken, no_autogen, twice = {}, [], [], [], [], []
    groups: dict[str, str] = {}
    for name, cfg in fields.items():
        hit = found.get(name)
        if not hit:
            continue
        if hit["error"]:
            broken.append(f"{name}: {hit['error']}")
            continue
        if not hit["visible"]:
            (hidden if hit["all"] else missing).append(name)
            continue
        first = hit["locator"].filter(visible=True).first
        group = first.evaluate(GROUP)
        if group and group in groups:
            twice.append(f"{name} and {groups[group]} answer the same question ({group}); kept {groups[group]}")
            continue
        earlier = first.evaluate(MARK, name).split()
        if earlier:
            twice.append(f"{name} finds the same element as {earlier[0]}; kept {earlier[0]}")
            continue
        if group:
            groups[group] = name
        for el in hit["locator"].filter(visible=True).all()[1:]:
            el.evaluate(MARK, name)
        kind = str(cfg.get("type") or "").lower()
        if kind in CLICK_TYPES and first.evaluate(SUBMIT):
            form[name] = "click"
        elif cfg.get("autoGen") not in (None, ""):
            form[name] = None
        elif kind in CLICK_TYPES:
            form[name] = "click"
        else:
            form[name] = None
            no_autogen.append(name)
        if hit["visible"] > 1 and cfg.get("index") is None:
            note(f"  note: {name} matches {hit['visible']} elements here; the framework uses the first")
    left = page.locator(CONTROLS).filter(visible=True).evaluate_all(LEFT_OVER)
    sections = [
        ("Has no autoGen: put the value in the step", no_autogen),
        ("Left out, two fields for one control", twice),
        ("Left out, on the page but hidden (shown after another answer)", hidden),
        ("Left out, not on this HTML", missing),
        ("Left out, locator could not be checked", broken),
        ("Controls on the page with no field in the page object (add them to the POM to fill them)",
         [describe(c) for c in left]),
    ]
    for title, items in sections:
        if items:
            note(f"{title}:")
            for item in items:
                note(f"  {item}")
    if not form:
        note("None of this page's fields are on this HTML.")
    pairs = ", ".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in form.items())
    return f'{{ "screen": {json.dumps(screen)}, "formData": {{ {pairs} }} }}'


def describe(control: dict) -> str:
    where = f"#{control['id']}" if control["id"] else (f"[name='{control['name']}']" if control["name"] else "")
    kind = control["tag"] + (f"[type={control['type']}]" if control["type"] else "")
    return f"{kind} {where} {control['text']!r}".replace("  ", " ")


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Build a test step from a page's HTML and the system's page objects.")
    ap.add_argument("source", nargs="?", help="HTML file, or - for standard input (default: the clipboard)")
    ap.add_argument("--system", help="system folder under workspace/Pages (default: suiteConfig's systemConfig)")
    ap.add_argument("--page", help="page object to use instead of searching")
    ap.add_argument("--workspace", type=Path, default=ROOT / "workspace")
    args = ap.parse_args(argv)

    def note(text: str) -> None:
        print(text, file=sys.stderr)

    system = args.system or default_system(args.workspace)
    pages_dir = args.workspace / "Pages" / system
    if not system or not pages_dir.is_dir():
        note(f"No pages folder for system {system!r} under {args.workspace / 'Pages'}; pass --system.")
        return 2
    html = read_html(args.source)
    if "<" not in html:
        note("That is not HTML. Copy the page's HTML (or the compact_html.py result) first.")
        return 2
    pages, problems = load_pages(pages_dir)
    for problem in problems:
        note(f"warning: {problem}")

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            context = browser.new_context(java_script_enabled=False)
            context.route("**/*", lambda route: route.abort())
            page = context.new_page()
            page.set_content(HIDE + html, wait_until="domcontentloaded")
            picked = pick_page(page, pages, args.page, note)
            if not picked:
                return 1
            screen, found = picked
            step = build_step(page, screen, pages[screen]["fields"], found, note)
        finally:
            browser.close()
    print(step)
    if args.source != "-" and copy_to_clipboard(step):
        note("(copied to the clipboard)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
