"""Read-only locator inventory and narrow, optimistic bulk edits."""
from __future__ import annotations

import copy
import json
import re
from collections import defaultdict

from webapp.services.json_files import safe_path, write_json
from webapp.services.locator_suggest import KEYS
from webapp.services.workbench import snapshot

TEMPLATES = {
    "Fill by label": {"type": "text", "label": "Email"},
    "Sequential typing": {"type": "text", "typeKeys": True, "label": "Account number"},
    "Native dropdown": {"type": "select", "label": "Country"},
    "Custom dropdown (Kendo, Material)": {"type": "dropdown", "label": "County"},
    "Searchable input": {"type": "text", "role": "combobox", "name": "City"},
    "Date input": {"type": "text", "label": "Start date"},
    "Date picker": {"type": "datepicker", "label": "Start date"},
    "Upload": {"type": "document", "locator": "input[type=file]"},
    "File chooser": {"type": "fileChooserDocument", "role": "button", "name": "Upload"},
    "Submit": {"type": "button", "role": "button", "name": "Submit"},
    "Checkbox": {"type": "checkbox", "label": "I agree"},
    "Press key": {"type": "keyboard", "locator": "[data-testid='search']"},
    "Table": {"type": "table", "locator": "[data-testid='results']"},
}


def quality(cfg):
    locator = str(cfg.get("locator", ""))
    if cfg.get("index") is not None or re.search(r"nth-|^/|xpath=|[a-f0-9]{10,}", locator):
        return "Review position or generated ID"
    if (cfg.get("role") and cfg.get("name")) or "data-testid" in locator or (not locator and cfg.get("label")):
        return "Role, label or test ID"
    return "Check stability" if locator else "Check context"


def catalog(svc, system):
    model = snapshot(svc)
    reach = defaultdict(set)
    for s, tid in model.tests:
        if s == system:
            for key in model.footprint(system, tid).fields:
                reach[key].add(tid)
    grouped = defaultdict(list)
    pages = svc.pom.screen_index(system)
    entries = []
    for page in sorted(pages):
        raw = svc.pom.raw(system, page, pages) or {}
        for name, cfg in svc.pom.expanded_fields(system, raw).items():
            keys = {k: cfg[k] for k in (*KEYS, "within") if k in cfg}
            expr = json.dumps(keys, sort_keys=True, ensure_ascii=False)
            item = dict(page=page, field=name, selector=expr, cfg=cfg, quality=quality(cfg),
                        uses=reach[page, name], peers=[], duplicate="")
            if keys:
                grouped[expr].append(item)
            entries.append(item)
    for group in grouped.values():
        if len(group) > 1:
            variants = {json.dumps(row["cfg"], sort_keys=True) for row in group}
            names = [f"{row['page']}.{row['field']}" for row in group]
            for row in group:
                row["peers"] = names
                row["duplicate"] = "Review reuse" if len(variants) == 1 else "Shared selector, different behavior"
    return entries


def bulk_preview(svc, system, rel, indices, add, remove):
    data, digest = svc.tests.load_file(system, rel)
    draft = copy.deepcopy(data)
    changes = []
    if not indices or not add and not remove:
        raise ValueError("Select tests and specify a tag change.")
    for i in indices:
        tc = draft["testCases"][i]
        before = tc.get("tags") or []
        after = list(dict.fromkeys([*(t for t in before if t not in remove), *add]))
        if not after:
            raise ValueError(f"{tc['testCaseID']} would have no tags.")
        if before != after:
            tc["tags"] = after
            changes.append((tc["testCaseID"], before, after))
    if not changes:
        raise ValueError("No tags would change.")
    return changes, draft, digest


def save_bulk(svc, system, rel, preview):
    _, data, digest = preview
    write_json(safe_path(svc.tests.suite_dir(system), rel), data, digest)
