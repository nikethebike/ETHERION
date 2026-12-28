"""Bounded in-memory camera cache. Concurrent clients share the same upstream request."""
import asyncio
import time
from collections import OrderedDict


class CameraCache:
    def __init__(self, limit):
        self.items = OrderedDict()
        self.pending = {}
        self.limit = limit

    async def get(self, key, ttl, loader):
        entry = self.items.get(key)
        if entry and entry[0] > time.monotonic():
            self.items.move_to_end(key)
            return entry[1]
        if key not in self.pending:
            async def fill():
                try:
                    value = await loader()
                    self.items[key] = (time.monotonic() + ttl, value)
                    self.items.move_to_end(key)
                    while len(self.items) > self.limit:
                        self.items.popitem(last=False)
                    return value
                finally:
                    self.pending.pop(key, None)
            task = asyncio.create_task(fill())
            task.add_done_callback(lambda t: None if t.cancelled() else t.exception())
            self.pending[key] = task
        return await asyncio.shield(self.pending[key])

    async def close(self):
        tasks = list(self.pending.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
