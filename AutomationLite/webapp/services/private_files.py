"""Files that hold secrets (users, runner tokens, session key, .env), replaced atomically.

A replaced file keeps its permissions (a plain temp file used to widen a chmod 600 .env); new ones are 0600.
"""
from __future__ import annotations

import contextlib
import os
import threading
import time
import uuid
from collections.abc import Iterator
from pathlib import Path

PRIVATE = 0o600

_path_locks: dict[str, threading.RLock] = {}
_path_locks_guard = threading.Lock()


@contextlib.contextmanager
def path_lock(path: Path | str) -> Iterator[None]:
    """Per-file re-entrant lock for read-modify-write or replace within this process.

    Without it concurrent writers (UI, API threads, runs, schedules) silently undo each other, and on Windows two
    simultaneous replaces fail with "Access is denied"."""
    key = os.path.normcase(str(Path(path).resolve()))
    with _path_locks_guard:
        lock = _path_locks.setdefault(key, threading.RLock())
    with lock:
        yield


def replace_file(tmp: Path, path: Path) -> None:
    """os.replace(tmp, path), one writer at a time; retried briefly on Windows while another program holds `path`."""
    with path_lock(path):
        for attempt in range(20):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if os.name != "nt" or attempt == 19:
                    raise
                time.sleep(0.01 * (attempt + 1))


def write_private(path: Path | str, text: str, mode: int | None = None) -> None:
    """Write `text` to `path` atomically. `mode` None keeps the file's own permissions (0600 when new)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if mode is None:
        try:
            mode = path.stat().st_mode & 0o777
        except FileNotFoundError:
            mode = PRIVATE
    # unique temp name: a shared one let a second writer clobber the first one's half-written file
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex[:12]}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)  # never readable by others, not even for a moment
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(tmp, mode)  # exactly that mode, whatever the umask took away
        replace_file(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def create_private(path: Path | str, text: str) -> bool:
    """Create `path` readable by this account only, unless it exists. False when it was there already."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, PRIVATE)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    return True
