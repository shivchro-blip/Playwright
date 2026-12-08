"""Saves that happen at the same moment (the UI, the API's worker threads, finished runs): no lost update, no
half-written or foreign temporary file ending up as the saved file."""
import json
import threading
from pathlib import Path

from webapp.services import json_files
from webapp.services.json_files import ConflictError, atomic_write_text, read_json, write_json
from webapp.services.private_files import write_private


def test_two_saves_from_the_same_version_do_not_both_win(tmp_path: Path, monkeypatch):
    path = tmp_path / "Pages" / "SYS" / "Page.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"fields": {}}\n', encoding="utf-8")
    _, sha, _ = read_json(path)
    writers = 6
    barrier = threading.Barrier(writers, timeout=1.0)
    original = json_files.history.snapshot

    def snapshot_then_wait(p, text):  # every writer has passed the hash check here: the window a lock must close
        original(p, text)
        try:
            barrier.wait()
        except threading.BrokenBarrierError:
            pass

    monkeypatch.setattr(json_files.history, "snapshot", snapshot_then_wait)
    won, refused = [], []

    def save(n: int) -> None:
        try:
            write_json(path, {"fields": {f"f{n}": {"locator": f"#f{n}"}}}, sha)
            won.append(n)
        except ConflictError:
            refused.append(n)

    threads = [threading.Thread(target=save, args=(n,)) for n in range(writers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(won) == 1 and len(refused) == writers - 1  # before: several won and all but the last were lost
    assert json.loads(path.read_text(encoding="utf-8")) == {"fields": {f"f{won[0]}": {"locator": f"#f{won[0]}"}}}
    assert not list(path.parent.glob("*.tmp"))


def test_atomic_writes_of_one_file_never_leave_a_mixed_or_temporary_file(tmp_path: Path):
    path = tmp_path / "Data" / "state.json"
    errors: list[BaseException] = []

    def write(n: int) -> None:
        try:
            for i in range(25):
                atomic_write_text(path, json.dumps({"writer": n, "i": i, "pad": "x" * 2000}))
        except BaseException as e:  # noqa: BLE001 - collected and asserted below
            errors.append(e)

    threads = [threading.Thread(target=write, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []  # before: a shared "<name>.tmp" made replace() fail when another writer had moved it
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["i"] == 24 and len(data["pad"]) == 2000
    assert not list(path.parent.glob("*.tmp"))


def test_private_files_written_at_once_stay_private_and_whole(tmp_path: Path):
    path = tmp_path / "secrets.json"
    errors: list[BaseException] = []

    def write(n: int) -> None:
        try:
            for i in range(20):
                write_private(path, json.dumps({"writer": n, "i": i}))
        except BaseException as e:  # noqa: BLE001
            errors.append(e)

    threads = [threading.Thread(target=write, args=(n,)) for n in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == [] and json.loads(path.read_text(encoding="utf-8"))["i"] == 19
    assert not list(tmp_path.glob("*.tmp"))
