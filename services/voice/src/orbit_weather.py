"""Fixed upstreams and bounded, shared frame caches for Orbit."""
import asyncio
import io
import json
import logging
import re
import subprocess
import sys
from pathlib import Path
import time
import xml.etree.ElementTree as ET
from urllib.parse import urlencode
from datetime import datetime, timezone

from aiohttp import ClientError, ClientSession, ClientTimeout, web

from .orbit import public_json

SAT = "https://nowcoast.noaa.gov/geoserver/observations/satellite/ows?service=WMS&version=1.1.1"
IR = "global_longwave_imagery_mosaic"
STORMS = ("https://services9.arcgis.com/RHVPKKiFTONKtxq3/arcgis/rest/services/"
          "Active_Hurricanes_v1/FeatureServer/")
STEP = 10800
FIELDS = {"temperature": "TMP:2 m above ground", "humidity": "RH:2 m above ground",
          "pressure": "PRMSL:mean sea level", "rain": "PRATE:surface"}
PERIMETERS = ("https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/"
              "WFIGS_Interagency_Perimeters/FeatureServer/0/query")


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


def decode_gfs(kind, parts):
    worker = Path(__file__).with_name("weather_grib.py")
    return subprocess.run(
        [sys.executable, str(worker), kind, str(len(parts[0]))],
        input=b"".join(parts), stdout=subprocess.PIPE, timeout=16, check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
    ).stdout


async def wind(session, valid, now, kind="wind"):
    if valid % STEP or not now-9*3600 <= valid <= now+12*3600:
        raise web.HTTPBadRequest()
    cycle = min(valid, now-5*3600)//21600*21600
    run = utc(cycle)
    url = (f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{run:%Y%m%d}/{run:%H}/atmos/"
           f"gfs.t{run:%H}z.pgrb2.1p00.f{(valid-cycle)//3600:03d}")
    lines = (await download(session, url+".idx")).decode().splitlines()
    offsets = [int(line.split(":")[1]) for line in lines]
    parts = []
    fields = ("UGRD:10 m above ground", "VGRD:10 m above ground") if kind == "wind" else (FIELDS[kind],)
    for component in fields:
        i = next(i for i, line in enumerate(lines) if f":{component}:" in line and " ave " not in line)
        parts.append(await download(session, url, (offsets[i], offsets[i+1]-1)))
    return await asyncio.to_thread(decode_gfs, kind, parts)


def flashes(data):
    import h5py
    with h5py.File(io.BytesIO(data), "r") as f:
        lon, lat, quality = (f[k][:] for k in ("flash_lon", "flash_lat", "flash_quality_flag"))
        return [[round(float(x), 4), round(float(y), 4)] for x, y, flag in zip(lon, lat, quality)
                if flag == 0 and -180 <= x <= 180 and -90 <= y <= 90]


async def lightning(session, satellite, now):
    root = f"https://noaa-goes{satellite}.s3.amazonaws.com/"
    for hour in (now, now-3600):
        prefix = f"GLM-L2-LCFA/{utc(hour):%Y/%j/%H}/"
        listing = ET.fromstring(await download(session, root+"?list-type=2&prefix="+prefix))
        for node in reversed(listing.findall(".//{*}Key")):
            path = node.text or ""
            match = re.fullmatch(prefix+rf"OR_GLM-L2-LCFA_G{satellite}_s(\d{{13}})\d_e\d+_c\d+\.nc", path)
            if not match:
                continue
            stamp = int(datetime.strptime(match[1], "%Y%j%H%M%S").replace(tzinfo=timezone.utc).timestamp())
            if 0 <= now-stamp <= 900:
                points = await asyncio.to_thread(flashes, await download(session, root+path))
                return {"satellite": satellite, "time": stamp, "points": points}
        if now % 3600 > 900:
            break
    raise ValueError("No recent GLM frame")


async def perimeters(session, now):
    since = utc(now-7*86400).strftime("%Y-%m-%d %H:%M:%S")
    query = urlencode(dict(where=f"attr_IncidentTypeCategory='WF' AND poly_DateCurrent >= TIMESTAMP '{since}'",
                           outFields="poly_IncidentName,poly_GISAcres,poly_DateCurrent,attr_FireOutDateTime",
                           orderByFields="poly_DateCurrent DESC", resultRecordCount=100, outSR=4326,
                           geometryPrecision=5, maxAllowableOffset=0.0003, f="geojson"))
    data = json.loads(await download(session, PERIMETERS+"?"+query))
    result = []
    for row in data["features"]:
        geo, p = row.get("geometry"), row["properties"]
        if not geo or geo["type"] not in ("Polygon", "MultiPolygon"):
            continue
        polygons = geo["coordinates"] if geo["type"] == "MultiPolygon" else [geo["coordinates"]]
        rings = [ring for poly in polygons for ring in poly if len(ring) >= 4]
        if rings:
            result.append(dict(name=p["poly_IncidentName"] or "NIFC", time=p["poly_DateCurrent"],
                               out=bool(p["attr_FireOutDateTime"]), acres=p["poly_GISAcres"], rings=rings))
    return result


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
    import ssl
    import truststore
    from aiohttp import TCPConnector
    connector = TCPConnector(ssl=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT))
    async with ClientSession(timeout=ClientTimeout(total=18, connect=6), connector=connector) as session:
        if kind == "wind" or kind in FIELDS:
            return await wind(session, stamp, now, kind)
        if kind == "perimeters":
            return await perimeters(session, now)
        if kind == "lightning":
            frames = await asyncio.gather(*(lightning(session, n, now) for n in (19, 18)), return_exceptions=True)
            valid = [f for f in frames if isinstance(f, dict)]
            if not valid:
                raise ValueError("GLM unavailable")
            return valid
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
    locks = {k: asyncio.Lock() for k in ("clouds", "cloud", "wind", "radar", "storms", "lightning", "perimeters", *FIELDS)}

    async def get(request):
        kind = request.match_info["kind"]
        if kind not in locks:
            raise web.HTTPNotFound()
        try:
            stamp = int(request.query["t"]) if kind in ("wind", "cloud", *FIELDS) else 0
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
                    cache[key] = (now+(3600 if stamp else 45 if kind == "lightning" else 300), value)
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
