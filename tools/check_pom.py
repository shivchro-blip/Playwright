"""Check a system's page objects (POMs) against its test cases.

The runner finds a screen by file name only: every .json under Pages/<SYSTEM> is stored as
screen_config_cache[<file name without .json>] and the LAST file found wins. Two POMs with the same file name in
different folders therefore shadow each other, and which one wins depends on the order the OS lists the folders.

Checks (exit code 1 if any ERROR):
  ERROR  duplicate screen name (same file name in two folders)
  ERROR  a POM or test file is not valid JSON
  ERROR  a test step uses a screen that has no POM
  ERROR  a test step fills a field that the screen's POM does not define
  ERROR  a POM "fullpath" that is not a full URL (the page cannot be opened with it; use "path" or remove it)
  ERROR  test case metadata: testCaseID must equal the file name, tags must be [<SYSTEM>, <code>, "smoke", <testCaseID>]
  ERROR  description empty or cut off (ends with "and", "complete", "...", ",")
  WARN   a test step calls a common action that <workspace>/Tests/com does not define
  WARN   a POM field's autoGen rule is not in <workspace>/Data/rand_gen_rules.json (or is not "name" / "name(...)")
  WARN   two fields of a POM find the same element but generate different values (autoGen): the later one overwrites
         the earlier when a step fills the whole page
  INFO   POMs that no test uses

Usage:
  python check_pom.py <Pages/SYSTEM folder> <MasterRegressionSuite folder> [--order alpha|reverse] [--strict]
--order picks which duplicate "wins" when simulating the loader, so a duplicate shows the failure it would cause.
<SYSTEM> is the name of the Pages folder.
--strict counts the warnings as errors. (The workspace is the folder that holds Pages/; the warnings are skipped
when it has no Tests/com or Data/rand_gen_rules.json.)
"""
import json
import os
import re
import sys
from collections import defaultdict
from urllib.parse import urlparse

SKIP_PREFIXES = ("CUSTOMFIELD_",)


def load(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def scan_poms(pages_dir, order):
    found = defaultdict(list)
    errors = []
    for dirpath, dirnames, filenames in os.walk(pages_dir):
        dirnames.sort(reverse=(order == "reverse"))
        for fn in sorted(filenames, reverse=(order == "reverse")):
            if fn.endswith(".json"):
                found[fn[:-5]].append(os.path.join(dirpath, fn))
    poms = {}
    for name, paths in found.items():
        if len(paths) > 1:
            rel = [os.path.relpath(p, pages_dir) for p in paths]
            errors.append(f"duplicate screen name '{name}': {', '.join(rel)} (the last one wins)")
        try:
            poms[name] = set(load(paths[-1]).get("fields", {}))
        except (OSError, ValueError) as e:
            errors.append(f"invalid POM {os.path.relpath(paths[-1], pages_dir)}: {e}")
    return poms, errors


def steps_with_screen(node):
    if isinstance(node, dict):
        if isinstance(node.get("screen"), str):
            yield node
        for v in node.values():
            yield from steps_with_screen(v)
    elif isinstance(node, list):
        for v in node:
            yield from steps_with_screen(v)


def common_actions_called(node):
    """Every "commonAction" name a test file calls."""
    if isinstance(node, dict):
        if isinstance(node.get("commonAction"), str):
            yield node["commonAction"]
        for v in node.values():
            yield from common_actions_called(v)
    elif isinstance(node, list):
        for v in node:
            yield from common_actions_called(v)


def step_fields(step):
    keys = list((step.get("formData") or {}).keys())
    keys += [d.get("field") for d in step.get("do", []) if isinstance(d, dict) and d.get("field")]
    for k in keys:
        base = k.split("|")[0]
        if not base.startswith(SKIP_PREFIXES):
            yield base


def check_metadata(fn, doc, errors, system):
    stem = fn[:-5]
    for tc in doc.get("testCases", []):
        tid = tc.get("testCaseID")
        tags = tc.get("tags") or []
        if tid != stem:
            errors.append(f"{fn}: testCaseID '{tid}' does not match the file name")
        if len(tags) != 4 or tags[0] != system or tags[2] != "smoke" or tags[3] != tid:
            errors.append(f"{fn}: tags {tags} should be [\"{system}\", <code>, \"smoke\", \"{tid}\"]")
        desc = (tc.get("description") or "").strip()
        if not desc or desc.endswith(("and", "complete", "...", ",", ":")):
            errors.append(f"{fn}: description is empty or cut off: '{desc[-40:]}'")


def workspace_of(pages_dir):
    """<workspace> for <workspace>/Pages/<SYSTEM>."""
    return os.path.dirname(os.path.dirname(os.path.abspath(pages_dir)))


def defined_common_actions(workspace):
    """The common action names of <workspace>/Tests/com (every .json there), or None when there is no such folder."""
    folder = os.path.join(workspace, "Tests", "com")
    if not os.path.isdir(folder):
        return None
    names = set()
    for dirpath, _, filenames in os.walk(folder):
        for fn in filenames:
            if fn.endswith(".json"):
                try:
                    names |= set(load(os.path.join(dirpath, fn)).get("commonActions") or {})
                except (OSError, ValueError, AttributeError):
                    pass  # the runner skips an unreadable file too
    return names


def autogen_rules(workspace):
    """The rule names of <workspace>/Data/rand_gen_rules.json, or None when it is missing or unreadable."""
    path = os.path.join(workspace, "Data", "rand_gen_rules.json")
    try:
        return set(load(path).get("rand_gen_rules") or {})
    except (OSError, ValueError, AttributeError):
        return None


def autogen_problems(pages_dir, rules):
    """One line per POM field whose autoGen the runner could not resolve."""
    out = []
    for dirpath, _, filenames in os.walk(pages_dir):
        for fn in sorted(filenames):
            if not fn.endswith(".json"):
                continue
            try:
                fields = load(os.path.join(dirpath, fn)).get("fields") or {}
            except (OSError, ValueError, AttributeError):
                continue  # reported as an invalid POM
            rel = os.path.relpath(os.path.join(dirpath, fn), pages_dir).replace(os.sep, "/")
            for name, cfg in fields.items():
                rule = cfg.get("autoGen") if isinstance(cfg, dict) else None
                if not rule:
                    continue
                match = re.match(r"^(\w+)(\(.*\))?$", str(rule).strip(), re.S)
                if not match:
                    out.append(f"{rel}: field '{name}' autoGen '{rule}' is not \"name\" or \"name(...)\"")
                elif match.group(1) not in rules:
                    out.append(f"{rel}: field '{name}' autoGen rule '{match.group(1)}' is not in rand_gen_rules.json")
    return out


LOOKUP_KEYS = ("locator", "role", "name", "nested", "label", "text", "placeholder", "contains", "index", "within")


def same_element_problems(pages_dir):
    """One line per set of POM fields that are looked up the same way but whose autoGen rules differ."""
    out = []
    for dirpath, _, filenames in os.walk(pages_dir):
        for fn in sorted(filenames):
            if not fn.endswith(".json"):
                continue
            try:
                fields = load(os.path.join(dirpath, fn)).get("fields") or {}
                found = defaultdict(list)
                for name, cfg in fields.items():
                    lookup = {k: cfg[k] for k in LOOKUP_KEYS if cfg.get(k) not in (None, "")}
                    if set(lookup) - {"index", "within"} and cfg.get("autoGen"):
                        found[json.dumps(lookup, sort_keys=True)].append((name, str(cfg["autoGen"])))
            except (OSError, ValueError, AttributeError):
                continue  # reported as an invalid POM
            rel = os.path.relpath(os.path.join(dirpath, fn), pages_dir).replace(os.sep, "/")
            for same in found.values():
                if len({rule for _, rule in same}) > 1:
                    listed = ", ".join(f"'{name}' ({rule})" for name, rule in same)
                    out.append(f"{rel}: fields {listed} find the same element but generate different values")
    return out


def fullpath_problems(pages_dir):
    """One line per POM whose "fullpath" is not an absolute URL: page.goto() fails on it ("invalid URL")."""
    out = []
    for dirpath, _, filenames in os.walk(pages_dir):
        for fn in sorted(filenames):
            if not fn.endswith(".json"):
                continue
            try:
                value = load(os.path.join(dirpath, fn)).get("fullpath")
            except (OSError, ValueError, AttributeError):
                continue  # reported as an invalid POM
            if value is None:
                continue
            parts = urlparse(value.strip()) if isinstance(value, str) else None
            if not parts or not ((parts.scheme in ("http", "https") and parts.netloc) or parts.scheme in ("file", "about")):
                rel = os.path.relpath(os.path.join(dirpath, fn), pages_dir).replace(os.sep, "/")
                out.append(f"{rel}: \"fullpath\" {value!r} is not a full URL (use \"path\", or remove it)")
    return out


def main(argv):
    argv = list(argv)
    if any(a in ("-h", "--help") for a in argv[1:]):
        print(__doc__)
        return 0
    order = "alpha"
    if "--order" in argv:
        i = argv.index("--order")
        order = argv[i + 1] if i + 1 < len(argv) else ""
        del argv[i:i + 2]
    strict = "--strict" in argv
    argv = [a for a in argv if a != "--strict"]
    if len(argv) != 3 or order not in ("alpha", "reverse"):
        print(__doc__.strip().split("Usage:", 1)[1].strip(), file=sys.stderr)
        return 2
    pages_dir, tests_dir = argv[1], argv[2]
    workspace = workspace_of(pages_dir)
    actions = defined_common_actions(workspace)
    rules = autogen_rules(workspace)
    warnings = []
    poms, errors = scan_poms(pages_dir, order)
    errors += fullpath_problems(pages_dir)
    used = set()
    for dirpath, _, filenames in os.walk(tests_dir):
        for fn in sorted(filenames):
            if not fn.endswith(".json"):
                continue
            path = os.path.join(dirpath, fn)
            try:
                doc = load(path)
            except (OSError, ValueError) as e:
                errors.append(f"invalid test file {fn}: {e}")
                continue
            check_metadata(fn, doc, errors, os.path.basename(os.path.abspath(pages_dir)))
            if actions is not None:
                for name in common_actions_called(doc):
                    if name not in actions:
                        warnings.append(f"{fn}: common action '{name}' is not defined in Tests/com")
            for step in steps_with_screen(doc):
                screen = step["screen"]
                used.add(screen)
                if screen not in poms:
                    errors.append(f"{fn}: screen '{screen}' has no POM")
                    continue
                for field in step_fields(step):
                    if field not in poms[screen]:
                        errors.append(f"{fn}: screen '{screen}' has no field '{field}'")
    if rules is not None:
        warnings += autogen_problems(pages_dir, rules)
    warnings += same_element_problems(pages_dir)
    for e in sorted(set(errors)):
        print("ERROR ", e)
    for w in sorted(set(warnings)):
        print("WARN  ", w)
    unused = sorted(set(poms) - used)
    if unused:
        print("INFO   POMs no test uses:", ", ".join(unused))
    print(f"{len(poms)} screens, {len(set(errors))} error(s), {len(set(warnings))} warning(s)")
    return 1 if errors or (strict and warnings) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
