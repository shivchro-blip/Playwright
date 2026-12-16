"""Synthetic measurements only. Run with python -m tools.benchmark_workspace."""
import gc
import json
import sys
import tempfile
import tracemalloc
from pathlib import Path
from time import perf_counter

from webapp.services.run_insights import TestTrend
from webapp.services.run_manager import RunManager, TestResult
from webapp.ui.test_details import project_rows


def measure(count, cached):
    results = [TestResult(str(i), f"TC-ORDER-{i}", "chrome", "passed") for i in range(count)]
    recent = {(r.test_id, r.browser): TestTrend(r.test_id, r.browser, ["passed", "failed"] * 5) for r in results}
    cache = {} if cached else None
    times = []
    for i in range(26):
        results[i].duration += .1
        start = perf_counter()
        rows = project_rows(results, {}, recent, cache)
        times.append((perf_counter() - start) * 1000)
        assert rows[i]["duration"] == results[i].duration
    return sorted(times[1:])[23]


def history():
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for i in range(25):
            run = root / "runs" / str(i)
            run.mkdir(parents=True)
            cfg = dict(system="S", env="dev", tags=["sample"])
            (run / "run.json").write_text(json.dumps(dict(id=str(i), status="passed", config=cfg)))
            (run / "console.log").write_bytes((b"x"*119+b"\n")*20000)
        gc.collect()
        tracemalloc.start()
        manager = RunManager(root, root, root / "runs", sys.executable)
        assert len(manager.list()) == 25
        gc.collect()
        print("History retained MiB, lazy", tracemalloc.get_traced_memory()[0] / 2**20)
        for item in manager.list():
            item.log = (item.dir / "console.log").read_text().splitlines()[-20000:]
        gc.collect()
        print("History retained MiB, eager simulation", tracemalloc.get_traced_memory()[0] / 2**20)
        tracemalloc.stop()
        if manager.index:
            manager.index.close()


if __name__ == "__main__":
    history()
    for count in (100, 1000, 10000):
        print(count, "rows, p95 ms, uncached / cached", measure(count, False), measure(count, True))
