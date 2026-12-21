"""A test that calls a test of another system needs that system's login too."""
import json
from pathlib import Path
from types import SimpleNamespace

from webapp.services.linked_logins import linked_logins
from webapp.services.system_data import SystemDataService
from webapp.state import Services

ENVS = {"PORTAL": ["qa"], "LICENSING": ["qa", "ut"], "OTHER": ["ut"]}


def workspace(tmp_path: Path) -> Path:
    def write(system, *cases):
        folder = tmp_path / "Tests" / system / "MasterRegressionSuite"
        folder.mkdir(parents=True)
        (folder / "suite.json").write_text(json.dumps({"testCases": list(cases)}), encoding="utf-8")

    def case(test_id, system, env, *calls):
        return {"testCaseID": test_id, "system": system, "env": env, "steps": [{"testCase": c} for c in calls]}

    write("PORTAL", case("MAIN", "PORTAL", "qa", "CLAIM"), case("CLAIM", "PORTAL", "qa", "APPROVE", "GONE"),
          case("ALONE", "PORTAL", "qa"), case("LOOP", "PORTAL", "qa", "LOOP"))
    write("LICENSING", case("APPROVE", "LICENSING", "ut", "REPORT"))
    write("OTHER", case("REPORT", "OTHER", "ut"))
    systems = {name: {env: {"username_env": f"{name}_USER", "password_env": f"{name}_PASS"} for env in envs}
               for name, envs in ENVS.items()}
    (tmp_path / "Data").mkdir()
    (tmp_path / "Data" / "systemData.json").write_text(json.dumps({"systems": systems}), encoding="utf-8")
    return tmp_path


def test_called_tests_are_followed_in_the_environment_the_engine_would_use(tmp_path):
    root = workspace(tmp_path)
    systems = SystemDataService(root / "Data" / "systemData.json")
    # LICENSING has the run's env (it wins over the test's own "ut"); OTHER does not and keeps its own
    assert linked_logins(root, systems, "PORTAL", "qa", ["MAIN"]) == [("LICENSING", "qa"), ("OTHER", "ut")]
    assert linked_logins(root, systems, "PORTAL", "qa", ["ALONE", "LOOP", "MISSING"]) == []


def test_the_logins_of_called_systems_are_asked_for(tmp_path, monkeypatch):
    root = workspace(tmp_path)
    for name in ENVS:
        monkeypatch.delenv(f"{name}_USER", raising=False)
        monkeypatch.delenv(f"{name}_PASS", raising=False)
    me = SimpleNamespace(settings=SimpleNamespace(workspace=root), env=SimpleNamespace(is_set=lambda key: False),
                         systems=SystemDataService(root / "Data" / "systemData.json"))
    keys = [c["key"] for c in Services.credential_status(me, "PORTAL", "qa", ["MAIN"])]
    assert keys == ["PORTAL_USER", "PORTAL_PASS", "LICENSING_USER", "LICENSING_PASS", "OTHER_USER", "OTHER_PASS"]
    assert [c["key"] for c in Services.credential_status(me, "PORTAL", "qa")] == ["PORTAL_USER", "PORTAL_PASS"]
