"""Build a page object and a first test step from a page's HTML, with no browser and no login.

Site conventions come from a profile (page_conventions.py). What cannot be decided goes into `notes`, never
guessed. Standard library only; tested on real pages in tests/unit/fixtures.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser

from webapp.services import page_conventions

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
GENERIC_VALUES = {"", "true", "false", "on", "yes", "no"}  # a radio value that tells the options apart is none of these
SKIP_INPUT_TYPES = {"hidden", "submit", "button", "image", "reset"}
PLACEHOLDER_OPTION = re.compile(r"(?i)^(?:y{2,4}|m{2,3}|d{2}|-+\s*select.*|select.*|choose.*)$")
GENERATED = re.compile(r"[0-9a-f]{16,}|\d{5,}")  # an id or name that changes on every page load
NO_PLACEHOLDER_NAME = "<PageName>"


class Node:
    __slots__ = ("tag", "attrs", "children", "parent")

    def __init__(self, tag: str, attrs: dict[str, str], parent: "Node | None"):
        self.tag, self.attrs, self.parent = tag, attrs, parent
        self.children: list[Node | str] = []

    def classes(self) -> set[str]:
        return set((self.attrs.get("class") or "").split())

    def text(self) -> str:
        parts: list[str] = []

        def walk(node: "Node") -> None:
            for child in node.children:
                if isinstance(child, str):
                    parts.append(child)
                elif child.tag not in ("script", "style"):
                    walk(child)
        walk(self)
        return " ".join("".join(parts).split())

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.walk()

    def ancestors(self):
        node = self.parent
        while node is not None:
            yield node
            node = node.parent


class _Tree(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", {}, None)
        self.stack = [self.root]

    def _node(self, tag, attrs) -> Node:
        node = Node(tag, {k: (v if v is not None else "") for k, v in attrs}, self.stack[-1])
        self.stack[-1].children.append(node)
        return node

    def handle_starttag(self, tag, attrs):
        node = self._node(tag, attrs)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self._node(tag, attrs)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def parse(html: str) -> Node:
    tree = _Tree()
    tree.feed(html or "")
    tree.close()
    return tree.root


def pascal(text: str, limit: int | None = None) -> str:
    out = "".join(w[:1].upper() + w[1:] for w in re.findall(r"[A-Za-z0-9]+", re.sub(r"['\u2019]", "", text or "")))
    return out[:limit] if limit else out


def _q(value: str) -> str:
    return value.replace("\\", "\\\\").replace("'", "\\'")


def _exact_text(selector: str, text: str) -> str:
    """The element of `selector` whose text is exactly `text`, whether the text is its own or in a child
    (<li role="tab"><span>Principal</span></li>): Playwright's :text-is matches only the element holding the text."""
    quoted = f"'{_q(text)}'"
    return f"{selector}:text-is({quoted}), {selector}:has(:text-is({quoted}))"


@dataclass
class FieldDraft:
    name: str
    cfg: dict                       # what goes in the page file: locator, type, autoGen, typeKeys, index
    label: str = ""
    kind: str = "text"              # text | select | choice | option | row | checkbox | upload | split
    required: bool = False
    hidden: bool = False
    group: str = ""                 # the Yes/No pair or option group it belongs to
    option: str = ""
    options: list[tuple[str, str]] = field(default_factory=list)  # a select's (value, label)
    preselected: bool = False
    hidden_root: int = 0            # the outermost hidden wrapper it sits in: fields of one wrapper appear together
    disabled: bool = False          # the page showed it disabled: it cannot be filled, so no step fills it
    forward: bool = False           # the button that moves on: the main step ends by clicking it


@dataclass
class PageDraft:
    profile: str
    page_name: str = ""
    fields: list[FieldDraft] = field(default_factory=list)
    common_action: str = ""
    notes: list[str] = field(default_factory=list)
    reveals: dict[str, list[str]] = field(default_factory=dict)  # a question -> the hidden fields after it
    title: dict = field(default_factory=dict)  # titleLocator / titleContains: the run checks it is on this screen

    def page_json(self, only: set[str] | None = None) -> dict:
        return {**self.title,
                "fields": {f.name: dict(f.cfg) for f in self.fields if only is None or f.name in only}}

    def default_names(self, *, prefer: str = "No", include_optional: bool = False,
                      include_hidden: bool = False) -> set[str]:
        """The fields a step fills by default: what the page requires and shows, one answer per Yes/No question.
        With include_hidden (the "everything answered Yes" step) also what the page hid, whatever it requires."""
        names: set[str] = set()
        answered: set[str] = set()
        for f in self.fields:
            if f.hidden and not include_hidden or f.disabled:
                continue
            if f.forward:
                names.add(f.name)
                continue
            if not (f.required or include_optional or (f.hidden and f.kind != "checkbox")):
                continue
            if f.kind in ("choice", "option"):
                if f.group in answered:
                    continue
                pick = f.option == prefer or not any(
                    g.group == f.group and g.option == prefer for g in self.fields)
                if not pick:
                    continue
                answered.add(f.group)
            if f.kind == "row":
                continue
            names.add(f.name)
        return names

    def form_data(self, names: set[str] | None = None, *, prefer: str = "No", **options) -> dict:
        """The formData for the chosen fields (default: default_names). Choices come in page order, so a question is
        answered before the fields it reveals. A field the draft cannot give a value is left out (see notes)."""
        chosen = self.default_names(prefer=prefer, **options) if names is None else names
        data: dict = {}
        answered: set[str] = set()
        for f in self.fields:
            if f.name not in chosen:
                continue
            if f.kind in ("choice", "option"):
                if f.group in answered:
                    continue
                answered.add(f.group)
                data[f.name] = "click"
            elif f.kind in ("checkbox", "switch", "button", "tab"):
                data[f.name] = "click"
            elif f.kind == "select":
                if f.cfg.get("autoGen"):
                    data[f.name] = None
                elif not f.preselected and f.options:
                    data[f.name] = f.options[0][0]
            elif f.kind in ("text", "upload", "split"):
                if f.cfg.get("autoGen"):
                    data[f.name] = None
        return data

    def steps(self, screen: str = "", names: set[str] | None = None, **options) -> list[dict]:
        out: list[dict] = [{"screen": screen or self.page_name or NO_PLACEHOLDER_NAME,
                            "formData": self.form_data(names, **options)}]
        if self.common_action:
            out.append({"commonAction": self.common_action})
        return out


def _find_heading(root: Node) -> Node | None:
    for in_header in (True, False):
        for node in root.walk():
            if node.tag in ("h1", "h2") and (not in_header or any("page-header" in a.classes()
                                                                   for a in (node, *node.ancestors()))):
                if node.text().split(":")[0].strip():
                    return node
    return None


def _find_page_name(root: Node) -> str:
    node = _find_heading(root)  # "Application Details: <type>: <id>" -> the screen, not the record
    return pascal(node.text().split(":")[0], 60) if node is not None else ""


def _page_title(root: Node) -> dict:
    """titleLocator / titleContains for the screen's heading, when one locator holds it alone."""
    node = _find_heading(root)
    if node is None:
        return {}
    text = node.text().split(":")[0].strip()
    if "page-header" in node.classes():
        loc = f"{node.tag}.page-header"
    elif sum(1 for n in root.walk() if n.tag == node.tag) == 1:
        loc = node.tag
    else:
        return {}
    return {"titleLocator": loc, "titleContains": text}


def _hidden_by_ancestor(node: Node, hidden_attr: str, hidden_classes=()) -> bool:
    for n in node.ancestors():
        if hidden_attr and n.attrs.get(hidden_attr) == "1":
            return True
        if "hidden" in n.attrs or n.classes() & set(hidden_classes):
            return True
        if "display:none" in (n.attrs.get("style") or "").replace(" ", "").lower():
            return True
    return False


def _container(node: Node, attr: str) -> Node | None:
    if attr:
        for n in (node, *node.ancestors()):
            if n.attrs.get(attr):
                return n
    return None


def _controls(root: Node):
    for n in root.walk():
        if n.tag == "input" and (n.attrs.get("type") or "text").lower() not in SKIP_INPUT_TYPES:
            yield n
        elif n.tag in ("select", "textarea"):
            yield n


def _date_kind(node: Node, placeholder: str) -> str:
    """"datetime", "time", "date" or "": what a box typed key by key takes (a picker component around it, or a
    placeholder that shows the format)."""
    tags = [a.tag for a in node.ancestors()]
    if any(t.endswith("datetimepicker") for t in tags):
        return "datetime"
    if any(t.endswith("timepicker") for t in tags):
        return "time"
    return "date" if _is_date_box(node, placeholder) else ""


def _is_date_box(node: Node, placeholder: str) -> bool:
    """A date typed key by key: a placeholder that shows the format, or a date picker component around the input."""
    return bool(re.fullmatch(r"(?i)\s*(mm/dd/yyyy|dd/mm/yyyy)\s*", placeholder)
                or "mat-datepicker-input" in node.classes()
                or any(a.tag.endswith(("datepicker", "dateinput", "daterangepicker")) for a in node.ancestors()))


def _autogen(profile: dict, label: str, placeholder: str) -> str:
    for pattern, rule in profile["autogen_by_label"]:
        if re.search(pattern, label or "", re.I):
            if rule == "@id9":  # an EIN-like id: the hyphenated rule only where the placeholder shows a hyphen
                return "fein" if "-" in (placeholder or "") else "getIntBetween(100000000, 1000000000)"
            return rule
    return ""


class _Builder:
    def __init__(self, html: str, profile: dict):
        self.profile = profile
        self.root = parse(html)
        self.draft = PageDraft(profile=profile["name"], page_name=_find_page_name(self.root),
                               title=_page_title(self.root))
        self.attr = profile["id_attribute"]
        self.strip = re.compile(profile["name_strip"]) if profile["name_strip"] else None
        self.taken: set[str] = set()
        self.unstable = re.compile("|".join(f"(?:{u})" for u in profile["unstable_ids"])) \
            if profile["unstable_ids"] else None
        self.skipped = 0
        self.labels_for: dict[str, Node] = {}
        for n in self.root.walk():
            if n.tag == "label" and n.attrs.get("for"):
                self.labels_for.setdefault(n.attrs["for"], n)
        self.check_classes = set((profile["checkbox_label_class"] or "").split())
        # document order: a label sits before its box, a section title before its fields and grids
        self.order: list[Node] = list(self.root.walk())
        self.position = {id(n): i for i, n in enumerate(self.order)}
        ids = {n.attrs["id"] for n in self.order if n.attrs.get("id")}
        self.next_box: dict[int, Node] = {}      # a label that names no control (no for=) -> the first control after it
        self.label_before: dict[int, Node] = {}  # that control -> the nearest such label before it
        pending: list[Node] = []
        for n in self.order:
            if n.tag == "label" and n.attrs.get("for", "") not in ids and n.text():
                pending.append(n)
            elif n.tag in ("input", "select", "textarea") and (n.attrs.get("type") or "").lower() not in \
                    SKIP_INPUT_TYPES and pending:
                for lab in pending:
                    self.next_box[id(lab)] = n
                if not n.attrs.get("id") or n.attrs["id"] not in self.labels_for:
                    self.label_before[id(n)] = pending[-1]
                pending = []


    def section_of(self, node: Node) -> str:
        """The title of the section a node sits in: the last heading (h1-h6, legend, a title class) before it."""
        titles = self.profile["section_title_classes"]
        for n in reversed(self.order[:self.position.get(id(node), 0)]):
            if n.tag in ("h2", "h3", "h4", "h5", "h6", "legend") or n.attrs.get("role") == "heading" \
                    or n.classes() & set(titles):
                text = n.text().split(":")[0].strip()
                if text:
                    return text
        return ""

    def label_class(self, lab: Node | None) -> str:
        """The configured clickable-label class this label has ("" when none)."""
        if lab is None:
            return ""
        return next((c for c in sorted(lab.classes()) if c in self.check_classes), "")

    def unique(self, name: str, section: str = "") -> str:
        if section and name in self.taken and pascal(section, 30) + name not in self.taken:
            name = pascal(section, 30) + name  # the same label in another section: name it by the section
        base = name or "Field"
        if base[:1].isdigit():  # "500' Filter": a field name starts with a letter
            base = "Field" + base
        final, n = base, 2
        while final in self.taken:
            final, n = f"{base}{n}", n + 1
        self.taken.add(final)
        return final

    def base_name(self, container: Node | None, label: str, ctl: Node) -> str:
        if container is not None:
            value = container.attrs[self.attr]
            return pascal(self.strip.sub("", value) if self.strip else value) or pascal(label, 40) or "Field"
        test_id = next((ctl.attrs[a] for a in self.profile["test_id_attrs"] if ctl.attrs.get(a)), "")
        return pascal(label, 40) or pascal(test_id, 40) or pascal(ctl.attrs.get("name", ""), 40) \
            or pascal(ctl.attrs.get("id", ""), 40) or "Field"

    def where(self, container: Node | None, ctl: Node) -> str | None:
        """The locator prefix for a control; None when the page gives it nothing stable to hold on to."""
        if container is not None:
            return f"[{self.attr}='{_q(container.attrs[self.attr])}']"
        for attr in self.profile["test_id_attrs"]:  # what the developers added for tests beats every other hold
            if ctl.attrs.get(attr):
                return f"{ctl.tag}[{attr}='{_q(ctl.attrs[attr])}']"
        name, cid = ctl.attrs.get("name", ""), ctl.attrs.get("id", "")
        if name and not self.generated(name):
            return f"{ctl.tag}[name='{_q(name)}']"
        if cid and not self.generated(cid):
            return f"#{cid}"
        for attr in self.profile["locator_attrs"]:
            if ctl.attrs.get(attr):
                return f"{ctl.tag}[{attr}='{_q(ctl.attrs[attr])}']"
        lab = self.label_before.get(id(ctl))
        if lab is not None:  # "<label>Status</label> ... <input>": the box that comes first after its label
            text = lab.text()
            quoted = f"'{text}'" if "'" not in text else f'"{text}"' if '"' not in text else ""
            if quoted:
                same = [n for n in self.order[:self.position[id(lab)] + 1] if n.tag == "label" and n.text() == text]
                return f"xpath=(//label[normalize-space()={quoted}])[{len(same)}]/following::{ctl.tag}[1]"
        return None

    def generated(self, value: str) -> bool:
        return bool(GENERATED.search(value) or (self.unstable and self.unstable.search(value)))

    @staticmethod
    def inside(loc: str, container: Node | None, ctl: Node, selector: str) -> str:
        """The control's locator: the container's, then the control in it; just the locator when it is the control."""
        return loc if container is None or container is ctl else f"{loc} {selector}"

    def question(self, container: Node, own_ids: set[str]) -> str:
        """The container's own label: the first one that does not belong to an option, a caption or an error."""
        for n in container.walk():
            if n.tag == "label" and n.attrs.get("for", "") not in own_ids and not (
                    n.classes() & ({self.profile["radio_label_class"], self.profile["upload"]["button_class"] or "-",
                                    "error"} | self.check_classes)):
                if n.text():
                    return n.text()
        return ""

    def label_of(self, ctl: Node, question: str) -> str:
        lab = self.labels_for.get(ctl.attrs.get("id", "")) or self.label_before.get(id(ctl))
        return (lab.text() if lab else "") or question or ctl.attrs.get("placeholder", "") \
            or ctl.attrs.get("aria-label", "")

    def add(self, f: FieldDraft) -> None:
        f.hidden_root = getattr(self, "hidden_root", 0) if f.hidden else 0
        self.draft.fields.append(f)


    def run(self) -> PageDraft:
        groups: dict[int, tuple[Node | None, list[Node]]] = {}
        for ctl in _controls(self.root):
            if self.in_grid(ctl):  # a grid's filters, row checkboxes and icons are read as the grid (see grids)
                continue
            if self.typed_dropdown(ctl):  # a ComboBox / AutoComplete / MultiSelect box: read in widgets()
                continue
            c = _container(ctl, self.attr)
            loose_radio = c is None and (ctl.attrs.get("type") or "").lower() == "radio" and ctl.attrs.get("name")
            key = id(c) if c is not None else ("radio", ctl.attrs["name"]) if loose_radio else id(ctl)
            groups.setdefault(key, (c, []))[1].append(ctl)
        for container, ctls in groups.values():
            self.container(container, ctls)
        self.grids()
        self.widgets()
        if self.profile["button_fields"]:
            self.buttons()
        if self.profile["link_fields"]:
            self.links()
        if self.profile["icon_fields"]:
            self.icons()
        self.finish()
        return self.draft

    def container(self, container: Node | None, ctls: list[Node]) -> None:
        p = self.profile
        kinds = {"radio": [], "checkbox": [], "file": [], "select": [], "text": []}
        for c in ctls:
            t = (c.attrs.get("type") or "").lower()
            kinds["select" if c.tag == "select" else t if t in ("radio", "checkbox", "file") else "text"].append(c)
        own_ids = {c.attrs.get("id", "") for c in ctls}
        question = self.question(container, own_ids) if container is not None else ""
        required = bool(container is not None and p["required_class"] in container.classes()) or \
            any(c.attrs.get("aria-required") == "true" or "required" in c.attrs for c in ctls)
        hidden = _hidden_by_ancestor(ctls[0], p["hidden_attr"], p["hidden_classes"]) or \
            (container is not None and p["hidden_attr"] and container.attrs.get(p["hidden_attr"]) == "1") or \
            all((c.attrs.get("name") or "").startswith("hidden-") for c in ctls)
        self.hidden_root = next((id(a) for a in reversed(list(ctls[0].ancestors()))
                                 if p["hidden_attr"] and a.attrs.get(p["hidden_attr"]) == "1"), 0)
        ctx = (container, question, required, hidden)
        first = len(self.draft.fields)
        if kinds["radio"]:
            self.radios(kinds["radio"], *ctx)
        else:
            self.uploads(kinds["file"], kinds["text"], *ctx)
            self.checkboxes(kinds["checkbox"], *ctx)
            self.selects(kinds["select"], *ctx)
            self.texts(kinds["text"], *ctx)
        if all("disabled" in c.attrs for c in ctls):
            for f in self.draft.fields[first:]:
                f.disabled = True

    def radios(self, radios, container, question, required, hidden) -> None:
        p = self.profile
        radio_cls, (yes_for, no_for) = p["radio_label_class"], (p["yes_no"]["yes_for"], p["yes_no"]["no_for"])
        base = self.base_name(container, question, radios[0])
        loc = self.where(container, radios[0])
        if loc is None:
            self.skipped += len(radios)
            return
        labs = [self.labels_for.get(r.attrs.get("id", "")) for r in radios]
        shown = [(lab.text() if lab else "") for lab in labs]
        if container is None:  # no container to hold: each option by its own label, else by its value
            asked = [lab for lab in self.order if self.next_box.get(id(lab)) is radios[0]]
            if asked and not question:
                question = asked[-1].text()
                base = pascal(question, 40) or base
                required = required or p["required_class"] in asked[-1].classes()
            self.loose_radios(radios, labs, shown, base, question, required, hidden)
            return
        yes = [i for i, (lab, t) in enumerate(zip(labs, shown))
               if (yes_for and lab is not None and lab.attrs.get("for", "").startswith(yes_for))
               or (not yes_for and t.lower() == "yes")]
        no = [i for i, (lab, t) in enumerate(zip(labs, shown))
              if (no_for and lab is not None and lab.attrs.get("for", "").startswith(no_for))
              or (not no_for and t.lower() == "no")]
        if len(radios) == 2 and len(yes) == 1 and len(no) == 1:
            for option, prefix in (("Yes", yes_for), ("No", no_for)):
                sel = f"label[for^='{prefix}']" if prefix else f"label:text-is('{option}')"
                self.add(FieldDraft(self.unique(f"{base}_{option}"), {"locator": f"{loc} {sel}", "type": "click"},
                                    question or option, "choice", required, hidden, base, option))
            return
        if any(a.tag == "table" for a in radios[0].ancestors()):  # a list of records: pick the row by its text
            sel = f"label.{radio_cls}" if any(lab is not None and radio_cls in lab.classes() for lab in labs) \
                else "input[type='radio']"
            self.add(FieldDraft(self.unique(base),
                                {"locator": f"{loc} tr:has(label:has-text('{{value}}')) {sel}", "type": "click"},
                                question or "pick a row", "row", required, hidden, base))
            return
        values = [r.attrs.get("value", "") for r in radios]
        distinct = len(set(values)) == len(values) and not {v.lower() for v in values} & GENERIC_VALUES
        for r, lab, text in zip(radios, labs, shown):
            option = pascal(text, 30) or pascal(r.attrs.get("value", ""), 30) or "Option"
            styled = lab is not None and radio_cls in lab.classes()
            if distinct and styled:
                sel = f"input[value='{_q(r.attrs['value'])}'] + label.{radio_cls}"
            elif styled:
                sel = f"label.{radio_cls}:text-is('{_q(text)}')"
            else:
                sel = f"label:text-is('{_q(text)}')"
            self.add(FieldDraft(self.unique(f"{base}_{option}"), {"locator": f"{loc} {sel}", "type": "click"},
                                text or option, "option", required, hidden, base, text))

    def loose_radios(self, radios, labs, shown, base, question, required, hidden) -> None:
        for r, lab, text in zip(radios, labs, shown):
            rid, value = r.attrs.get("id", ""), r.attrs.get("value", "")
            if lab is not None and rid and not self.generated(rid):
                loc = f"label[for='{_q(rid)}']"
            elif value and r.attrs.get("name") and not self.generated(r.attrs["name"]):
                loc = f"input[type='radio'][name='{_q(r.attrs['name'])}'][value='{_q(value)}']"
            else:
                self.skipped += 1
                continue
            option = pascal(text, 30) or pascal(value, 30) or "Option"
            kind = "choice" if text.lower() in ("yes", "no") and len(radios) == 2 else "option"
            self.add(FieldDraft(self.unique(f"{base}_{option}"), {"locator": loc, "type": "click"},
                                question or text or option, kind, required, hidden, base, text or value))

    def uploads(self, files, texts, container, question, required, hidden) -> None:
        up = self.profile["upload"]
        for f_ in files:
            base = self.base_name(container, question or self.label_of(f_, question), f_)
            loc = self.where(container, f_)
            extra: dict = {}
            if loc is None:  # a Kendo Upload's hidden input (generated id): held by its component, else by position
                comp = next((a for a in f_.ancestors() if a.tag in ("kendo-upload", "kendo-fileselect")), None) \
                    or next((a for a in f_.ancestors() if "k-upload" in a.classes()), None)
                scope = comp.tag if comp is not None and comp.tag.startswith("kendo-") else \
                    ".k-upload" if comp is not None else ""
                loc = f"{scope + ' ' if scope else ''}input[type='file']"
                same = [n for n in self.order if n.tag == "input" and (n.attrs.get("type") or "") == "file"
                        and (not scope or any(a.tag == scope or (scope == ".k-upload" and "k-upload" in a.classes())
                                              for a in n.ancestors()))]
                if len(same) > 1:
                    extra["index"] = str(same.index(f_))
                if not (question or self.label_of(f_, question)):  # no label: named by its section
                    base = pascal(self.section_of(f_), 30) + "Upload"
                container = None
            button = next((n for n in container.walk() if n.tag == "label" and up["button_class"] in n.classes()),
                          None) if container is not None and up["button_class"] else None
            if button is not None:  # the visible "Choose a file" label; the input and a text area behind it are hidden
                cfg = {"locator": f"{loc} label.{up['button_class']}", "type": up["type"], "autoGen": up["autoGen"]}
            else:
                cfg = {"locator": self.inside(loc, container, f_, "input[type='file']"), "type": "document",
                       "autoGen": up["autoGen"], **extra}
            self.add(FieldDraft(self.unique(base), cfg, question or "file", "upload", required, False))
        if files:  # the text area that holds an uploaded file's content is not a field
            texts[:] = [t for t in texts if not (t.tag == "textarea" and t.attrs.get("data-hidden") == "1")]

    def checkboxes(self, checks, container, question, required, hidden) -> None:
        for c in checks:
            base = self.base_name(container, question or self.label_of(c, question), c)
            loc = self.where(container, c)
            if loc is None:
                self.skipped += 1
                continue
            lab = self.labels_for.get(c.attrs.get("id", ""))
            cls = self.label_class(lab)
            cid = c.attrs.get("id", "")
            if cls and container is not None and container is not c:
                cfg = {"locator": f"{loc} label.{cls}", "type": "click"}  # the styled label is what a person clicks
            elif cls and cid and not self.generated(cid):
                cfg = {"locator": f"label.{cls}[for='{_q(cid)}']", "type": "click"}
            else:
                cfg = {"locator": self.inside(loc, container, c, "input[type='checkbox']"), "type": "checkbox"}
            self.add(FieldDraft(self.unique(base), cfg, self.label_of(c, question), "checkbox", required, hidden))

    def parts(self, ctls: list[Node], tag: str) -> dict[int, dict]:
        """Controls of one tag that share a container: told apart by a class only that control has (a date's
        dmyyear / dmymonth / dmyday), else by their position."""
        same = [c for c in ctls if c.tag == tag]
        if len(same) < 2:
            return {}
        common = set.intersection(*(c.classes() for c in same)) | {"form-control", "optional", "required"}
        out: dict[int, dict] = {}
        for i, c in enumerate(same):
            own = [k for k in sorted(c.classes() - common)
                   if all(k not in o.classes() for o in same if o is not c)]
            out[id(c)] = {"class": own[0] if own else "", "index": i}
        return out

    def selects(self, selects, container, question, required, hidden) -> None:
        parts_cfg, tell = self.profile["parts"], self.parts(selects, "select")
        for s in selects:
            base = self.base_name(container, question or self.label_of(s, question), s)
            loc = self.where(container, s)
            if loc is None:
                self.skipped += 1
                continue
            part = tell.get(id(s), {})
            cfg: dict = {"locator": self.inside(loc, container, s, "select"), "type": "select"}
            name = base
            if part:
                known = parts_cfg.get(part["class"], {})
                if part["class"]:
                    cfg["locator"] = f"{loc} select.{part['class']}"
                else:
                    cfg["index"] = part["index"]
                name = f"{base}{known.get('name') or pascal(part['class']) or part['index'] + 1}"
                if known.get("autoGen"):
                    cfg["autoGen"] = known["autoGen"]
            opts = [(o.attrs.get("value", o.text()), o.text()) for o in s.walk()
                    if o.tag == "option" and o.attrs.get("value", o.text()) != ""
                    and not PLACEHOLDER_OPTION.match(o.text().strip())]
            pre = any("selected" in o.attrs and o.attrs.get("value", "x") != "" for o in s.walk()
                      if o.tag == "option")
            label = (self.label_of(s, question) + (' (several: a list ["A", "B"])' if "multiple" in s.attrs
                                                   else "")).strip()
            if "autoGen" not in cfg and _autogen(self.profile, label, "") in ("county", "state", "city"):
                cfg["autoGen"] = _autogen(self.profile, label, "")
            self.add(FieldDraft(self.unique(name), cfg, label, "select", required, hidden,
                                options=opts, preselected=pre))

    def texts(self, texts, container, question, required, hidden) -> None:
        p = self.profile
        split = next((sp for sp in p["split_inputs"] if all(
            any((t.attrs.get("name") or "").endswith(s) for t in texts) for s in sp["suffixes"])), None)
        if split is not None:
            base = self.base_name(container, question, texts[0])
            loc = self.where(container, texts[0])
            for i, suffix in enumerate(split["suffixes"]):
                cfg = {"locator": f"{loc + ' ' if container is not None else ''}input[name$='{_q(suffix)}']",
                       "type": "text"}
                if split.get("type_keys"):
                    cfg["typeKeys"] = True
                if split.get("autogen"):
                    cfg["autoGen"] = split["autogen"][i]
                self.add(FieldDraft(self.unique(f"{base}{split['names'][i]}"), cfg,
                                    f"{question or base} ({split['names'][i].lower()})", "split", required, hidden))
            texts = [t for t in texts if not any((t.attrs.get("name") or "").endswith(s) for s in split["suffixes"])]
        for index, t in enumerate(texts):
            label = self.label_of(t, question)
            base = self.base_name(container, question or label, t)
            loc = self.where(container, t)
            if loc is None:
                self.skipped += 1
                continue
            cfg = {"locator": self.inside(loc, container, t, "textarea" if t.tag == "textarea" else "input"),
                   "type": "text"}
            if container is not None and len(texts) > 1:
                cfg["index"] = index
            placeholder = t.attrs.get("placeholder", "")
            if (t.attrs.get("type") or "").lower() == "date":  # a native date box takes the ISO date, set at once
                cfg["autoGen"] = "getDateBetween(-30, 0, '%Y-%m-%d')"
            elif (p["datepicker_class"] and p["datepicker_class"] in t.classes()) or _date_kind(t, placeholder):
                cfg["typeKeys"], cfg["autoGen"] = True, p[f"{_date_kind(t, placeholder) or 'date'}_autogen"]
            else:
                if "mask" in t.attrs or any(a.tag.endswith("maskedtextbox") for a in t.ancestors()):
                    cfg["typeKeys"] = True  # a masked box (phone, SSN) formats as keys are typed
                rule = _autogen(p, label, placeholder)
                if rule:
                    cfg["autoGen"] = rule
            name = base if len(texts) == 1 else f"{base}{index + 1}"
            shown = "readonly" in t.attrs  # a value the page shows: read and checked, never typed
            if shown:
                cfg.pop("autoGen", None)
                cfg.pop("typeKeys", None)
            self.add(FieldDraft(self.unique(name, self.section_of(t)), cfg, label or placeholder,
                                "readonly" if shown else "text", required and not shown, hidden))


    @staticmethod
    def typed_dropdown(node: Node) -> bool:
        """A box typed in to filter a list (role=combobox on an <input>: Kendo ComboBox, AutoComplete, MultiSelect,
        Material autocomplete) - not a date input, which is a combobox too."""
        return node.tag == "input" and (node.attrs.get("role") == "combobox"
                                        or node.attrs.get("aria-autocomplete") in ("list", "both")) \
            and not _date_kind(node, node.attrs.get("placeholder", "")) \
            and not any(a.tag.endswith(("timepicker", "dateinput")) for a in node.ancestors())

    @staticmethod
    def multiple(node: Node) -> bool:
        return node.attrs.get("aria-multiselectable") == "true" or \
            any("multiselect" in a.tag or a.attrs.get("aria-multiselectable") == "true"
                for a in (node, *node.ancestors()))

    def widgets(self) -> None:
        """A dropdown that is not a <select> (role=combobox on a component: Kendo DropDownList, Material mat-select)
        is a `dropdown` field: the step gives the option's text and the engine opens it and picks that option.
        A switch (role=switch) is one click; a tab (role=tab) is one click, named by its text."""
        dropdowns = []
        for node in self.order:
            role = "combobox" if self.typed_dropdown(node) else node.attrs.get("role")
            if role not in ("combobox", "switch", "tab") or self.in_grid_area(node) or self.in_nav(node):
                continue
            if role in ("combobox", "switch") and node.tag in ("select", "textarea"):
                continue
            if node.tag == "input" and not (role == "combobox" and self.typed_dropdown(node)):
                continue  # a date input is a combobox too: it is read as a text box
            hidden = _hidden_by_ancestor(node, self.profile["hidden_attr"], self.profile["hidden_classes"])
            if role == "tab":
                text = node.text()
                if text:
                    self.add(FieldDraft(self.unique(pascal(text, 40) + "Tab"),
                                        {"locator": _exact_text("[role='tab']", text), "type": "click"},
                                        text, "tab", hidden=hidden))
                continue
            container = _container(node, self.attr)
            label = node.attrs.get("aria-label", "") or self.label_of(node, "")
            loc = self.where(container, node)
            if loc is None:
                self.skipped += 1
                continue
            base = self.base_name(container, label, node)
            is_dropdown = role == "combobox"
            name = base + ("Dropdown" if is_dropdown and not base.lower().endswith("dropdown") else "")
            own = f"[role='{role}']" if node.attrs.get("role") == role else node.tag
            cfg = {"locator": self.inside(loc, container, node, own),
                   "type": "dropdown" if is_dropdown else "click"}
            several = is_dropdown and self.multiple(node)
            f = FieldDraft(self.unique(name, self.section_of(node)), cfg,
                           (label or base) + (" (several: \"A|B\")" if several else ""),
                           "dropdown" if is_dropdown else "switch",
                           node.attrs.get("aria-required") == "true" or "required" in node.attrs, hidden)
            f.disabled = "disabled" in node.attrs or node.attrs.get("aria-disabled") == "true"
            self.add(f)
            if is_dropdown:
                dropdowns.append(f.name)
        if dropdowns:
            several = [f.name for f in self.draft.fields if f.kind == "dropdown" and "several" in f.label]
            self.draft.notes.append(
                "Dropdowns (type dropdown) take the option's text in the step, e.g. "
                f'"{dropdowns[0]}": "<option text>" (or "index=0"); a box you type in is typed to filter first: '
                + ", ".join(dropdowns[:6]) + (" ..." if len(dropdowns) > 6 else "") + "."
                + (f' Several options at once (MultiSelect): {", ".join(several)} - "A|B" or a list.'
                   if several else ""))


    SKIP_ROWS = {"k-filter-row", "k-grouping-row", "k-footer-template", "k-grid-norecords", "k-detail-row",
                 "k-group-footer"}

    def in_grid(self, node: Node) -> bool:
        role = self.profile["grid_role"]
        return bool(role) and any(a.attrs.get("role") == role for a in node.ancestors())

    @staticmethod
    def _index(node: Node, attr: str = "aria-colindex") -> int:
        value = node.attrs.get(attr, "")
        return int(value) if value.isdigit() else 0

    def _heads(self, grid: Node) -> list[Node]:
        return [n for n in grid.walk() if n.tag == "th" and n.attrs.get("role") == "columnheader"
                and self._index(n)]

    @staticmethod
    def _title(th: Node) -> str:
        return (th.attrs.get("aria-label") or th.text()).strip()

    def grids(self) -> None:
        """Per grid: a filter per filterable column, a field per first-row cell, a row picker and row action buttons.
        With several grids each field carries "within" (see grid_anchor) and is named by its grid."""
        role = self.profile["grid_role"]
        found = [n for n in self.order if role and n.attrs.get("role") == role]
        used: set[str] = set()
        for number, grid in enumerate(found):
            owner = next((a for a in grid.ancestors() if "k-grid" in a.classes()), None)
            base = ".k-grid" if owner is not None else f"[role='{role}']"
            if len(found) == 1:
                self.grid(grid, base, "", owner)
                continue
            anchor, name = self.grid_anchor(grid, owner, base, found, number)
            while name in used:
                name += str(number + 1)
            used.add(name)
            first = len(self.draft.fields)
            self.grid(grid, base, name, owner)
            for f in self.draft.fields[first:]:  # the grid's fields: looked for inside that grid only
                f.cfg["locator"] = f.cfg["locator"][len(base):].strip()
                f.cfg["within"] = anchor

    def grid_anchor(self, grid: Node, owner: Node | None, base: str, found: list[Node], number: int) -> tuple[str, str]:
        """(the grid's container locator, a name) when the page has several grids, in order of preference:
        a component of the site's own that holds only this grid (app-document-grid), an ancestor with a fixed id,
        the section title before it, a column only it has, its position."""
        box = owner or grid
        others = [g for g in found if g is not grid]

        def alone(node: Node) -> bool:  # holds this grid and no other
            inside = {id(n) for n in node.walk()}
            return id(grid) in inside and not any(id(g) in inside for g in others)

        tags = [n.tag for n in self.order]
        for a in (box, *box.ancestors()):
            if a.tag.startswith("app-") and tags.count(a.tag) == 1 and alone(a):
                return a.tag + ("" if a is box else f" {base}"), pascal(a.tag[4:], 30)
            cid = a.attrs.get("id", "")
            if cid and not self.generated(cid) and alone(a):
                held = f"#{cid}" + ("" if a is box else f" {base}")
                return held, pascal(self.section_of(grid), 30) or pascal(cid, 30)
        title = self.section_of(grid)
        if title and "'" not in title:
            # every element whose whole text is the title must be followed first by this grid
            grids_at = [(self.position[id(g)], g) for g in found]
            ok = True
            hits = [n for n in self.order if n.text() == title and n.tag not in ("script", "style")]
            for n in hits:
                inside = {id(m) for m in n.walk()}
                after = next((g for pos, g in grids_at if pos > self.position[id(n)] and id(g) not in inside), None)
                ok = ok and after is grid
            if hits and ok:
                kind = owner.tag if owner is not None else "*[@role='grid']"
                return (f"xpath=//*[normalize-space()='{title}']/following::{kind}[1]", pascal(title, 30))
        titles = [{self._title(th) for th in self._heads(g)} for g in others]
        mine = set().union(*titles) if titles else set()
        own = next((th for th in self._heads(grid) if pascal(self._title(th)) and self._title(th) not in mine), None)
        if own is not None:
            t = self._title(own)
            has = f"[aria-label='{_q(t)}']" if own.attrs.get("aria-label") else f":text-is('{_q(t)}')"
            return f"{base}:has([role='columnheader']{has})", pascal(title, 30) or pascal(t, 30)
        return f":nth-match({base}, {number + 1})", pascal(title, 30) or f"Grid{number + 1}"

    PAGER = (("FirstPage", "Go to the first page"), ("PreviousPage", "Go to the previous page"),
             ("NextPage", "Go to the next page"), ("LastPage", "Go to the last page"))

    def grid(self, grid: Node, prefix: str, tag: str, owner: Node | None) -> None:
        """Filters, the first data row's cells, row actions by the row's text (`{value}`), and the pager."""
        p, d = self.profile, self.draft
        rows = [n for n in grid.walk() if n.tag == "tr"]
        heads = {self._index(th): self._title(th) for th in self._heads(grid)}
        filter_row = next((r for r in rows if "k-filter-row" in r.classes()), None)
        data_rows = [r for r in rows if not r.classes() & self.SKIP_ROWS and self._index(r, "aria-rowindex")
                     and any(isinstance(c, Node) and c.tag == "td" and c.attrs.get("role") == "gridcell"
                             for c in r.children)]
        data_row = next((r for r in data_rows if "k-master-row" in r.classes()), None) or \
            next(iter(data_rows), None)
        index = {"index": "0"}
        count = 0
        label = f"Grid {tag}" if tag else "Grid"
        if filter_row is not None:
            row_no = self._index(filter_row, "aria-rowindex")
            for cell in (c for c in filter_row.children if isinstance(c, Node)):
                where = f"{prefix} [aria-rowindex='{row_no}'] [aria-colindex='{self._index(cell)}']"
                check = next((n for n in cell.walk() if n.tag == "input"
                              and (n.attrs.get("type") or "") == "checkbox"), None)
                if check is not None:  # the box in the filter row selects every row
                    cls = self.label_class(self.labels_for.get(check.attrs.get("id", "")))
                    target = f"label.{cls}" if cls else "input[type='checkbox']"
                    self.add(FieldDraft(self.unique(f"{tag}SelectAll"),
                                        {"locator": f"{where} {target}", "type": "click" if cls else "checkbox"},
                                        "select every row", "checkbox"))
                    count += 1
                    continue
                box = next((n for n in cell.walk() if n.tag == "input"
                            and (n.attrs.get("type") or "text").lower() not in ("checkbox", "radio")), None)
                title = cell.attrs.get("aria-label", "")
                if box is None or not title:
                    continue
                cfg = {"locator": f"{where} [aria-label='{_q(box.attrs.get('aria-label') or title)}']",
                       "type": "text", **index}
                placeholder = box.attrs.get("placeholder", "")
                if _date_kind(box, placeholder):
                    cfg["typeKeys"], cfg["autoGen"] = True, p[f"{_date_kind(box, placeholder)}_autogen"]
                elif _autogen(p, title, placeholder):
                    cfg["autoGen"] = _autogen(p, title, placeholder)
                name = self.unique(f"{tag}{pascal(title)}")
                self.add(FieldDraft(name, cfg, title, "text"))
                count += 1
                operator = next((n for n in cell.walk() if n.attrs.get("role") == "combobox"
                                 and n.tag not in ("input", "select")), None)
                if operator is not None:  # "Contains", "Is equal to", ...: a dropdown of its own
                    self.add(FieldDraft(self.unique(f"{name}Operator"),
                                        {"locator": f"{where} {operator.tag}[role='combobox']", "type": "dropdown"},
                                        operator.attrs.get("aria-label", "filter operator"), "dropdown"))
                    count += 1
        if data_row is None:
            empty = any("k-grid-norecords" in r.classes() for r in rows)
            d.notes.append(f"{label}: {count} filter field(s); it had "
                           f"{'no records' if empty else 'no data row'} when the page was captured, so its cell "
                           "and row action fields are left out: capture it with at least one row.")
        else:
            row_no = self._index(data_row, "aria-rowindex")
            row = f"{prefix} tr:has(:text-is('{{value}}'))"  # a cell's exact text: NA-0081-23 is not NA-0081-23-1
            for cell in (c for c in data_row.children if isinstance(c, Node) and c.tag == "td"):
                column = self._index(cell)
                title = heads.get(column, "")
                box = next((n for n in cell.walk() if n.tag == "input"
                            and (n.attrs.get("type") or "") == "checkbox"), None)
                if box is not None:  # one row picker: the test says which row, by its text
                    cls = self.label_class(self.labels_for.get(box.attrs.get("id", "")))
                    self.add(FieldDraft(self.unique(f"{tag}SelectRow"),
                                        {"locator": f"{row} {f'label.{cls}' if cls else 'input[type=checkbox]'}",
                                         "type": "click", **index}, title or "select a row", "row"))
                    count += 1
                    continue
                if not pascal(title) or not column or any(
                        n.attrs.get("title") and p["grid_action_class"] in n.classes() for n in cell.walk()
                        if p["grid_action_class"]):
                    continue  # "#" (the row number) and the action column are not values to read
                name = self.unique(f"{tag}{pascal(title)}")
                self.add(FieldDraft(name, {"locator": f"{prefix} [aria-rowindex='{row_no}'] "
                                                      f"[aria-colindex='{column}']", "type": "text", **index},
                                    title, "cell"))
                count += 1
                if any(n.tag == "a" and n.text() for n in cell.walk()):  # the record's own link (its ID)
                    self.add(FieldDraft(self.unique(f"{name}Link"),
                                        {"locator": f"{row} [aria-colindex='{column}'] a", "type": "link", **index},
                                        f"open the row's {title}", "row"))
                    count += 1
            seen: set[str] = set()  # row actions and status icons, from every row: some only show on some rows
            for r in data_rows:
                for n in r.walk():
                    title = (n.attrs.get("title") or "").strip()
                    if not title or title in seen or n.tag in ("td", "tr") or not pascal(title):
                        continue
                    seen.add(title)
                    action = bool(p["grid_action_class"]) and p["grid_action_class"] in n.classes()
                    self.add(FieldDraft(self.unique(f"{tag}{pascal(title)}{'' if action else 'Icon'}"),
                                        {"locator": f"{row} [title='{_q(title)}']", "type": "button", **index},
                                        title, "row"))
                    count += 1
        if owner is not None:
            titles = {n.attrs.get("title") for n in owner.walk() if any(a.tag == "kendo-pager" for a in n.ancestors())}
            for name, title in self.PAGER:
                if title in titles:
                    self.add(FieldDraft(self.unique(f"{tag}{name}"),
                                        {"locator": f"{prefix} [title='{title}']", "type": "button"}, title, "pager"))
                    count += 1
            if any((n.attrs.get("title") or "").startswith("Page ") for n in owner.walk()):
                self.add(FieldDraft(self.unique(f"{tag}GoToPage"),
                                    {"locator": f"{prefix} [title='Page {{value}}']", "type": "button"},
                                    "the page number to open", "pager"))
                count += 1
            if any(n.attrs.get("aria-label") == "items per page" for n in owner.walk()):
                self.add(FieldDraft(self.unique(f"{tag}ItemsPerPage"),
                                    {"locator": f"{prefix} [aria-label='items per page']", "type": "dropdown"},
                                    "items per page", "dropdown"))
                count += 1
        if data_row is not None:
            d.notes.append(f"{label}: {count} field(s): filters, the first data row's cells (row {row_no}), row "
                           "actions and the pager. Row pickers, links and action icons take a cell's exact text: "
                           '"Edit": "DICT.InitAppID" clicks Edit on the row that shows that id (the first such row; '
                           '"Broome && High" for a row with both; a list ["NA-1", "NA-2"] for several rows).')


    def in_nav(self, node: Node) -> bool:
        marks = set(self.profile["nav_markers"])
        return bool(marks) and any(a.tag in marks or a.classes() & marks for a in (node, *node.ancestors()))

    @staticmethod
    def dialog_of(node: Node) -> str:
        """The selector of the dialog a node sits in ("" outside one): role=dialog, <dialog>, Kendo, Material,
        Bootstrap."""
        for a in node.ancestors():
            if a.attrs.get("role") in ("dialog", "alertdialog"):
                return f"[role='{a.attrs['role']}']"
            if a.tag in ("dialog", "kendo-dialog", "kendo-window", "mat-dialog-container"):
                return a.tag
            if "modal" in a.classes():
                return ".modal"
        return ""

    def in_grid_area(self, node: Node) -> bool:
        """Inside a grid, its pager or its toolbar: what the grid reader covers."""
        return self.in_grid(node) or any("k-grid" in a.classes() for a in (node, *node.ancestors()))

    def links(self) -> None:
        texts = [n.text() for n in self.order if n.tag == "a"]
        for n in self.order:
            text = n.text() if n.tag == "a" else ""
            if not text or "btn" in n.classes() or self.in_nav(n) or self.in_grid_area(n) \
                    or any(a.tag == "table" or a.attrs.get("role") == "tab" for a in n.ancestors()):
                continue  # a link in a data table is a value (an id, a name), not a part of the page
            cfg = {"locator": _exact_text("a", text), "type": "link"}
            if texts.count(text) > 1:
                cfg["index"] = str(sum(1 for m in self.order[:self.position[id(n)]]
                                       if m.tag == "a" and m.text() == text))
            name = pascal(text, 40)
            self.add(FieldDraft(self.unique(name if name not in self.taken else name + "Link", self.section_of(n)),
                                cfg, text, "link",
                                hidden=_hidden_by_ancestor(n, self.profile["hidden_attr"],
                                                           self.profile["hidden_classes"])))

    INTERNAL = ("k-input-button", "k-pager-nav", "k-icon-button")
    # library components whose inner parts (toggle buttons, icons) belong to the component, not to the page
    WIDGET_TAGS = ("kendo-pager", "kendo-date", "kendo-time", "kendo-dropdown", "kendo-combo", "kendo-multiselect",
                   "kendo-textbox", "kendo-numeric", "kendo-masked", "kendo-contextmenu", "kendo-icon", "kendo-svgicon",
                   "kendo-switch", "kendo-upload", "kendo-fileselect", "mat-checkbox", "mat-radio", "mat-select",
                   "mat-form-field", "mat-slide-toggle", "mat-datepicker", "mat-chip")

    def icons(self) -> None:
        """A titled element with no text of its own (an icon: Edit, Go to Top, a sidebar entry): a click on it."""
        def plain(n: Node) -> bool:
            return bool(n.attrs.get("title", "").strip()) and not self.in_nav(n) and not self.in_grid_area(n) \
                and n.tag not in ("input", "select", "textarea", "label", "th", "td", "tr", "abbr") \
                and not n.classes() & set(self.INTERNAL) and n.attrs.get("role") != "tab" \
                and not any(a.tag.startswith(self.WIDGET_TAGS) or a.attrs.get("role") in ("tab", "dialog")
                            for a in n.ancestors()) \
                and not (n.tag in ("a", "button") and n.text())
        found = [n for n in self.order if plain(n)]
        for n in found:
            title = n.attrs["title"].strip()
            if not pascal(title):
                continue
            loc = f"{n.tag}[title='{_q(title)}']"
            same = [m for m in found if m.tag == n.tag and m.attrs["title"].strip() == title]
            cfg = {"locator": loc, "type": "button"}
            if len(same) > 1:
                cfg["index"] = str(same.index(n))
            name = pascal(title, 40) + ("" if n.tag in ("a", "button") else "Icon")
            if len(same) > 1:  # one Edit per section: named by its section
                name = pascal(self.section_of(n), 30) + name
            self.add(FieldDraft(self.unique(name), cfg, title, "icon",
                                hidden=_hidden_by_ancestor(n, self.profile["hidden_attr"],
                                                           self.profile["hidden_classes"])))


    def buttons(self) -> None:
        p = self.profile
        found: list[FieldDraft] = []
        for n in self.order:
            if n.tag == "input" and (n.attrs.get("type") or "").lower() in ("button", "submit"):
                text = n.attrs.get("value", "").strip()
                loc = f"input[type='{n.attrs['type'].lower()}'][value='{_q(text)}']"
            elif n.tag == "button" or (n.tag == "a" and "btn" in n.classes()):
                text = n.text()
                loc = _exact_text("a.btn" if n.tag == "a" else n.tag, text)
            else:
                continue
            if not text or text.isdigit() or self.in_grid_area(n) or self.in_nav(n) \
                    or "kendopagerfocusable" in n.attrs or any(a.tag == "kendo-pager" for a in n.ancestors()):
                continue
            name = pascal(text, 40)
            if not name:
                continue
            dialog = self.dialog_of(n)
            if dialog:  # a confirmation's Yes / OK: held by the dialog, so the page's own buttons are not taken
                loc = ", ".join(f"{dialog} {part.strip()}" for part in loc.split(", "))
                name = "Dialog" + name
            f = FieldDraft(self.unique(name if name not in self.taken else name + "Button"),
                           {"locator": loc, "type": "button"}, text, "button",
                           hidden=_hidden_by_ancestor(n, p["hidden_attr"], p["hidden_classes"]))
            f.disabled = "disabled" in n.attrs
            self.add(f)
            found.append(f)
        usable = [f for f in found if not f.disabled and not f.hidden and not f.name.startswith("Dialog")]
        for wanted in p["forward_buttons"]:
            pick = next((f for f in usable if f.label.lower() == wanted), None)
            if pick is not None:
                pick.forward = True
                break
        if found and not any(f.forward for f in found):
            self.draft.notes.append("None of the buttons is a known forward button ("
                                    + ", ".join(p["forward_buttons"]) + "); add the click that moves on yourself.")


    def finish(self) -> None:
        d, p = self.draft, self.profile
        question, source = "", {}  # the last question the page showed; the one that came before each hidden wrapper
        for f in d.fields:
            if f.hidden and f.hidden_root:
                if f.hidden_root not in source and question:
                    source[f.hidden_root] = question
                if f.hidden_root in source:  # one entry per hidden question or option group, not per answer
                    items = d.reveals.setdefault(source[f.hidden_root], [])
                    if (f.group or f.name) not in items:
                        items.append(f.group or f.name)
            elif not f.hidden and (f.kind == "choice" and f.option == "Yes" or f.kind == "option"):
                question = f.group
        buttons: list[tuple[str, bool]] = []
        for n in self.root.walk():
            text = ""
            if n.tag == "input" and (n.attrs.get("type") or "").lower() in ("button", "submit"):
                text = n.attrs.get("value", "")
            elif n.tag == "button" or (n.tag == "a" and "btn" in n.classes()):
                text = n.text()
            if text.strip():
                buttons.append((text.strip().lower(), "btn-primary" in n.classes()))
        forward = [(p["buttons"][t], primary) for t, primary in buttons
                   if t in p["buttons"] and p["buttons"][t] not in ("Back", "Exit application")]
        d.common_action = next((a for a, primary in forward if primary), forward[0][0] if forward else "")
        if not d.fields:
            d.notes.append("No fields were found in this HTML.")
        if p["button_fields"]:  # the buttons are fields: the main step clicks the forward one itself
            d.common_action = ""
        elif not buttons:
            d.notes.append("The HTML has no buttons, so the step ends with the default common action "
                           f"({p['default_common_action']}); check it is the one this page needs.")
            d.common_action = p["default_common_action"]
        elif not d.common_action:
            d.notes.append("None of the page's buttons is a known common action; add the step that moves on "
                           "yourself.")
        if any(n.tag == "a" and "add-new-instance" in n.classes() for n in self.root.walk()):
            d.notes.append("The page has Add New links (a list of records): add those as click fields by hand; "
                           "the builder does not read lists.")
        needs = [f.name for f in d.fields if f.required and not f.hidden and f.kind in ("text", "split")
                 and not f.cfg.get("autoGen")]
        if needs:
            d.notes.append("Required, but no autoGen rule fits the label, so the step leaves them out: "
                           + ", ".join(needs) + ". Give them a value in the step or add a rule.")
        no_rule = [f.name for f in d.fields if f.required and not f.hidden and f.kind == "select"
                   and not f.cfg.get("autoGen") and not f.preselected and f.options]
        if no_rule:
            d.notes.append("Required selects with no rule use their first option: " + ", ".join(no_rule) + ".")
        hosts = [n.tag for n in self.root.walk() if re.search(r"dialog|pop-?up|modal", n.tag)
                 and not any(isinstance(c, Node) for c in n.children)]
        if hosts:
            d.notes.append("Dialogs are only in the HTML while they are open (" + ", ".join(sorted(set(hosts)))
                           + " is empty): capture the page with the dialog open to get its buttons.")
        nav = [n for n in self.root.walk() if n.tag in ("a", "button") and self.in_nav(n)]
        if nav:
            d.notes.append(f"The navigation menu ({len(nav)} links and buttons) is left out: it is the same on every "
                           "screen, so keep it in one page of its own (as Misc/DashboardNavigation does).")
        if any(n.tag in p["loader_markers"] or n.classes() & set(p["loader_markers"]) for n in self.root.walk()):
            d.notes.append("The page has a loading indicator: start the step with a wait for it to go "
                           "(CUSTOMFIELD_WAITWHILELOADING) so the first field is not filled while it spins.")
        rows = [f.name for f in d.fields if f.kind == "row" and "tr:has(:text-is('{value}'))" not in f.cfg["locator"]]
        if rows:
            d.notes.append("A list of records to pick from: " + ", ".join(rows)
                           + " - the step must say which row, by its text.")
        for question_name, shown in d.reveals.items():
            d.notes.append(f"{', '.join(shown[:6])}{' ...' if len(shown) > 6 else ''} "
                           f"{'was' if len(shown) == 1 else 'were'} hidden when the page was captured; "
                           f"probably revealed by {question_name} (assumed from the page order).")
        if self.skipped:
            d.notes.append(f"{self.skipped} control(s) had no stable id or name to build a locator from and were "
                           "left out.")


class HtmlError(ValueError):
    """The HTML cannot be read as a page (the message says why, in words for the person who pasted it)."""


def build(html: str, profile: dict | None = None) -> PageDraft:
    """The page draft for a page's HTML (profile: see page_conventions; detected from the HTML when omitted)."""
    try:
        return _Builder(html, profile or page_conventions.detect(html)).run()
    except RecursionError:  # elements nested thousands deep: not a page a person built
        raise HtmlError("This HTML is nested too deeply to read; compact it first (tools/compact_html.py).") from None
