"""The environment chosen in Run setup wins over the "env" written in a test file (resolve_env in the suite)."""
import ast
from pathlib import Path

SUITE = Path(__file__).resolve().parents[2] / "tests" / "dynamic_test_suite.py"
LOGIN = {"systems": {"SLA": {"dev": {}, "qa": {}}, "LEAP": {"dev": {}, "qa": {}, "UT": {}}, "SCP": {"qa": {}}}}


def resolve_env_for(run_env):
    tree = ast.parse(SUITE.read_text(encoding="utf-8-sig"))
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "resolve_env")
    scope = {"RUN_ENV_CONFIG": run_env, "login_data": LOGIN}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), str(SUITE), "exec"), scope)
    return scope["resolve_env"]


def test_the_run_environment_wins_over_the_one_in_the_test_file():
    resolve = resolve_env_for("dev")
    assert resolve("SLA", "qa") == "dev"
    assert resolve("LEAP", "UT") == "dev"
    assert resolve("LEAP", None) == "dev"


def test_a_system_without_the_run_environment_keeps_the_tests_own():
    resolve = resolve_env_for("dev")
    assert resolve("SCP", "qa") == "qa"      # SCP has no dev
    assert resolve("SCP", None) == "dev"     # nothing else to use: the run's, as before


def test_without_a_run_environment_the_test_decides():
    resolve = resolve_env_for("")
    assert resolve("LEAP", "UT") == "UT"
    assert resolve("LEAP", None) == ""
