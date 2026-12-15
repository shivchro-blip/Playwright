"""Generate a standalone, manually enabled Actions workflow, never edit installed pipelines."""
import re

import yaml

from webapp.services.cron import Cron


def workflow(config, parts=1, cron="", retention=14):
    values = [config.system, config.env, *config.tags]
    if not config.tags or any(not v or not re.fullmatch(r"[\w][\w .:/-]*", v) for v in values):
        raise ValueError("Select a system, environment, and simple tags without workflow expressions.")
    if config.test_ids or config.runner:
        raise ValueError("Select the complete tag selection on this machine to export CI.")
    if not config.browsers or set(config.browsers) - {"chromium", "firefox", "webkit"}:
        raise ValueError("For hosted Linux choose Chromium, Firefox or WebKit.")
    if not 1 <= parts <= 32 or not 1 <= retention <= 90:
        raise ValueError("Choose 1–32 parts and 1–90 retention days.")
    triggers = {"workflow_dispatch": {}}
    if cron:
        Cron.parse(cron)
        if not re.fullmatch(r"[0-9* ,/-]+", cron):
            raise ValueError("Use numeric UTC cron fields.")
        triggers["schedule"] = [{"cron": cron}]
    checkout = {"uses": "actions/checkout@fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09",
                "with": {"persist-credentials": False}}
    setup = {"uses": "actions/setup-python@ece7cb06caefa5fff74198d8649806c4678c61a1",
             "with": {"python-version": "3.12", "cache": "pip", "cache-dependency-path": "requirements-lock.txt"}}
    base = [checkout, setup, {"run": "python -m pip install --require-hashes -r requirements-lock.txt"}]
    cache = {"uses": "actions/cache@caa296126883cff596d87d8935842f9db880ef25",
             "with": {"path": "~/.cache/ms-playwright",
                      "key": "pw-${{ runner.os }}-${{ runner.arch }}-${{ hashFiles('requirements-lock.txt') }}-"
                      + "-".join(config.browsers)}}

    def upload(name, path):
        return {"uses": "actions/upload-artifact@330a01c490aca151604b8cf639adc76d48f6c5d4", "if": "always()",
                "with": {"name": name, "path": path, "retention-days": retention, "if-no-files-found": "error"}}

    def download(**options):
        return {"uses": "actions/download-artifact@v4", "with": {"path": "batch", **options}}

    def job(steps, **extra):
        return {"runs-on": "ubuntu-latest", "timeout-minutes": 60, **extra, "steps": base + steps}

    cmd = ('python -m webapp.ops plan --folder batch --system "$SYSTEM" --env "$ENVIRONMENT" '
           '--tags "$TAGS" --browsers "$BROWSERS" --parts ' + str(parts) + (" --independent" if parts > 1 else ""))
    index = "${{ matrix.part }}"
    jobs = {
        "plan": job([{"id": "selection", "run": cmd}, upload("plan", "batch/plan.json")],
                    outputs={"parts": "${{ steps.selection.outputs.parts }}"}),
        "suite": job([download(name="plan"), cache,
                      {"run": "python -m playwright install --with-deps " + " ".join(config.browsers)},
                      {"run": "python -m webapp.ops run --folder batch --index " + index},
                      upload("part-" + index, "batch/part-" + index)], needs="plan",
                     strategy={"fail-fast": False, "matrix": {"part": "${{ fromJSON(needs.plan.outputs.parts) }}"}}),
        "report": job([download(name="plan"), download(pattern="part-*"),
                       {"run": "python -m webapp.ops combine --folder batch"}, upload("combined", "batch")],
                      **{"if": "always()", "needs": ["plan", "suite"]}),
    }
    data = {"name": "AutoPlay suite", "on": triggers, "permissions": {"contents": "read"},
            "env": {"SYSTEM": config.system, "ENVIRONMENT": config.env, "TAGS": ",".join(config.tags),
                    "BROWSERS": ",".join(config.browsers)}, "jobs": jobs}

    class Plain(yaml.SafeDumper):
        def ignore_aliases(self, data):
            return True

    return yaml.dump(data, Dumper=Plain, sort_keys=False, width=140)
