"""Bounded in-process rolling minute quotas for the HTTP and Telegram adapters."""

from collections import OrderedDict, deque
from math import ceil
from threading import Lock
from time import monotonic


class MinuteLimit:
    def __init__(self, count: int, *, clock=monotonic, capacity=4096):
        self.count = count
        self.clock = clock
        self.capacity = capacity
        self._hits: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = Lock()

    def take(self, key: str, *, consume: bool = True) -> int:
        """Return zero when admitted, otherwise seconds until a slot opens."""
        with self._lock:
            now = self.clock()
            while self._hits and next(iter(self._hits.values()))[-1] <= now - 60:
                self._hits.popitem(last=False)
            if not consume and key not in self._hits:
                return 0
            if key not in self._hits and len(self._hits) >= self.capacity:
                return ceil(next(iter(self._hits.values()))[-1] + 60 - now)
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= now - 60:
                hits.popleft()
            if len(hits) >= self.count:
                return ceil(hits[0] + 60 - now)
            if not consume:
                return 0
            hits.append(now)
            self._hits.move_to_end(key)
            return 0
