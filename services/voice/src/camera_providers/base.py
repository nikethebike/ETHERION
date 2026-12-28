"""Shared size, timeout and concurrency limits for trusted camera providers."""
import asyncio
import json
from email.utils import parsedate_to_datetime
from aiohttp import ClientSession, ClientTimeout
from ..orbit_camera_cache import CameraCache


class CameraProvider:
    headers = {"User-Agent": "ETHERION/0.1", "Accept-Encoding": "gzip"}

    def __init__(self):
        self.catalog = CameraCache(2)
        self.meta = CameraCache(48)
        self.frames = CameraCache(24)
        self.slots = asyncio.Semaphore(5)
        self.session = None

    async def close(self, app):
        for cache in [self.frames, self.meta, self.catalog]:
            await cache.close()
        if self.session:
            await self.session.close()

    async def fetch(self, url, image=False):
        if not self.session:
            self.session = ClientSession(timeout=ClientTimeout(total=14, connect=5),
                                         headers=self.headers)
        accept = "image/jpeg" if image else "application/geo+json, application/json"
        async with self.slots, self.session.get(url, allow_redirects=False, headers={"Accept": accept}) as response:
            if response.status != 200:
                raise ValueError("provider unavailable")
            data = bytearray()
            async for chunk in response.content.iter_chunked(65536):
                data.extend(chunk)
                if len(data) > (4_000_000 if image else 8_000_000):
                    raise ValueError("payload too large")
            if not image:
                return json.loads(data)
            if response.content_type != "image/jpeg" or not data.startswith(b"\xff\xd8"):
                raise ValueError("invalid frame")
            modified = response.headers.get("Last-Modified")
            return bytes(data), int(parsedate_to_datetime(modified).timestamp()*1000) if modified else None
