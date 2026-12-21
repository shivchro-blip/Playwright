"""Rows per page and the page to open on, for the Control tab's tables.

The rows per page a person picks is kept in their browser (localStorage, under STORAGE_KEY), so it is the same
after a run, a refresh of the list or a reload of the page."""
from __future__ import annotations

ROWS_CHOICES = (5, 7, 10, 15, 20, 25, 50, 0)  # 0 shows every row
STORAGE_KEY = "autoplay.control.rowsPerPage"
DEFAULTS = {"tests": 10, "results": 10, "history": 5}


def clean_rows(saved: object, defaults: dict[str, int] = DEFAULTS) -> dict[str, int]:
    """The saved choices that are still offered, over the defaults; anything else in storage is ignored."""
    rows = dict(defaults)
    if isinstance(saved, dict):
        for table, value in saved.items():
            if table in rows and isinstance(value, int) and not isinstance(value, bool) and value in ROWS_CHOICES:
                rows[table] = value
    return rows


def _sort_key(value: object) -> tuple:
    """How q-table's default sort compares cells: numbers as numbers, anything else as lower-case text."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return (0, value, "")
    return (1, 0, "" if value is None else str(value).lower())


def first_marked_page(rows: list[dict], marked: str, rows_per_page: int,
                      sort_by: str | None = None, descending: bool = False) -> int:
    """The page (from 1) that holds the first row whose `marked` field is true, in the order the table shows
    the rows; page 1 when no row is marked or every row is on one page."""
    if not rows_per_page:
        return 1
    order = sorted(rows, key=lambda r: _sort_key(r.get(sort_by)), reverse=descending) if sort_by else rows
    first = next((i for i, row in enumerate(order) if row.get(marked)), None)
    return 1 if first is None else first // rows_per_page + 1
