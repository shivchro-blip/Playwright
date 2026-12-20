"""Safe JSON file IO for the workspace editors: relative paths only, atomic writes, hash-checked writes."""
from __future__ import annotations

import hashlib
import json
import logging
import threading
import re
import uuid
from pathlib import Path
from typing import Any

from webapp.services import history
from webapp.services.private_files import path_lock, replace_file

NAME_RE = re.compile(r"^[\w .()\-]+$")
DEFAULT_INDENT = "  "


class PathError(ValueError):
    """Path is outside the allowed folder or has an invalid name."""


class ConflictError(RuntimeError):
    """File changed on disk since it was loaded."""


def safe_path(base: Path, rel: str) -> Path:
    rel = str(rel or "").replace("\\", "/").strip().strip("/")
    parts = rel.split("/")
    if not rel or not rel.lower().endswith(".json"):
        raise PathError(f"Not a .json path: {rel!r}")
    if any(p in ("", ".", "..") or not NAME_RE.match(p) for p in parts):
        raise PathError(f"Invalid path: {rel!r}")
    base = Path(base).resolve()
    path = (base / Path(*parts)).resolve()
    if base not in path.parents:
        raise PathError(f"Path escapes {base}: {rel!r}")
    return path


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def detect_indent(text: str) -> str:
    for line in text.splitlines()[1:]:
        stripped = line.lstrip(" \t")
        if stripped and len(stripped) != len(line):
            return line[: len(line) - len(stripped)]
    return DEFAULT_INDENT


def read_json(path: Path) -> tuple[Any, str, str]:
    """(data, hash, indent). Raises OSError / ValueError on unreadable files."""
    text = Path(path).read_text(encoding="utf-8-sig")
    try:
        return json.loads(text), content_hash(text), detect_indent(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"{Path(path).name} is not valid JSON ({e.msg}: line {e.lineno} column {e.colno}). "
                         "Fix that file, then save again.") from None


def current_hash(path: Path) -> str | None:
    path = Path(path)
    if not path.exists():
        return None
    return content_hash(path.read_text(encoding="utf-8-sig"))


def atomic_write_text(path: Path, text: str) -> None:
    """Atomic replace through a uniquely named temp file, so concurrent writers never move each other's half-written
    file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex[:12]}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        replace_file(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def write_json(path: Path, data: Any, expected_hash: str | None, indent: str | None = None) -> str:
    """Atomic, hash-checked write (expected_hash None for a new file); returns the new hash. Check and write share a
    per-file lock."""
    path = Path(path)
    with path_lock(path):
        on_disk = current_hash(path)
        if expected_hash is None and on_disk is not None:
            raise ConflictError(f"{path.name} already exists.")
        if expected_hash is not None and on_disk != expected_hash:
            raise ConflictError(f"{path.name} was changed on disk since you opened it. Reload it first.")
        if indent is None:
            indent = detect_indent(path.read_text(encoding="utf-8-sig")) if on_disk else DEFAULT_INDENT

        text = json.dumps(data, indent=indent, ensure_ascii=False) + "\n"
        if on_disk:
            history.snapshot(path, path.read_text(encoding="utf-8-sig"))  # the version this save replaces
        atomic_write_text(path, text)
    note_write(path)
    return content_hash(text)


# counted per file so size+mtime caches (workspace model) don't miss a same-length edit on a coarse clock
_writes: dict[str, int] = {}
_writes_lock = threading.Lock()
WRITES = [0]


# called with each file written (published on the event bus, webapp/state.py)
WRITE_LISTENERS: list = []


def note_write(path: Path) -> None:
    with _writes_lock:
        key = str(Path(path).resolve())
        _writes[key] = _writes.get(key, 0) + 1
        WRITES[0] += 1
    for listener in list(WRITE_LISTENERS):
        try:
            listener(Path(path))
        except Exception:  # noqa: BLE001 - telling others about a write must never fail the write
            logging.getLogger(__name__).exception("Write listener failed for %s", path)


def write_count(path: Path) -> int:
    return _writes.get(str(Path(path).resolve()), 0)
