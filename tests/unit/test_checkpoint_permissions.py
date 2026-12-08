"""Saved browser states hold the tested site's session cookies: the file must be created private, not made private
after it was written."""
import asyncio
import os
import stat
import sys
from pathlib import Path

import pytest

from utils import checkpoints


class FakeContext:
    async def storage_state(self):
        return {"cookies": [{"name": "session", "value": "secret-cookie"}], "origins": []}


class FakePage:
    url = "https://example.test/step"
    context = FakeContext()

    async def evaluate(self, script):
        return {"origin": "https://example.test", "items": {}}


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permission bits")
def test_the_state_file_is_created_readable_by_this_account_only(tmp_path: Path, monkeypatch):
    created: list[int] = []
    real_open = os.open

    def recording_open(path, flags, mode=0o777, *a, **k):
        if str(path).endswith(".json.tmp"):
            created.append(mode)
        return real_open(path, flags, mode, *a, **k)

    monkeypatch.setattr(checkpoints.os, "open", recording_open)
    old_umask = os.umask(0)  # the worst case: nothing taken away at creation
    try:
        path = asyncio.run(checkpoints.save_checkpoint(tmp_path, "TC-1", 2, FakePage()))
    finally:
        os.umask(old_umask)
    assert path is not None and path.is_file()
    assert created == [0o600]  # before: written with the default mode, then chmod 600
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert "secret-cookie" in path.read_text(encoding="utf-8")
    assert not list(path.parent.glob("*.tmp"))
