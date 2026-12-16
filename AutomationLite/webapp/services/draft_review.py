"""Read-only, value-free review. Never apply a generated suggestion."""
from difflib import SequenceMatcher
from pathlib import Path

from utils.steps_v2 import form_data
from webapp.services.workbench import snapshot


def changes(old, new, path="$"):
    """Expose paths and change types only. Step and field order matter to the runner."""
    if isinstance(old, dict) and isinstance(new, dict):
        if list(old) != list(new) and old.keys() == new.keys():
            yield f"Reordered · {path}"
        for key in dict.fromkeys([*old, *new]):
            if key not in old or key not in new:
                yield f"{'Added' if key in new else 'Removed'} · {path}.{key}"
            else:
                yield from changes(old[key], new[key], f"{path}.{key}")
    elif isinstance(old, list) and isinstance(new, list):
        for i in range(max(len(old), len(new))):
            if i >= min(len(old), len(new)):
                yield f"{'Added' if i >= len(old) else 'Removed'} · {path}[{i}]"
            else:
                yield from changes(old[i], new[i], f"{path}[{i}]")
    elif type(old) is not type(new) or old != new:
        yield f"Changed · {path}"


def shape(steps):
    sequence = []
    for step in steps:
        if not isinstance(step, dict):
            continue
        for kind in ("screen", "commonAction", "testCase"):
            if isinstance(step.get(kind), str):
                sequence.append((kind, step[kind]))
                if kind == "screen":
                    sequence.extend(("field", field) for field in form_data(step))
                break
    return sequence


def peers(model, system, draft):
    current = shape(draft.get("steps", []))
    source = draft.get("testCaseID")
    found = []
    for (sys, tid), node in model.tests.items():
        if sys != system or tid == source or node.folder != system:
            continue
        other = shape(node.steps)
        if current and other and set(current).intersection(other):
            score = SequenceMatcher(None, current, other, autojunk=False).ratio()
            if score >= .25:
                found.append((round(score * 100), tid, node.rel, node.index))
    return sorted(found, key=lambda x: (-x[0], x[1]))[:8]


def diagnose(svc, system, data, page):
    if page:
        svc.pom.validate(data)
        return [], []
    check = svc.tests.validate(system, data)
    return check.errors, check.warnings


def review(svc, system, rel, index, digest, draft):
    page = index is None
    old, current = svc.pom.load(system, rel) if page else svc.tests.get(system, rel, index)
    if current != digest:
        raise ValueError("The file changed on disk. Compare with History before saving.")
    model = snapshot(svc)
    errors, warnings = diagnose(svc, system, draft, page)
    if page:
        name = Path(rel).stem
        pages = {name}
        refs = svc.pom.list_pages(system)
        while more := {r.name for r in refs if pages.intersection(r.uses)} - pages:
            pages.update(more)
        affected = {tid for p in pages for tid in model.tests_reaching(system, page=p)}
        similar = []
    else:
        affected = set(model.tests_reaching(system, test=old.get("testCaseID")))
        similar = peers(model, system, draft)
        refs, _ = svc.tests.list_tests(system)
        if any(r.test_id == draft.get("testCaseID") and (r.file, r.index) != (rel, index) for r in refs):
            warnings.append("Duplicate test ID. Verify the file and case before launching.")
    return list(changes(old, draft)), sorted(affected), similar, errors, warnings
