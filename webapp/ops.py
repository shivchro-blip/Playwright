"""Opt-in distributed planning. Run each part in a separate checkout with independent accounts."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from webapp.services.partitions import consolidate, fingerprint, plan
from webapp.services.run_manager import RunConfig


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def impact_preview(svc, config, base):
    """Always keep the full selected suite for framework, unknown or uncovered changes."""
    from webapp.services.impact import REF_RE
    if not REF_RE.fullmatch(base) or base.startswith("-"):
        raise ValueError("Invalid base revision")
    root = Path(git("rev-parse", "--show-toplevel"))
    prefix = svc.settings.workspace.resolve().relative_to(root).as_posix() + "/"
    files = git("diff", "--name-only", "--no-renames", base, "HEAD", "--").splitlines()
    allowed = (prefix + "Tests/", prefix + "Pages/", prefix + "Data/TestData/")
    if not files or any(not f.startswith(allowed) or not f.endswith(".json") for f in files):
        return None
    report = svc.impact.report(base, "HEAD")
    if report.not_covered or report.removed_tests or not report.changes:
        return None
    ids = set(report.selection().get(config.system, []))
    if not ids:
        return None
    for j in svc.journeys.store.list(config.system):
        if j.criticality == "critical":
            ids.update(j.tests)
    return ids


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=["plan", "run", "combine"])
    p.add_argument("--folder", type=Path, required=True)
    p.add_argument("--system")
    p.add_argument("--env")
    p.add_argument("--tags")
    p.add_argument("--browsers", default="chromium")
    p.add_argument("--parts", type=int, default=1)
    p.add_argument("--index", type=int)
    p.add_argument("--base", help="Show impact preview only. Does not reduce coverage.")
    p.add_argument("--independent", action="store_true", help="Confirm isolated accounts and test data")
    a = p.parse_args(argv)
    folder = a.folder.resolve()
    path = folder / "plan.json"
    if a.command == "plan":
        from webapp.state import services
        if not (a.system and a.env and a.tags) or a.parts > 1 and not a.independent:
            p.error("Specify system, env and tags. For multiple parts confirm --independent.")
        svc = services()
        if a.env not in svc.systems.environments(a.system):
            raise ValueError("Unknown environment")
        cfg = RunConfig(a.system, a.env, [s.strip() for s in a.tags.split(",") if s.strip()],
                        [s.strip().lower() for s in a.browsers.split(",") if s.strip()])
        manifest = plan(svc, cfg, a.parts, git("rev-parse", "HEAD"))
        if a.base:
            ids = impact_preview(svc, cfg, a.base)
            selected = [k for part in manifest["parts"] for k in part["ids"] if ids and k in ids]
            manifest["impact_preview"] = selected or "full suite"
        folder.mkdir(exist_ok=True, parents=True)
        with path.open("x", encoding="utf-8") as out:
            json.dump(manifest, out, indent=2)
        print(json.dumps(manifest, indent=2))
        if os.getenv("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
                print("parts=" + json.dumps(list(range(len(manifest["parts"])))), file=out)
        return 0
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if a.command == "combine":
        return consolidate(manifest, folder)
    if manifest["revision"] != git("rev-parse", "HEAD"):
        raise ValueError("Different revision than plan")
    if a.index is None or not 0 <= a.index < len(manifest["parts"]):
        raise ValueError("Invalid part")
    ids = manifest["parts"][a.index]["ids"]
    if not ids or not all(isinstance(t, str) and t.strip() and "," not in t for t in ids):
        raise ValueError("Unsafe selection")
    out = folder / f"part-{a.index}"
    out.mkdir()
    code = subprocess.call([sys.executable, "-m", "webapp.cli_run", "--system", manifest["system"],
                            "--env", manifest["env"], "--tags", ",".join(manifest["tags"]),
                            "--browsers", ",".join(manifest["browsers"]), "--out", str(out / "runs"),
                            *["--test-id=" + t for t in ids]])
    (out / "receipt.json").write_text(json.dumps(dict(index=a.index, plan=fingerprint(manifest), code=code)),
                                      encoding="utf-8")
    return code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as exc:
        print(f"Plan error: {exc}", file=sys.stderr)
        sys.exit(2)
