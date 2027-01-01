"""Lends cores to threads, one each."""

import queue
from collections.abc import Iterator, Sequence
from contextlib import contextmanager


class Cores:
    def __init__(self, cores: Sequence[int]):
        self.count = len(cores)
        self._free: queue.SimpleQueue[int] = queue.SimpleQueue()
        for cpu in cores:
            self._free.put(cpu)

    @contextmanager
    def one(self) -> Iterator[int]:
        cpu = self._free.get()
        try:
            yield cpu
        finally:
            self._free.put(cpu)
