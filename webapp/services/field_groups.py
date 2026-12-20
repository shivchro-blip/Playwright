"""Yes/No field pairs (X_Yes, X_No) shown as one choice; the saved entry is unchanged. No UI imports."""
from __future__ import annotations

from typing import Iterable

OPTIONS = ("Yes", "No")  # the labels of a pair; the field names end in _Yes / _No
DEFAULT_OPTION = "No"  # the one added by "all page fields" (the answer that leaves the page's other questions hidden)


def split_option(name: str) -> tuple[str, str]:
    """('ChildSupport', 'No') for 'ChildSupport_No'; (name, '') for a field that is not an option."""
    for option in OPTIONS:
        suffix = f"_{option}"
        if name.endswith(suffix) and len(name) > len(suffix):
            return name[: -len(suffix)], option
    return name, ""


def choice_groups(names: Iterable[str]) -> dict[str, dict[str, str]]:
    """base -> {option: field name} for every base that has both a _Yes and a _No field, in page order."""
    found: dict[str, dict[str, str]] = {}
    for name in names:
        base, option = split_option(name)
        if option:
            found.setdefault(base, {})[option] = name
    return {base: options for base, options in found.items() if len(options) == len(OPTIONS)}


def fields_to_add(names: Iterable[str], taken: Iterable[str] = ()) -> list[str]:
    """Fields "add all page fields" adds: one per Yes/No pair (DEFAULT_OPTION), none for a pair already on the step."""
    names, taken = list(names), set(taken)
    groups = choice_groups(names)
    answered = {base for base, options in groups.items() if taken & set(options.values())}
    out: list[str] = []
    for name in names:
        if name in taken:
            continue
        base, option = split_option(name)
        if base in groups and option:
            if base in answered or option != DEFAULT_OPTION:
                continue
        out.append(name)
    return out
