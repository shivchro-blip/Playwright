"""Files that hold secrets: users (password hashes), runner tokens, the session key, .env.

They are replaced atomically (a temporary file, then a rename), and a plain temporary file gets the default
permissions (usually world-readable), so every save used to widen them: a .env made private with chmod 600 became
readable by every account on the machine after one Settings save. Here a replaced file keeps the permissions it had,
and a new one (or one the app alone uses, with `mode`) is readable by this account only.
"""
from __future__ import annotations

import os
import uuid
from pathlib import Path

PRIVATE = 0o600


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
        os.replace(tmp, path)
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
