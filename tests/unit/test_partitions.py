from webapp.services.partitions import balance


def test_duration_balance_and_co_location():
    assert balance({"A": 9, "B": 5, "C": 4, "D": 1}, {}, 2) == [["A", "D"], ["B", "C"]]
    deps = {"A": ["x"], "B": ["x", "y"], "C": ["y"]}
    assert balance({"A": 8, "B": 4, "C": 2, "D": 1}, deps, 4) == [["A", "B", "C"], ["D"]]
