"""Read-only capacity sampling. Estimates are local and never enable parallelism."""
from __future__ import annotations

import ctypes
import os
import shutil
import sys
from pathlib import Path

MIB = 1024 * 1024


def available_mb():
    try:
        if sys.platform == "win32":
            class Memory(ctypes.Structure):
                _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
                            ("total", ctypes.c_uint64), ("available", ctypes.c_uint64),
                            ("other", ctypes.c_uint64 * 5)]
            data = Memory()
            data.length = ctypes.sizeof(data)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(data)):
                return data.available // MIB
        elif sys.platform.startswith("linux"):
            free = int(Path("/proc/meminfo").read_text().split("MemAvailable:")[1].split()[0]) // 1024
            root = Path("/sys/fs/cgroup")
            if (root / "memory.max").exists():
                limit = (root / "memory.max").read_text().strip()
                if limit.isdigit():
                    used = int((root / "memory.current").read_text())
                    free = min(free, max(0, (int(limit) - used) // MIB))
            return free
    except (OSError, ValueError, IndexError, AttributeError):
        pass
    return None


def capacity(path, config, worker_mb=1536, reserve_mb=2048, *, executions=None, concurrent=1):
    """Default to the existing launch cap. Only the advisory preview may suggest a higher count."""
    free = available_mb()
    disk = shutil.disk_usage(path).free // MIB
    # Conservative allowances for artifact capture until a measured per-worker budget is supplied.
    budget = max(256, int(worker_mb)) + sum(
        256 for key in ("recording", "tracing", "stepCapture") if config.options.get(key))
    jobs = max(1, concurrent)
    cores = os.cpu_count() or 1
    if hasattr(os, "sched_getaffinity"):
        try:
            cores = min(cores, len(os.sched_getaffinity(0)))
        except OSError:
            pass
    ceiling = min(8, max(1, cores // jobs), config.workers if executions is None else executions // jobs)
    if config.options.get("debugOnFailure"):
        ceiling = 1
    workers = None if config.runner or free is None else min(ceiling, max(0, (free - reserve_mb) // (budget * jobs)))
    return free, disk, budget, workers
