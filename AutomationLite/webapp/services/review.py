"""Optional, scoped schedule requests. Never store environment options or channels."""
import json
import uuid
from datetime import datetime, timedelta

from webapp.services.json_files import read_json, write_json
from webapp.services.private_files import path_lock, write_private
from webapp.services.schedules import Cron, validate


def calendar(items, now):
    events = []
    for schedule, seconds in items:
        if schedule.enabled:
            cron = Cron.parse(schedule.cron)
            start = now
            for _ in range(1440):
                start = cron.next_after(start)
                if not start or start > now + timedelta(days=1):
                    break
                events.append((start, schedule, seconds))
    busy = {}
    for start, schedule, seconds in sorted(events, key=lambda x: x[0]):
        target = schedule.runner
        end = busy.get(target, start)
        busy[target] = max(end, start + timedelta(seconds=seconds))
        yield start, schedule, start < end


class Requests:
    def __init__(self, svc):
        self.svc = svc
        self.path = svc.settings.resolved_runs_dir.parent / "schedule-requests.json"

    def read(self):
        return json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def _check(self, item, actor, fields):
        s = validate({**item, **fields})
        if not actor.can("run", s.system, s.env):
            raise ValueError("Run permission required for this environment.")
        cat = self.svc.catalog.load(s.system)
        ids = {x.test_id for x in cat.select(s.tags)}
        if (not ids or set(s.test_ids) - ids or s.env not in self.svc.systems.environments(s.system)
                or {t.casefold() for t in s.tags} - {t.casefold() for t in cat.all_tags()}):
            raise ValueError("Check environment, tags and selected tests.")
        return s

    def update(self, actor, sid, fields=None, key=None, decision="submit"):
        with path_lock(self.path):
            records = self.read()
            path = self.svc.schedules.path
            data, digest, indent = read_json(path)
            matches = [r for r in data["schedules"] if r.get("id") == sid]
            if len(matches) != 1:
                raise ValueError("Schedule missing or ambiguous.")
            item = matches[0]
            now = datetime.now().isoformat(timespec="seconds")
            if decision == "submit":
                if set(fields) != {"cron", "tags"}:
                    raise ValueError("Only cron and tags are supported.")
                s = self._check(item, actor, fields)
                key = uuid.uuid4().hex
                records[key] = dict(sid=sid, digest=digest, by=actor.username, at=now, state="pending",
                                    before={k: item[k] for k in fields}, after=dict(cron=s.cron, tags=s.tags))
            else:
                r = records.get(key, {})
                if (r.get("sid") != sid or decision not in ("approve", "reject", "rollback")
                        or r["state"] != ("approve" if decision == "rollback" else "pending")
                        or actor.username.casefold() == r["by"].casefold()
                        or not actor.can("schedule") or not actor.can("settings")
                        or not actor.can("run", item["system"], item["env"])):
                    raise ValueError("Requires a separate administrator and an actionable request.")
                if decision != "reject":
                    if digest != r["digest"]:
                        raise ValueError("Schedules changed. Refresh and submit a new request.")
                    patch = r["before" if decision == "rollback" else "after"]
                    self._check(item, actor, patch)
                    item.update(patch)
                    r["digest"] = write_json(path, data, digest, indent)
                r.update(state=decision)
                r[decision] = [actor.username, now]
            write_private(self.path, json.dumps(records, indent=2))
            return key
