"""Session-only observations, independent of runner scheduling and watchdogs."""
import shutil
import time
from collections import deque
from datetime import datetime
from statistics import median

from nicegui import ui

from webapp.auth import guard
from webapp.services.capacity import MIB, available_mb
from webapp.ui.workbench import window


def duration(run):
    try:
        start = datetime.fromisoformat(run.started_at)
        end = datetime.fromisoformat(run.finished_at) if run.finished_at else datetime.now(start.tzinfo)
        return max(0, int((end - start).total_seconds()))
    except (TypeError, ValueError):
        return None


def stage(run):
    if run.paused:
        return "Paused · waiting for input"
    if run.report_status == "generating":
        return "Generating report"
    if run.status == "running" and run.collected is None and not run.results:
        return "Waiting for collection or first result"
    return run.status.capitalize()


def monitor(panel):
    r = panel._run()
    if not r:
        ui.notify("Select a run first.")
        return
    cfg = r.config
    if not guard("view", system=cfg.system, env=cfg.env):
        return
    dlg = window("Execution monitor")
    samples = deque(maxlen=60)
    with dlg.body:
        ui.label(f"{r.id} · {cfg.system} / {cfg.env} · {r.claimed_by or cfg.runner or 'Local'}")
        status = ui.label().props('aria-live="polite"')
        ui.label("A quiet period alone does not mean the run has stalled.")
        previous = [other for other in panel.svc.runs.list()
                    if other.created_at < r.created_at and other.config == cfg and other.finished_at
                    and other.status in ("passed", "failed") and not other.debug_pauses][:10]
        seconds = [d for other in previous if (d := duration(other)) is not None]
        if seconds:
            ui.label(f"Median duration · {median(seconds):g}s across {len(seconds)} prior matching configurations. "
                     "Actual tests may differ if tags changed.")
        else:
            ui.label("No comparable timing history.")
        enabled = ui.switch("Sample local free RAM and disk every 5 seconds", value=False)
        if cfg.runner or r.claimed_by or not r.active:
            enabled.disable()
            ui.label("Sampling is available only for active local runs.")
        ui.label("Host estimates only. Last 60 samples stay in this dialog and are discarded on close.")
        summary = ui.label()
        history = ui.label().classes("whitespace-pre-wrap")

        def refresh():
            if panel.svc.runs.get(r.id) is not r:
                dlg.close()
                return
            age = getattr(r, "_event_at", None)
            elapsed = duration(r)
            status.text = (stage(r) + (f" · {elapsed}s elapsed" if elapsed is not None else "")
                           + (f" · last update {int(time.monotonic() - age)}s ago" if r.active and age else ""))
            if not r.active:
                enabled.disable()
            if not (enabled.value and r.active and not cfg.runner and not r.claimed_by):
                return
            try:
                disk = shutil.disk_usage(r.dir).free // MIB
            except OSError:
                disk = None
            samples.append((datetime.now().strftime("%H:%M:%S"), available_mb(), disk))
            ram = [m for _, m, _ in samples if m is not None]
            summary.text = f"Lowest available RAM · {min(ram)} MiB" if ram else "RAM unavailable"
            history.text = "\n".join(f"{t} · RAM {m if m is not None else '—'} MiB · "
                                     f"disk {d if d is not None else '—'} MiB" for t, m, d in reversed(samples))

        ui.timer(5, refresh, immediate=True)
