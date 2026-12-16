from types import SimpleNamespace as Obj

from webapp.services.log_tail import LogTail
from webapp.services.scope import targets


def test_history_tail_unicode_and_rotation(tmp_path):
    file = tmp_path / "log"
    tail = LogTail(file, 3)
    assert not tail
    file.write_bytes(b"old\r\n" + ("界" * 65540 + "\r\nb\nc").encode())
    assert len(tail[0]) == 65540 and tail[-2:] == ["b", "c"]
    file.write_bytes(b"new\n")
    assert list(tail) == ["new"]
    file.unlink()
    assert not tail


def test_effective_targets_and_nested_case():
    src = Obj(kind="test", folder="A", path="f")
    tc = {"testCaseID": "outer", "envConfig": "stage", "steps": [{"commonAction": "open"}]}
    child = {"testCaseID": "inner", "system": "B", "env": "dev"}
    model = Obj(sources=[src], common={"open": [{"testCase": "inner"}]}, data={"f": {"testCases": [tc, child]}})
    counts, nested, warnings = targets(model, ["outer", "outer"], "A", ["qa", "dev"])
    assert counts["qa", "A", "stage", "case envConfig"] == 2 and sum(counts.values()) == 4
    assert nested == [("inner", "B", "dev", "override")] and not warnings
    model.data["f"]["testCases"].append(child)
    assert targets(model, [tc], "A", ["qa"])[2]
