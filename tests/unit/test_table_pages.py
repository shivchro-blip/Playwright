from webapp.services.table_pages import DEFAULTS, clean_rows, first_marked_page


def test_saved_rows_per_page_are_used_only_when_still_offered():
    assert clean_rows({"tests": 20, "results": 0, "history": 7}) == {"tests": 20, "results": 0, "history": 7}
    assert clean_rows({"tests": 13, "results": "20", "history": True, "other": 5}) == DEFAULTS
    assert clean_rows(None) == DEFAULTS and clean_rows([20]) == DEFAULTS


def test_the_page_of_the_first_marked_row():
    rows = [{"id": f"T{n:02d}", "run": n in (14, 22), "steps": 30 - n} for n in range(1, 26)]
    assert first_marked_page(rows, "run", 10) == 2
    assert first_marked_page(rows, "run", 20) == 1
    assert first_marked_page(rows, "run", 0) == 1  # every row on one page
    assert first_marked_page([{"run": False}] * 30, "run", 10) == 1  # nothing marked


def test_the_page_follows_the_order_the_table_is_sorted_in():
    rows = [{"id": f"T{n:02d}", "run": n in (14, 22), "steps": 30 - n} for n in range(1, 26)]
    assert first_marked_page(rows, "run", 10, "id", descending=True) == 1  # T22 is 4th from the end
    assert first_marked_page(rows, "run", 10, "steps") == 1  # T22 has 8 steps: 4th fewest
    assert first_marked_page([{"name": "b", "run": True}, {"name": "A", "run": False}] * 6, "run", 5, "name") == 2
