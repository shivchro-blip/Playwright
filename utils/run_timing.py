"""How long a test waits for things it can't see happen: the sign-in token, and the start of its browser.

Before, every test slept 5 s before reading the token from the page's storage and 3-9 s before starting its browser:
8-14 s of nothing per test. Now:
- the token is read as soon as it is there and has not changed for 2 s (a sign-in can write one token and then
  replace it), and at the latest after the same 5 s, so a slow site gets the time it got before. Per system and
  environment in systemData.json: "token_wait_seconds" (the longest wait; 0 for a system without a token) and
  "token_settle_seconds" (how long the token must stay the same; set it to the longest wait for the old fixed wait).
- browsers start at once unless several tests run in parallel (pytest-xdist workers), where the old 3-9 s spread
  still keeps them from all signing in at the same moment. browserStartStagger="low-high" (seconds) or "0" sets it.
"""
from __future__ import annotations

import asyncio
import os
import re
import time
from typing import Awaitable, Callable

DEFAULT_TOKEN_WAIT = 5.0  # seconds: the old fixed sleep, now the longest wait
TOKEN_SETTLE = 2.0        # a token that has not changed for this long is the one to use
PARALLEL_STAGGER = (3.0, 9.0)


def _seconds(system_cfg: dict | None, key: str, default: float) -> float:
    try:
        return max(float((system_cfg or {}).get(key, default)), 0.0)
    except (TypeError, ValueError):
        return default


def token_wait_seconds(system_cfg: dict | None) -> float:
    """The longest wait for the token, from the system's systemData.json entry (token_wait_seconds)."""
    return _seconds(system_cfg, "token_wait_seconds", DEFAULT_TOKEN_WAIT)


def token_settle_seconds(system_cfg: dict | None) -> float:
    """How long the token must stay the same before it is read (token_settle_seconds)."""
    return _seconds(system_cfg, "token_settle_seconds", TOKEN_SETTLE)


async def wait_for_token(read: Callable[[], Awaitable[str | None]], max_wait: float, *, settle: float = TOKEN_SETTLE,
                         poll: float = 0.25, sleep=asyncio.sleep, clock=time.monotonic) -> str | None:
    """The token once it is there and unchanged for `settle` seconds; whatever is there after `max_wait` seconds
    (None when there is nothing). A read that fails (the page is navigating) counts as no token yet."""
    start = clock()
    seen, since = None, start
    while True:
        try:
            value = await read()
        except Exception:  # noqa: BLE001 - a page between two documents can't be asked; ask again
            value = None
        now = clock()
        if value != seen:
            seen, since = value, now
        if seen and now - since >= settle:
            return seen
        if now - start >= max_wait:
            return seen
        await sleep(min(poll, max(max_wait - (now - start), 0.0)) or poll)


def browser_start_stagger(environ=os.environ) -> tuple[float, float] | None:
    """(low, high) seconds to wait at random before a browser starts, or None for no wait."""
    raw = str(environ.get("browserStartStagger", "")).strip()
    if raw:
        if raw in ("0", "off", "false", "no"):
            return None
        m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)", raw)
        if m:
            low, high = sorted((float(m.group(1)), float(m.group(2))))
            return (low, high) if high > 0 else None
        try:
            value = float(raw)
            return (0.0, value) if value > 0 else None
        except ValueError:
            pass  # not a setting this understands: the default below
    try:
        workers = int(environ.get("PYTEST_XDIST_WORKER_COUNT") or 1)
    except ValueError:
        workers = 1
    return PARALLEL_STAGGER if workers > 1 else None
