"""utils/run_timing.py: the token is read once it is there and settled, browsers start at once unless in parallel."""
from __future__ import annotations

import asyncio

import pytest

from utils import run_timing


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.now += seconds


def run(values, max_wait=5.0, settle=run_timing.TOKEN_SETTLE):
    """wait_for_token on a fake clock; `values` is the token in storage by time: [(from_second, value), ...]."""
    clock = Clock()

    async def read():
        current = None
        for start, value in values:
            if clock.now >= start:
                current = value
        if current == "boom":
            raise RuntimeError("page is navigating")
        return current

    token = asyncio.run(run_timing.wait_for_token(read, max_wait, settle=settle, sleep=clock.sleep, clock=clock))
    return token, clock.now


def test_a_token_already_there_is_read_after_it_settles_not_after_five_seconds():
    token, took = run([(0, "abc")])
    assert token == "abc" and took == pytest.approx(2.0)


def test_a_token_that_is_replaced_is_read_once_the_last_one_settles():
    token, took = run([(0, "first"), (1.5, "final")])
    assert token == "final" and took == pytest.approx(3.5)


def test_settle_as_long_as_the_wait_is_the_old_fixed_wait():
    assert run([(0, "first"), (4, "final")], settle=5.0) == ("final", pytest.approx(5.0))


def test_no_token_waits_the_most_and_gives_none():
    assert run([]) == (None, pytest.approx(5.0))
    assert run([], max_wait=0) == (None, 0.0)  # "token_wait_seconds": 0 - a system without one


def test_a_page_that_cannot_be_asked_yet_is_asked_again():
    token, took = run([(0, "boom"), (0.5, "abc")])
    assert token == "abc" and took == pytest.approx(2.5)


@pytest.mark.parametrize("cfg, expected", [({}, 5.0), (None, 5.0), ({"token_wait_seconds": 0}, 0.0),
                                           ({"token_wait_seconds": "2.5"}, 2.5), ({"token_wait_seconds": -3}, 0.0),
                                           ({"token_wait_seconds": "soon"}, 5.0)])
def test_token_wait_seconds_from_system_data(cfg, expected):
    assert run_timing.token_wait_seconds(cfg) == expected


def test_token_settle_seconds_from_system_data():
    assert run_timing.token_settle_seconds({}) == 2.0
    assert run_timing.token_settle_seconds({"token_settle_seconds": 5}) == 5


@pytest.mark.parametrize("env, expected", [
    ({}, None),                                        # one test at a time: no reason to wait
    ({"PYTEST_XDIST_WORKER_COUNT": "1"}, None),
    ({"PYTEST_XDIST_WORKER_COUNT": "4"}, (3.0, 9.0)),  # in parallel: the old spread
    ({"browserStartStagger": "0", "PYTEST_XDIST_WORKER_COUNT": "4"}, None),
    ({"browserStartStagger": "2-1"}, (1.0, 2.0)),
    ({"browserStartStagger": "4"}, (0.0, 4.0)),
    ({"browserStartStagger": "lots", "PYTEST_XDIST_WORKER_COUNT": "2"}, (3.0, 9.0)),
])
def test_browser_start_stagger(env, expected):
    assert run_timing.browser_start_stagger(env) == expected
