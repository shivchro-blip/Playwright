import json
from datetime import datetime
from types import SimpleNamespace as Obj

import pytest

from webapp.services.review import Requests, calendar
from webapp.services.schedules import Schedule
from webapp.services.users import User


def test_review_and_stale_approval(tmp_path):
    path = tmp_path / "schedules.json"
    s = Schedule("x", "Example", "0 6 * * *", "A", "dev", ["a"])
    path.write_text(json.dumps({"schedules": [dict(s.to_dict(), extra=True)]}))
    cat = Obj(select=lambda tags: [Obj(test_id="t")], all_tags=lambda: ["a"])
    store = Requests(Obj(settings=Obj(resolved_runs_dir=tmp_path / "runs"), schedules=Obj(path=path),
                         catalog=Obj(load=lambda _: cat), systems=Obj(environments=lambda _: ["dev"])))
    a, b = User("a", "admin"), User("b", "admin")
    patch = {"cron": "0 7 * * *", "tags": ["a"]}
    k = store.update(a, "x", patch)
    k2 = store.update(a, "x", patch)
    with pytest.raises(ValueError):
        store.update(a, "x", key=k, decision="approve")
    store.update(b, "x", key=k, decision="approve")
    assert "0 7" in path.read_text()
    with pytest.raises(ValueError):
        store.update(b, "x", key=k2, decision="approve")
    store.update(b, "x", key=k, decision="rollback")
    assert json.loads(path.read_text())["schedules"][0] == dict(s.to_dict(), extra=True)
    assert [x[2] for x in calendar([(s, 50), (s, 30)], datetime(2026, 1, 1))] == [False, True]


def test_priority_preserves_all_other_waiting_positions(tmp_path):
    from webapp.services.run_manager import RunManager

    manager = RunManager(repo_root=tmp_path, workspace=tmp_path, runs_dir=tmp_path / "runs", python_exe="python")
    manager._queue = [Obj(id=str(i)) for i in range(4)]
    assert not manager.prioritize("missing")
    assert manager.prioritize("2")
    assert [r.id for r in manager._queue] == ["2", "0", "1", "3"]
