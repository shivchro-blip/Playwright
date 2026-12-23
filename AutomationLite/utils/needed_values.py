"""The saved values (DICT.name) a test reads and does not save itself, for the paused panel to ask for."""
from __future__ import annotations

import re

from utils import steps_v2

READ = re.compile(r"DICT\.(\w+)")
# custom fields written "Name|...": these save the value called Name
SAVES = ("CUSTOMFIELD_SAVEFIELD", "CUSTOMFIELD_SAVEREQUIRED", "CUSTOMFIELD_SAVECOUNT", "CUSTOMFIELD_SAVELOCATOR",
         "CUSTOMFIELD_SAVELISTFIELD")


def needed_values(steps: list, common_actions: dict, reusable_tests: dict, have=()) -> list[str]:
    """Names read by these steps before any of them saves it, in the order they are read. `have`: names that have a
    value already. Common actions and reused test cases are followed."""
    saved = {str(name).split("[")[0] for name in have}
    needed: list[str] = []
    open_tests: set[str] = set()

    def read(value) -> None:
        if isinstance(value, str):
            for name in READ.findall(value):
                want(name)
        elif isinstance(value, dict):
            for item in value.values():
                read(item)
        elif isinstance(value, list):
            for item in value:
                read(item)

    def want(name: str) -> None:
        if name and name not in saved and name not in needed:
            needed.append(name)

    def screen(step: dict) -> None:
        for key, value in (step.get("formData") or {}).items():
            field = str(key).split("|")[0]
            read(str(key))
            read(value)
            if not isinstance(value, str):
                continue
            parts = value.split("|")
            if field == "CUSTOMFIELD_FILLFIELD":
                want(parts[0].strip())
            elif field in SAVES:
                saved.add(parts[0].strip())
            elif parts[0] == "save" and len(parts) > 3:  # a table cell: "save|row|column|Name"
                saved.add(parts[-1].strip())

    def walk(items: list) -> None:
        for raw in items or []:
            if not isinstance(raw, dict):
                continue
            step = steps_v2.to_v1(raw)
            if "commonAction" in step:
                read(step.get("loop"))
                override = steps_v2.parse_override(step.get("override"))
                for inner in steps_v2.expand_common(common_actions.get(step["commonAction"], {}), step):
                    if override and inner.get("screen") == override[0]:
                        inner.setdefault("formData", {})[override[1]] = override[2]
                    screen(inner)
            elif "testCase" in step:
                test_id = str(step["testCase"])
                if test_id not in open_tests:  # a test that reuses itself is not followed round again
                    open_tests.add(test_id)
                    walk((reusable_tests.get(test_id) or {}).get("steps") or [])
                    open_tests.discard(test_id)
            else:
                screen(step)

    walk(steps)
    return needed
