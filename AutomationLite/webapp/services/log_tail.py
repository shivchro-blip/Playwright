"""Read finished console logs lazily. Share a bounded cache across history views."""
from collections import OrderedDict, deque
from collections.abc import Sequence
from pathlib import Path
from sys import getsizeof
from threading import Lock

_BUDGET = 12 * 1024 * 1024
_cache = OrderedDict()
_lock = Lock()


class LogTail(Sequence):
    def __init__(self, path: Path, limit: int):
        self.path = path
        self.limit = limit

    def _lines(self):
        try:
            stat = self.path.stat()
            key = (self.path, stat.st_mtime_ns, stat.st_size, self.limit)
            with _lock:
                if key in _cache:
                    _cache.move_to_end(key)
                    return _cache[key][0]
            # Universal newline handling, including split UTF-8 sequences at block boundaries.
            with self.path.open(encoding="utf-8", errors="replace") as file:
                tail = deque(maxlen=self.limit)
                for line in file:
                    tail.extend(line.splitlines())
        except OSError:
            return []
        lines = list(tail)
        size = getsizeof(lines) + sum(map(getsizeof, lines))
        if size <= _BUDGET:
            with _lock:
                _cache[key] = lines, size
                while len(_cache) > 32 or sum(r[1] for r in _cache.values()) > _BUDGET:
                    _cache.popitem(last=False)
        return lines

    def __len__(self):
        return len(self._lines())

    def __getitem__(self, key):
        return self._lines()[key]

    def __iter__(self):
        return iter(self._lines())

    def __eq__(self, other):
        return self._lines() == other
