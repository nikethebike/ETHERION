"""Fixed upstreams and bounded, shared frame caches for Orbit."""
import asyncio
import io
import json
import logging
import re
import time
from datetime import datetime, timezone

from aiohttp import ClientError, ClientSession, ClientTimeout, web

from .orbit import public_json

SAT = "https://nowcoast.noaa.gov/geoserver/observations/satellite/ows?service=WMS&version=1.1.1"
IR = "global_longwave_imagery_mosaic"
STORMS = ("https://services9.arcgis.com/RHVPKKiFTONKtxq3/arcgis/rest/services/"
          "Active_Hurricanes_v1/FeatureServer/")
STEP = 10800


def utc(t):
    return datetime.fromtimestamp(t, timezone.utc)


async def download(session, url, span=None):
    for attempt in range(3):
        try:
            return await read_frame(session, url, span)
        except (ClientError, asyncio.TimeoutError):
            if attempt == 2:
                raise
            await asyncio.sleep(.5 * (attempt+1))


async def read_frame(session, url, span):
    headers = {"Range": f"bytes={span[0]}-{span[1]}"} if span else {}
    async with session.get(url, headers=headers, allow_redirects=False) as response:
        if response.status >= 500:
            response.raise_for_status()
        if response.status != (206 if span else 200):
            raise ValueError(f"Upstream status {response.status}")
        buf = bytearray()
        async for part in response.content.iter_chunked(65536):
            buf.extend(part)
            if len(buf) > 5_000_000:
                raise ValueError("Oversized frame")
        return bytes(buf)


def wind_bytes(messages):
    import eccodes as ec
    import numpy as np

    components = []
    for msg, name in zip(messages, ("10u", "10v")):
        handle = ec.codes_new_from_message(msg)
        try:
            if (ec.codes_get(handle, "shortName") != name or ec.codes_get(handle, "Ni") != 360
                    or ec.codes_get(handle, "Nj") != 181 or ec.codes_get(handle, "jScansPositively")):
                raise ValueError("Unexpected GFS grid")
            components.append(ec.codes_get_values(handle))
        finally:
            ec.codes_release(handle)
    # Row-major from 90 N, longitude 0 eastwards. Interleaved m/s.
    return np.column_stack(components).astype("<f4").tobytes()


async def wind(session, valid, now):
    if valid % STEP or not now-9*3600 <= valid <= now+12*3600:
        raise web.HTTPBadRequest()
    cycle = min(valid, now-5*3600)//21600*21600
    run = utc(cycle)
    url = (f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{run:%Y%m%d}/{run:%H}/atmos/"
           f"gfs.t{run:%H}z.pgrb2.1p00.f{(valid-cycle)//3600:03d}")
    lines = (await download(session, url+".idx")).decode().splitlines()
    offsets = [int(line.split(":")[1]) for line in lines]
    parts = []
    for component in ("UGRD", "VGRD"):
        i = next(i for i, line in enumerate(lines) if f":{component}:10 m above ground:" in line)
        parts.append(await download(session, url, (offsets[i], offsets[i+1]-1)))
    return await asyncio.to_thread(wind_bytes, parts)


def cloud_png(data):
    from PIL import Image, ImageChops

    with Image.open(io.BytesIO(data)) as image:
        if image.size != (2048, 1024):
            raise ValueError("Unexpected satellite grid")
        # Highlight cold, bright cloud tops, preserving gaps in the mosaic.
        gray, mask = image.convert("LA").split()
        alpha = gray.point(lambda v: max(0, min(255, (v-60)*1.6)))
        result = Image.new("RGBA", image.size, (222, 237, 255))
        result.putalpha(ImageChops.multiply(alpha, mask))
        out = io.BytesIO()
        result.save(out, format="PNG")
        return out.getvalue()


async def fetch(kind, stamp, now):
    if kind == "storms":
        url = STORMS+"0/query?where=1%3D1&outFields=*&outSR=4326&f=geojson"
        return (await public_json(url, {}))["features"]
    if kind == "radar":
        data = await public_json("https://api.rainviewer.com/public/weather-maps.json", {})
        return [r for r in data["radar"]["past"] if re.fullmatch(r"/v2/radar/[\w-]+", r["path"])]
    async with ClientSession(timeout=ClientTimeout(total=18, connect=6)) as session:
        if kind == "wind":
            return await wind(session, stamp, now)
        if kind == "clouds":
            xml = await download(session, SAT+"&request=GetCapabilities")
            layer = xml.decode().split("<Name>"+IR+"</Name>", 1)[1].split("</Layer>", 1)[0]
            dates = re.search(r'<Extent name="time"[^>]*>([^<]+)', layer)[1]
            return [int(datetime.fromisoformat(d.strip().replace("Z", "+00:00")).timestamp())
                    for d in dates.split(",")][-8:]
        if stamp % 3600 or not now-10*3600 <= stamp <= now:
            raise web.HTTPBadRequest()
        url = (SAT+f"&request=GetMap&layers={IR}&styles=&srs=EPSG:4326&bbox=-180,-90,180,90"
               f"&width=2048&height=1024&format=image/png&transparent=true&time={utc(stamp):%Y-%m-%dT%H:%M:%SZ}")
        return await asyncio.to_thread(cloud_png, await download(session, url))


def weather_handler():
    cache = {}
    locks = {k: asyncio.Lock() for k in ("clouds", "cloud", "wind", "radar", "storms")}

    async def get(request):
        kind = request.match_info["kind"]
        if kind not in locks:
            raise web.HTTPNotFound()
        try:
            stamp = int(request.query["t"]) if kind in ("wind", "cloud") else 0
        except (ValueError, KeyError):
            raise web.HTTPBadRequest()
        key = kind, stamp
        async with locks[kind]:
            now = int(time.time())
            for k, (expiry, _) in list(cache.items()):
                if expiry <= now:
                    del cache[k]
            if key not in cache:
                try:
                    value = await fetch(kind, stamp, now)
                    cache[key] = (now+(3600 if stamp else 300), value)
                except web.HTTPException:
                    raise
                except Exception:
                    logging.exception("Orbit weather unavailable: %s", kind)
                    cache[key] = (now+20, None)
            value = cache[key][1]
        if value is None:
            raise web.HTTPBadGateway()
        if stamp:
            mime = "image/png" if kind == "cloud" else "application/octet-stream"
            return web.Response(body=value, content_type=mime)
        return web.json_response(value)

    return get
