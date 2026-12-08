"""Files that hold secrets: users (password hashes), runner tokens, the session key, .env.

They are replaced atomically (a temporary file, then a rename), and a plain temporary file gets the default
permissions (usually world-readable), so every save used to widen them: a .env made private with chmod 600 became
readable by every account on the machine after one Settings save. Here a replaced file keeps the permissions it had,
and a new one (or one the app alone uses, with `mode`) is readable by this account only.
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
    """Hold this file for a read-modify-write, or a replace, within this process. The app's UI, its API (worker
    threads), finished runs and schedules can write the same file at the same moment: without it the second writer
    silently undoes the first (both pass the hash check before either writes), and on Windows two replaces of one
    file at once fail with "Access is denied". Re-entrant, so a writer holding it can still call replace_file."""
    key = os.path.normcase(str(Path(path).resolve()))
    with _path_locks_guard:
        lock = _path_locks.setdefault(key, threading.RLock())
    with lock:
        yield


def replace_file(tmp: Path, path: Path) -> None:
    """os.replace(tmp, path), one writer of `path` at a time. On Windows a replace is refused while another program
    (a virus scanner, an editor, another process of the app) has `path` open, so it is tried again for a moment."""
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
    """Write `text` to `path` atomically. `mode`: the permissions to give it; None keeps the file's own (0600 when it
    is new)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if mode is None:
        try:
            mode = path.stat().st_mode & 0o777
        except FileNotFoundError:
            mode = PRIVATE
    # a name of its own: a shared "<name>.tmp" let a second writer delete or move the first one's half-written file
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
