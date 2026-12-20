"""Recording browser: writes each action as a JSON line to --out; password values are never written."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import time
from pathlib import Path


def _drive(path: str, page, received: list[dict], record) -> None:
    spec = importlib.util.spec_from_file_location("autoplay_recording_drive", path)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    module.drive(page)
    _catch_up(page, received, record)


def _catch_up(page, received: list[dict], record, seconds: float = 5) -> None:
    """Before close: wait for in-flight events, then recover unsent ones from the page's sessionStorage log."""
    deadline = time.monotonic() + seconds
    logged: list = []
    while True:
        try:
            logged = page.evaluate("() => JSON.parse(sessionStorage.getItem('__autoplayLog') || '[]')")
        except Exception:  # the page is gone: nothing more to take
            return
        have = {e.get("seq") for e in received}
        if all(e.get("seq") in have for e in logged) or time.monotonic() >= deadline:
            break
        page.wait_for_timeout(200)
    have = {e.get("seq") for e in received}
    for event in logged:
        if event.get("seq") not in have:
            record(None, event)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m webapp.recorder_capture")
    p.add_argument("--url", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--storage", default="")
    p.add_argument("--id-attribute", default="")
    args = p.parse_args(argv)

    from playwright.sync_api import Error, sync_playwright

    from webapp.services.capture import capture_script

    out = Path(args.out).open("a", encoding="utf-8")
    received: list[dict] = []

    def record(_source, event) -> None:
        if isinstance(event, dict):
            received.append(event)
            out.write(json.dumps(event, ensure_ascii=False) + "\n")
            out.flush()

    headless = os.environ.get("AUTOPLAY_RECORDER_HEADLESS", "").lower() in ("1", "true", "yes")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless)
        context = browser.new_context(storage_state=args.storage or None, no_viewport=not headless)
        context.add_init_script(capture_script(args.id_attribute))
        context.expose_binding("__autoplayRecord", record)
        page = context.new_page()
        page.goto(args.url)
        drive = os.environ.get("AUTOPLAY_RECORDER_DRIVE", "")
        try:
            if drive:
                _drive(drive, page, received, record)
            else:
                while True:  # waiting on a page keeps the recorder's events flowing; popups are pages too
                    open_pages = [pg for pg in context.pages if not pg.is_closed()]
                    if not open_pages:
                        break
                    for pg in open_pages:  # every second: take what the page logged but never arrived
                        _catch_up(pg, received, record, seconds=0)
                    try:
                        open_pages[0].wait_for_event("close", timeout=1000)
                    except Error:
                        pass
        finally:
            try:
                browser.close()
            except Error:
                pass
            out.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
