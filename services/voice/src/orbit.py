"""Read-only public feeds for the local globe."""

import asyncio
import json
import time
from math import isfinite

from aiohttp import ClientError, ClientSession, ClientTimeout, web


def orbit_handler():
    feeds = {
        "space": ("https://celestrak.org/NORAD/elements/gp.php?GROUP=stations&FORMAT=json", 7200),
        "seismic": ("https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson", 300),
        "air": ("https://api.adsb.lol/v2/point", 20),
    }
    cache = {}
    retry = {}
    locks = {name: asyncio.Lock() for name in feeds}

    async def get(request):
        name = request.match_info["layer"]
        if name not in feeds:
            raise web.HTTPNotFound()
        url, ttl = feeds[name]
        if name == "air":
            try:
                lat, lon = (float(request.query[k]) for k in ("lat", "lon"))
            except (KeyError, ValueError):
                raise web.HTTPBadRequest()
            if not (isfinite(lat) and isfinite(lon) and abs(lat) <= 90 and abs(lon) <= 180):
                raise web.HTTPBadRequest()
            url += f"/{lat:.2f}/{lon:.2f}/150"

        async with locks[name]:
            now = time.monotonic()
            if name in cache:
                source, expires, result = cache[name]
                if url == source and now < expires:
                    return web.json_response(result)
            if retry.get(name, 0) > now:
                raise web.HTTPTooManyRequests()
            retry[name] = now + (60 if name != "air" else 3)
            try:
                async with ClientSession(timeout=ClientTimeout(total=12)) as session:
                    async with session.get(url, allow_redirects=False) as response:
                        if response.status != 200:
                            raise ValueError()
                        data = bytearray()
                        async for chunk in response.content.iter_chunked(65536):
                            data.extend(chunk)
                            if len(data) > 4_000_000:
                                raise ValueError()
                rows = json.loads(data)
                if name != "space":
                    rows = rows["features" if name == "seismic" else "ac"]
                if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
                    raise ValueError()
            except (ClientError, asyncio.TimeoutError, ValueError, TypeError, KeyError):
                raise web.HTTPBadGateway()
            result = {"time": int(time.time() * 1000), "rows": rows}
            cache[name] = (url, time.monotonic() + ttl, result)
            return web.json_response(result)

    return get
