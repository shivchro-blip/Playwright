"""Every way of starting a run takes the settings it should (audit of the Generator/Control mismatch, PR #101):
the saved defaults keep retries and the log level, the Control tab's typed logins and options reach runs started
from its Plan and from the Generator, a re-run stays on its runner, and a scripted re-run never waits on a pause."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from webapp.cli_run import _parser, _retries
from webapp.services.run_manager import RunConfig, RunManager
from webapp.state import SAVED_RUN_OPTIONS, Services, saved_run_options


class FakeServices(SimpleNamespace):
    """The parts of Services that launch() and start_tests() use, with what reaches the run recorded."""

    def __init__(self, saved: dict):
        super().__init__(started=[], typed=[])
        self.env = SimpleNamespace(load=lambda: dict(saved))
        self.systems = SimpleNamespace(environments=lambda system: ["dev"])
        self.journeys = SimpleNamespace(selection=lambda system, ids: (["smoke"], list(ids)))
        self.runs = SimpleNamespace(start=self._start)

    def _start(self, config, expected=0, trigger="", credentials=None):
        self.started.append(config)
        return SimpleNamespace(id="r1", config=config)

    def prepare_credentials(self, system, envs, typed=None, use_vault=True):
        self.typed.append(dict(typed or {}))
        return dict(typed or {}), [], {}

    def launch(self, *a, **k):
        return Services.launch(self, *a, **k)

    def _start_selection(self, *a, **k):
        return Services._start_selection(self, *a, **k)


SAVED = {"browsers": "chromium", "headlessMode": "true", "slowmo": "0", "pageWaitUntil": "load",
         "retryFailed": "2", "LOG_LEVEL": "DEBUG", "del_allure": "true", "systemConfig": "DEMO"}


def test_a_run_without_the_control_tab_keeps_the_saved_retries_and_log_level():
    svc = FakeServices(SAVED)
    Services.launch(svc, "DEMO", "dev", ["smoke"], ["TC-1"], trigger="journey:j1")
    options = svc.started[0].options
    assert options["retryFailed"] == 2 and options["LOG_LEVEL"] == "DEBUG"  # dropped before: never retried
    assert options["headlessMode"] == "true" and "del_allure" not in options and "systemConfig" not in options
    assert set(options) <= set(SAVED_RUN_OPTIONS)


def test_what_the_caller_passes_wins_over_the_saved_defaults_and_typed_logins_reach_the_run():
    svc = FakeServices(SAVED)
    Services.launch(svc, "DEMO", "dev", ["smoke"], ["TC-1"], browsers=["firefox"],
                    extra_options={"slowmo": 120, "retryFailed": 0}, typed_credentials={"DEMO_PASS": "typed"})
    config = svc.started[0]
    assert config.browsers == ["firefox"] and config.options["slowmo"] == 120 and config.options["retryFailed"] == 0
    assert svc.typed == [{"DEMO_PASS": "typed"}]  # before: Control's typed values never reached these runs


def test_a_planned_run_takes_the_control_tab_options_and_typed_logins():
    svc = FakeServices(SAVED)
    Services.start_tests(svc, "DEMO", ["TC-1", "TC-2"], "dev", trigger="plan", browsers=["webkit"],
                         options={"browserConfigMaximized": False}, typed_credentials={"DEMO_USER": "me"})
    config = svc.started[0]
    assert config.test_ids == ["TC-1", "TC-2"] and config.browsers == ["webkit"]
    assert config.options["browserConfigMaximized"] is False and config.options["retryFailed"] == 2
    assert svc.typed == [{"DEMO_USER": "me"}]


def test_a_journey_or_monitor_run_still_uses_only_the_saved_defaults():
    svc = FakeServices(SAVED)
    Services.start_tests(svc, "DEMO", ["TC-1"], "dev", trigger="impact")
    assert svc.started[0].options["retryFailed"] == 2 and svc.typed == [{}]
    assert svc.started[0].browsers == ["chromium"]


@pytest.fixture
def manager(tmp_path: Path, monkeypatch) -> RunManager:
    runners = SimpleNamespace(valid_target=lambda name: name == "lab", accepts=lambda target, runner: True)
    m = RunManager(repo_root=tmp_path, workspace=tmp_path, runs_dir=tmp_path / "runs", python_exe="python",
                   runners=runners)
    monkeypatch.setattr(m, "_execute", lambda run: None)
    return m


def test_a_rerun_stays_on_the_runner_of_the_run_it_repeats(manager):
    run = manager.start(RunConfig(system="DEMO", env="dev", tags=["smoke"], runner="lab"))
    run.status = "failed"
    assert manager.rerun(run.id).config.runner == "lab"  # before: the re-run ran on this machine
    assert manager.rerun_test(run.id, "TC-1").config.runner == "lab"


def test_a_scripted_rerun_drops_the_pause_options_a_person_keeps_them(manager):
    run = manager.start(RunConfig(system="DEMO", env="dev", tags=["smoke"],
                                  options={"debugOnFailure": True, "debugPauseBefore": "all", "slowmo": 50}))
    run.status = "failed"
    kept = manager.rerun(run.id)
    assert kept.config.options["debugOnFailure"] is True and kept.config.options["debugPauseBefore"] == "all"
    scripted = manager.rerun(run.id, without_pause=True)
    assert "debugOnFailure" not in scripted.config.options and "debugPauseBefore" not in scripted.config.options
    assert scripted.config.options["slowmo"] == 50


def test_command_line_retries_default_to_the_saved_choice():
    assert _retries(None, "2") == 2 and _retries(None, None) == 0 and _retries(None, "x") == 0
    assert _retries(3, "2") == 3 and _retries(0, "2") == 0
    with pytest.raises(SystemExit):
        _retries(-1, "0")
    assert _parser().parse_args([]).retries is None and _parser().parse_args(["--retries", "1"]).retries == 1


def test_a_hand_edited_saved_value_never_stops_a_run_from_starting():
    assert saved_run_options({"LOG_LEVEL": " info ", "retryFailed": " 1 "}) == {"LOG_LEVEL": "INFO", "retryFailed": 1}
    assert saved_run_options({"LOG_LEVEL": "verbose", "retryFailed": "twice"}) == {}  # left out: the run's defaults
    assert saved_run_options({"retryFailed": "-3", "headlessMode": "true"}) == {"retryFailed": 0,
                                                                                "headlessMode": "true"}
