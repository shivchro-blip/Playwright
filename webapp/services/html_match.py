"""From HTML, matched against the system's page objects: which page the pasted HTML is, and which of the fields
built from it each page already has.

A field "already exists" when its locator finds the same element in the pasted HTML as the built field does, however
either locator is written (#id, label[for=...], a long nth-child path). The HTML is loaded in headless Chromium with
JavaScript and the network off; nothing is fetched. A label stands for the control it labels, so a field that
clicks a radio's label and one that clicks the radio itself are the same field.

Sync Playwright, for run.io_bound (like locator_check).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from webapp.services.locator_check import ROW_BY_CELL, build_locator

MARK_ATTR = "data-hm"
CANONICAL = """e => {
    if (e.tagName === 'LABEL') {
        const target = e.htmlFor ? document.getElementById(e.htmlFor) : e.querySelector('input, select, textarea');
        if (target) return target;
    }
    return e;
}"""
MARK = f"""(e, name) => {{
    const c = ({CANONICAL})(e);
    c.setAttribute('{MARK_ATTR}', (c.getAttribute('{MARK_ATTR}') || '') + name + '\\n');
}}"""
READ = f"e => (({CANONICAL})(e).getAttribute('{MARK_ATTR}') || '').split('\\n').filter(Boolean)"
POSITIONAL = re.compile(r":nth-(?:child|of-type)\(|^(?:xpath=)?/html|(?:/\w+\[\d+\]){2,}")


def fragile(cfg: dict) -> bool:
    """A locator that holds the element by its place in the page (nth-child, a long > chain, an absolute or indexed
    XPath): it breaks when anything above it moves."""
    loc = str(cfg.get("locator") or "")
    return bool(POSITIONAL.search(loc)) or loc.count(">") - loc.count(">>") * 2 >= 3


@dataclass
class Existing:
    page: str
    field: str
    cfg: dict

    @property
    def fragile(self) -> bool:
        return fragile(self.cfg)


@dataclass
class PageScore:
    page: str
    found: int          # its fields whose locator finds an element in the HTML
    total: int
    shared: int         # of those, the ones that are a field built from the HTML
    title: bool         # its titleContains is in the HTML's title


@dataclass
class Match:
    ranking: list[PageScore] = field(default_factory=list)  # best first
    by_page: dict[str, dict[str, Existing]] = field(default_factory=dict)  # page -> built field -> its field
    extra: dict[str, list[Existing]] = field(default_factory=dict)  # page -> fields on the HTML nothing built covers
    twice: dict[str, list[str]] = field(default_factory=dict)  # page -> "a and b find the same element"
    error: str = ""

    @property
    def best(self) -> PageScore | None:
        return self.ranking[0] if self.ranking and (self.ranking[0].title or self.ranking[0].shared) else None

    def score(self, page: str) -> PageScore | None:
        return next((s for s in self.ranking if s.page == page), None)

    def same(self, page: str) -> dict[str, Existing]:
        return self.by_page.get(page, {})

    def elsewhere(self, page: str, built: str, limit: int = 3) -> list[Existing]:
        """The other pages' fields for this built field: a hint (a shared component, a copied page)."""
        out = [found[built] for name, found in self.by_page.items() if name != page and built in found]
        return out[:limit]


def _title(page, locator: str, cache: dict) -> str:
    if locator not in cache:
        try:
            el = page.locator(locator)
            cache[locator] = " ".join((el.first.text_content(timeout=1000) or "").split()) if el.count() else ""
        except Exception:  # noqa: BLE001 - an odd titleLocator only means "no title"
            cache[locator] = ""
    return cache[locator]


def _resolve(page, cfg: dict):
    """The element the framework would act on for this field config, or None."""
    if not isinstance(cfg, dict) or ROW_BY_CELL in str(cfg.get("locator") or ""):
        return None  # a row picked by the step's value: not one element
    try:
        el, _ = build_locator(page, cfg)
        if not el.count():
            return None
        index = cfg.get("index")
        if isinstance(index, (int, float)) or str(index or "").isdigit():
            el = el.nth(int(index))
            return el if el.count() else None
        return el.first
    except Exception:  # noqa: BLE001 - a locator the checker cannot build is simply not matched
        return None


def match(html: str, built: dict[str, dict], pages: dict[str, dict], *, timeout_ms: int = 15000) -> Match:
    """built: field name -> config made from the HTML. pages: screen name -> page (fields expanded, titleLocator,
    titleContains). Every page's fields are looked up in the HTML once."""
    from playwright.sync_api import sync_playwright

    result = Match()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                context = browser.new_context(java_script_enabled=False)
                context.route("**/*", lambda route: route.abort())
                page = context.new_page()
                page.set_default_timeout(timeout_ms)
                page.set_content(html or "<html></html>", wait_until="domcontentloaded")
                for name, cfg in built.items():
                    el = _resolve(page, cfg)
                    if el is not None:
                        el.evaluate(MARK, name)
                cache: dict = {}
                for screen, data in pages.items():
                    fields = data.get("fields") if isinstance(data, dict) else None
                    if not isinstance(fields, dict) or not fields:
                        continue
                    wanted = str(data.get("titleContains") or "").casefold()
                    title = bool(wanted) and wanted in _title(page, data.get("titleLocator") or "h1", cache).casefold()
                    found = shared = 0
                    same: dict[str, Existing] = {}
                    extra: list[Existing] = []
                    twice: list[str] = []
                    for fname, fcfg in fields.items():
                        el = _resolve(page, fcfg)
                        if el is None:
                            continue
                        found += 1
                        hits = el.evaluate(READ)
                        if not hits:
                            extra.append(Existing(screen, fname, fcfg))
                            continue
                        shared += 1
                        for hit in hits:
                            if hit in same:
                                twice.append(f"{same[hit].field} and {fname} find the same element")
                            else:
                                same[hit] = Existing(screen, fname, fcfg)
                    if found or title:
                        result.ranking.append(PageScore(screen, found, len(fields), shared, title))
                    if same:
                        result.by_page[screen] = same
                    if extra:
                        result.extra[screen] = extra
                    if twice:
                        result.twice[screen] = twice
            finally:
                browser.close()
    except Exception as e:  # noqa: BLE001 - no browser here: the builder still works, without matching
        result.error = f"Could not compare with the existing pages ({str(e).splitlines()[0][:200]})."
    result.ranking.sort(key=lambda s: (s.title, s.shared, s.found / max(s.total, 1)), reverse=True)
    return result


CLICK_TYPES = {"button", "click", "link", "checkbox", "radio", "switch", "tab"}


def existing_value(cfg: dict, drafted=None):
    """The step value for an existing field: a click for what is clicked, null when its autoGen gives the value,
    else what the HTML builder chose."""
    if str(cfg.get("type") or "").lower() in CLICK_TYPES:
        return "click"
    if cfg.get("autoGen") not in (None, ""):
        return None
    return drafted


def is_forward(ex: Existing, phrases) -> bool:
    """An existing button that moves on (Save & Continue, Next, ...), by its name or locator."""
    if str(ex.cfg.get("type") or "").lower() not in CLICK_TYPES:
        return False
    hay = " ".join(str(x) for x in (ex.field, ex.cfg.get("locator"), ex.cfg.get("name"), ex.cfg.get("text"))
                   if x).casefold()
    for phrase in phrases:
        words = [w for w in re.findall(r"[a-z0-9]+", str(phrase).casefold()) if w != "and"]
        if words and all(w in hay for w in words):
            return True
    return False


def compose(draft, screen: str, chosen: set[str] | None, names: dict[str, str], existing: dict[str, Existing],
            extra: list[tuple[Existing, bool]], **options) -> list[dict]:
    """The step for the page: the chosen built fields under their existing name when the page has them (else the
    name given in the dialog), then the existing fields ticked from the page; a button that moves on comes last
    and replaces the common action."""
    forward_built = {f.name for f in draft.fields if f.forward}
    form, last = {}, {}
    for built, value in draft.form_data(chosen, **options).items():
        ex = existing.get(built)
        key = ex.field if ex else names.get(built, built)
        if key in form or key in last:
            continue
        (last if built in forward_built else form)[key] = existing_value(ex.cfg, value) if ex else value
    for ex, forward in extra:
        if ex.field not in form and ex.field not in last:
            (last if forward else form)[ex.field] = existing_value(ex.cfg)
    steps: list[dict] = [{"screen": screen, "formData": {**form, **last}}]
    if draft.common_action and not last:
        steps.append({"commonAction": draft.common_action})
    return steps


__all__ = ["Existing", "Match", "PageScore", "compose", "existing_value", "fragile", "is_forward", "match"]
