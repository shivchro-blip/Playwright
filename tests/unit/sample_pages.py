"""The made-up sample pages the "Page from HTML" tests read: one file, one marker line per page."""
from __future__ import annotations

import re
from pathlib import Path

FILE = Path(__file__).parent / "fixtures" / "sample_pages.html"
MARKER = re.compile(r"^<!-- page: (\w+) -->\n", re.M)


def sample(name: str) -> str:
    """The HTML of the page called `name` in sample_pages.html."""
    parts = MARKER.split(FILE.read_text(encoding="utf-8"))  # [intro, name, html, name, html, ...]
    pages = dict(zip(parts[1::2], parts[2::2]))
    if name not in pages:
        raise KeyError(f"no sample page {name!r} in {FILE.name}; there is {sorted(pages)}")
    return pages[name].rstrip("\n")
