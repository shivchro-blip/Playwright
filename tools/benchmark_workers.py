"""Measure local browser headroom using isolated, offline pages. Run from the repo root."""
import argparse
import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from webapp.services.capacity import available_mb  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=1)
    args = parser.parse_args()
    start = time.perf_counter()
    samples = []
    with sync_playwright() as pw:
        before = available_mb()
        for _ in range(args.workers):
            free = available_mb()
            if free is not None and free < 1024:
                raise SystemExit("Insufficient headroom for another browser.")
            page = pw.chromium.launch().new_page()
            page.set_content("<label>Search<input></label><button>Submit</button>" + "<p>Example</p>" * 1000)
            page.get_by_label("Search").fill("Benchmark")
            page.get_by_role("button").click()
            page.screenshot()
            samples.append(available_mb())
    delta = None if before is None or None in samples else max(0, before - min(samples))
    print(json.dumps(dict(browsers=len(samples), seconds=round(time.perf_counter() - start, 2),
                          host_available_mb=before, minimum_available_mb=min(samples) if None not in samples else None,
                          host_drop_mb=delta, note="Host-wide sample. Includes unrelated processes.")))


if __name__ == "__main__":
    main()
