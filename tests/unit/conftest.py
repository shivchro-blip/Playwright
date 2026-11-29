"""Unit-test fixtures shared by every file."""
from __future__ import annotations

import sys

import pytest


@pytest.fixture(autouse=True)
def _fresh_sign_in_throttle():
    """The sign-in throttle is module state: one test's failed sign-ins must not lock the next test out."""
    auth = sys.modules.get("webapp.auth")
    if auth is not None:
        auth._failures.clear()
    yield
