"""Public NASA FIRMS observations and small on-demand OpenStreetMap extracts."""
import asyncio
import csv
import io
import json
import time
from datetime import datetime, timezone
from urllib.parse import urlencode

from aiohttp import ClientError, ClientSession, ClientTimeout, web

from .orbit_camera_cache import CameraCache

FIRMS = "https://firms.modaps.eosdis.nasa.gov/data/active_fire/viirs-noaa-20/csv/J1_VIIRS_C2_Global_24h.csv"
OVERPASS = "https://overpass-api.de/api/interpreter?"


async def download(url, limit):
    async with ClientSession(timeout=ClientTimeout(total=48, connect=10),
                             headers={"User-Agent": "ETHERION-Orbit/0.1 (github.com/nikethebike/ETHERION)"}) as session:
        async with session.get(url, allow_redirects=False) as response:
            if response.status != 200:
                raise ValueError("unavailable")
            data = bytearray()
            async for chunk in response.content.iter_chunked(65536):
                data.extend(chunk)
                if len(data) > limit:
                    raise ValueError("oversized feed")
            return data


def fires(data):
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
    if "frp" not in (reader.fieldnames or []):
        raise ValueError("unexpected FIRMS format")
    stamps, rows = {}, []
    for r in reader:
        try:
            key = r["acq_date"] + r["acq_time"].zfill(4)
            if key not in stamps:
                stamp = datetime.strptime(key, "%Y-%m-%d%H%M").replace(tzinfo=timezone.utc)
                stamps[key] = int(stamp.timestamp()) * 1000
            x, y, power = float(r["longitude"]), float(r["latitude"]), float(r["frp"])
            if -180 <= x <= 180 and -90 <= y <= 90 and 0 <= power < 1e7:
                rows.append([x, y, power, stamps[key], r["confidence"]])
        except (KeyError, ValueError, TypeError, AttributeError):
            continue
    if not rows:
        raise ValueError("empty feed")
    rows.sort(key=lambda row: row[2], reverse=True)
    return json.dumps({"rows": rows, "latest": max(row[3] for row in rows)},
                      separators=(",", ":")).encode()


async def load_fires():
    return await asyncio.to_thread(fires, await download(FIRMS, 32_000_000))


def mast_rows(items):
    rows = []
    for item in items:
        tags = item.get("tags", {})
        mobile = tags.get("communication:mobile_phone", "").lower()
        confirmed = mobile in ("yes", "true", "1")
        kind = tags.get("man_made")
        if kind != "mast" and not (confirmed and kind in ("tower", "communications_tower")):
            continue
        if mobile in ("no", "false", "0") or item.get("type") not in ("node", "way", "relation"):
            continue
        point = item.get("center", item)
        lon, lat = point.get("lon"), point.get("lat")
        if lon is None or lat is None or not (-180 <= lon <= 180 and -90 <= lat <= 90):
            continue
        rows.append(dict(id=f"{item['type']}/{item['id']}", point=[lon, lat], mobile=confirmed,
                         name=tags.get("name:ru") or tags.get("name"), operator=tags.get("operator"),
                         height=tags.get("height"), purpose=tags.get("tower:type")))
    return sorted(rows, key=lambda row: not row["mobile"])


def register_surface(app):
    fire_cache, signal_cache = CameraCache(1), CameraCache(32)
    lock = asyncio.Lock()
    last_request = -4

    async def close(_):
        await asyncio.gather(fire_cache.close(), signal_cache.close())

    async def local_features(kind, x, y):
        nonlocal last_request
        if lock.locked() or time.monotonic() - last_request < 4:
            raise web.HTTPTooManyRequests()
        async with lock:
            last_request = time.monotonic()
            if kind == "masts":
                query = (f'[out:json][timeout:15];(nwr["man_made"="mast"](around:10000,{y},{x});'
                         f'nwr["man_made"~"^(tower|communications_tower)$"]'
                         f'["communication:mobile_phone"="yes"](around:10000,{y},{x}););out center 501;')
            else:
                query = f'[out:json][timeout:12];node["highway"="traffic_signals"](around:1500,{y},{x});out body 501;'
            result = json.loads(await download(OVERPASS + urlencode({"data": query}), 1_500_000))
            if result.get("remark"):
                raise ValueError("partial result")
            items = result["elements"]
            if kind == "masts":
                rows = mast_rows(items[:500])
            else:
                rows = [[p["lon"], p["lat"], p["id"], p.get("tags", {}).get("traffic_signals", "")]
                        for p in items[:500] if p.get("type") == "node"]
            return {"rows": rows, "center": [x, y], "limited": len(items) > 500,
                    "updated": result.get("osm3s", {}).get("timestamp_osm_base")}

    async def handler(request):
        try:
            if request.match_info["kind"] == "fires":
                body = await fire_cache.get("viirs", 900, load_fires)
                response = web.Response(body=body, content_type="application/json", zlib_executor_size=100_000)
                response.enable_compression()
                return response
            try:
                x, y = (round(float(request.query[k]), 4) for k in ("lon", "lat"))
                if not (-180 <= x <= 180 and -90 <= y <= 90):
                    raise ValueError()
            except (KeyError, ValueError):
                raise web.HTTPBadRequest()
            kind = request.match_info["kind"]
            data = await signal_cache.get((kind, x, y), 3600, lambda: local_features(kind, x, y))
            return web.json_response(data)
        except (ClientError, asyncio.TimeoutError, ValueError, KeyError, TypeError, csv.Error) as exc:
            raise web.HTTPBadGateway() from exc

    app.on_cleanup.append(close)
    app.router.add_get("/api/orbit/surface/{kind:fires|signals|masts}", handler)
