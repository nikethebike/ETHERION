"""Read-only public feeds for the local globe."""

import asyncio
import json
import os
import re
import time
from pathlib import Path
from urllib.parse import urlencode
from math import isfinite

from aiohttp import ClientConnectionError, ClientError, ClientSession, ClientTimeout, WSMsgType, web
from .orbit_registry import registry_handler


def object_handler():
    return registry_handler(public_json)


async def public_json(url, headers):
    large = url == "https://celestrak.org/NORAD/elements/gp.php?GROUP=starlink&FORMAT=json"
    async with ClientSession(timeout=ClientTimeout(total=60 if large else 12, connect=5)) as session:
        for attempt in range(3):
            try:
                async with session.get(url, headers=headers, allow_redirects=False) as response:
                    if response.status == 404 and url.startswith("https://api.adsbdb.com/v0/"):
                        return {"response": {}}
                    if response.status != 200:
                        raise ValueError()
                    data = bytearray()
                    async for chunk in response.content.iter_chunked(65536):
                        data.extend(chunk)
                        if len(data) > (16_000_000 if large else 4_000_000):
                            raise ValueError()
                    return await asyncio.to_thread(json.loads, data) if large else json.loads(data)
            except (ClientConnectionError, asyncio.TimeoutError):
                if attempt == 2:
                    raise
                await asyncio.sleep(.5 * (attempt + 1))


def center(request):
    try:
        lat, lon = (float(request.query[k]) for k in ("lat", "lon"))
    except (KeyError, ValueError):
        raise web.HTTPBadRequest()
    if not (isfinite(lat) and isfinite(lon) and abs(lat) <= 90 and abs(lon) <= 180):
        raise web.HTTPBadRequest()
    return lat, lon


def weather_url(url, lat, lon):
    # 25 samples, centre first so the card and the map use the same forecast.
    offsets = [(0, 0)] + [(x, y) for y in range(-2, 3) for x in range(-2, 3) if x or y]
    return url + "?" + urlencode({
        "latitude": ",".join(f"{max(-90, min(90, lat+y)):.3f}" for x, y in offsets),
        "longitude": ",".join(f"{(lon+2*x+180)%360-180:.3f}" for x, y in offsets),
        "wind_speed_unit": "ms",
        "current": "temperature_2m,precipitation,cloud_cover,wind_speed_10m,wind_direction_10m",
    })


async def marine_stream(request):
    key = os.getenv("AISSTREAM_API_KEY")
    if not key:
        raise web.HTTPServiceUnavailable(text="AISStream")
    lat, lon = center(request)
    boxes = []
    for delta in (0, -360, 360):
        left, right = max(-180, lon-3+delta), min(180, lon+3+delta)
        if left < right:
            boxes.append([[max(-90, lat-2), left], [min(90, lat+2), right]])
    async with ClientSession(timeout=ClientTimeout(total=15)) as session:
        try:
            async with session.ws_connect("wss://stream.aisstream.io/v0/stream", compress=15,
                                          heartbeat=25, max_msg_size=65536) as ws:
                await ws.send_json({"APIKey": key, "BoundingBoxes": boxes,
                                    "FilterMessageTypes": ["PositionReport", "StandardClassBPositionReport",
                                                           "ExtendedClassBPositionReport"]})
                out = web.StreamResponse(headers={"Content-Type": "application/x-ndjson", "Cache-Control": "no-store"})
                await out.prepare(request)
                async for message in ws:
                    if message.type not in (WSMsgType.TEXT, WSMsgType.BINARY):
                        break
                    body = json.loads(message.data)
                    if "error" in body or "Error" in body:
                        break
                    meta = body.get("MetaData") or {}
                    report = (body.get("Message") or {}).get(body.get("MessageType")) or {}
                    if meta.get("MMSI") and report.get("Latitude") is not None:
                        row = {"mmsi": meta["MMSI"], "name": meta.get("ShipName"),
                               "lat": report["Latitude"], "lon": report.get("Longitude"),
                               "sog": report.get("Sog"), "cog": report.get("Cog"),
                               "timestampExternal": int(time.time()*1000)}
                        await out.write((json.dumps(row)+"\n").encode())
                    elif body.get("SubscriptionConfirmation"):
                        await out.write(b"{}\n")
                return out
        except (ClientError, asyncio.TimeoutError, ValueError):
            raise web.HTTPBadGateway()


_NON_CIVIL = re.compile(
    r"\b(military|defen[cs]e|reconnaissance|classified|spy|intelligence|armed forces|"
    r"air force|space force|navy|army|national security|top secret|ussf|nrol?|jsdf|sicral|"
    r"starshield|missile|warfare|dod|mod|pla)\b", re.I
)


def civil_launches(entries):
    """Best-effort payload classification. A military launch site can host civil missions."""
    for launch in entries:
        mission = launch.get("mission") or {}
        kind = mission.get("type")
        status = (launch.get("status") or {}).get("abbrev")
        if status not in {"Go", "TBC", "TBD", "Hold"} or not launch.get("net"):
            continue
        if not kind or kind.lower() in {"unknown", "other", "tbd"}:
            continue
        fields = [kind, launch.get("name"), mission.get("description")]
        for agency in mission.get("agencies") or []:
            fields.extend([agency.get("name"), agency.get("abbrev"), (agency.get("type") or {}).get("name")])
        if _NON_CIVIL.search(" ".join(filter(None, fields))):
            continue
        pad = launch.get("pad") or {}
        yield {
            "id": launch["id"], "name": launch["name"], "net": launch["net"],
            "precision": (launch.get("net_precision") or {}).get("abbrev"),
            "status": status, "kind": kind,
            "provider": (launch.get("launch_service_provider") or {}).get("name"),
            "pad": pad.get("name"), "location": (pad.get("location") or {}).get("name"),
            "lat": pad.get("latitude"), "lon": pad.get("longitude"),
        }


def orbit_handler():
    feeds = {
        "worldair": ("https://opensky-network.org/api/states/all", 120),
        "aircraft": ("https://api.adsbdb.com/v0/aircraft/", 3600),
        "launches": ("https://ll.thespacedevs.com/2.3.0/launches/upcoming/"
                     "?limit=50&mode=normal&format=json", 900),
        "space": ("https://celestrak.org/NORAD/elements/gp.php?GROUP=stations&FORMAT=json", 7200),
        "geo": ("https://celestrak.org/NORAD/elements/gp.php?GROUP=geo&FORMAT=json", 7200),
        "seismic": ("https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_week.geojson", 300),
        "air": ("https://api.adsb.lol/v2/point", 20),
        "ships": ("https://meri.digitraffic.fi/api/ais/v1/locations", 30),
        "cities": ("https://geocoding-api.open-meteo.com/v1/search", 3600),
        "weather": ("https://api.open-meteo.com/v1/forecast", 900),
        "fronts": ("https://mapservices.weather.noaa.gov/vector/rest/services/outlooks/"
                   "natl_fcst_wx_chart/MapServer/2/query?where=1%3D1&outFields=feat,popupconte,idp_filedate"
                   "&outSR=4326&f=geojson", 3600),
    }
    feeds["starlink"] = ("https://celestrak.org/NORAD/elements/gp.php?GROUP=starlink&FORMAT=json", 7200)
    feeds["rassvet"] = ("https://celestrak.org/NORAD/elements/gp.php?NAME=RASSVET&FORMAT=json", 7200)
    for group in ("weather", "science", "resource", "galileo"):
        feeds["sat_"+group] = ("https://celestrak.org/NORAD/elements/gp.php?GROUP="+group+"&FORMAT=json", 7200)
    cache = {}
    vessels = {}
    metadata_expiry = 0
    retry = {}
    locks = {name: asyncio.Lock() for name in feeds}

    async def get(request):
        nonlocal vessels, metadata_expiry
        name = request.match_info["layer"]
        if name not in feeds:
            raise web.HTTPNotFound()
        url, ttl = feeds[name]
        if name == "aircraft":
            hex_id = request.query.get("hex", "")
            callsign = request.query.get("flight", "")
            if not re.fullmatch(r"[a-fA-F0-9]{6}", hex_id) or not re.fullmatch(r"[A-Z0-9]{0,8}", callsign):
                raise web.HTTPBadRequest()
            url += hex_id + ("?callsign="+callsign if callsign else "")
        elif name == "cities":
            q = request.query.get("q", "").strip()
            if not 2 <= len(q) <= 100:
                raise web.HTTPBadRequest()
            url += "?" + urlencode({"name": q, "count": 12, "language": "ru"})
        elif name == "weather":
            url = weather_url(url, *center(request))
        elif name == "air":
            lat, lon = center(request)
            url += f"/{lat:.2f}/{lon:.2f}/150"

        async with locks[name]:
            now = time.monotonic()
            if name in cache:
                source, expires, result = cache[name]
                if url == source and now < expires:
                    return web.Response(body=result, content_type="application/json")
            if retry.get(name, 0) > now:
                raise web.HTTPTooManyRequests()
            retry[name] = now + {"cities": .4, "weather": 3, "air": 3, "ships": 15, "fronts": 10, "aircraft": 1}.get(name, 60)
            headers = {"Digitraffic-User": "ETHERION/0.1", "Accept": "application/geo+json"} if name == "ships" else {}
            try:
                if name in {"starlink", "rassvet"}:
                    rows, ttl = await constellation(name, url, ttl)
                else:
                    rows = await public_json(url, headers)
                if name == "worldair":
                    rows = [{"hex": s[0], "flight": s[1], "country": s[2], "observed": s[3]*1000,
                             "lon": s[5], "lat": s[6], "meters": s[13] if s[13] is not None else s[7],
                             "velocity": s[9], "track": s[10], "climb": s[11]}
                            for s in rows["states"] if len(s)>13 and s[3] and not s[8]
                            and rows["time"]-s[3]<120 and re.fullmatch(r"[A-Z]{3}\d[A-Z0-9]*", (s[1] or "").strip())
                            and not re.match(r"^(RCH|RRR|CNV|IAM|GAF|FAF|NATO|ASY|MMF)", s[1])]
                elif name == "aircraft":
                    info = rows.get("response")
                    info = info if isinstance(info, dict) else {}
                    if not info.get("flightroute") and callsign:
                        route = await public_json("https://api.adsbdb.com/v0/callsign/"+callsign, {})
                        if isinstance(route.get("response"), dict):
                            info.update(route["response"])
                    rows = [info]
                elif name == "launches":
                    rows = list(civil_launches(rows["results"]))
                elif name == "cities":
                    rows = [r for r in rows.get("results", []) if r.get("feature_code", "").startswith("PPL")]
                elif name in {"air", "seismic", "ships", "fronts"}:
                    rows = rows["ac" if name == "air" else "features"]
                    if name == "ships":
                        if now >= metadata_expiry:
                            metadata_expiry = now+600
                            try:
                                meta = await public_json("https://meri.digitraffic.fi/api/ais/v1/vessels",
                                                         {"Digitraffic-User": "ETHERION/0.1", "Accept": "application/json"})
                                vessels = {v["mmsi"]: v for v in meta}
                            except (ClientError, asyncio.TimeoutError, ValueError, TypeError, KeyError):
                                metadata_expiry = now+60
                        for item in rows:
                            p = item["properties"]
                            item["properties"] = {**vessels.get(p["mmsi"], {}), **p}
                if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
                    raise ValueError()
            except (ClientError, asyncio.TimeoutError, ValueError, TypeError, KeyError):
                raise web.HTTPBadGateway()
            result = {"time": int(time.time() * 1000), "rows": rows}
            body = await asyncio.to_thread(lambda: json.dumps(result, ensure_ascii=False).encode())
            cache[name] = (url, time.monotonic() + ttl, body)
            return web.Response(body=body, content_type="application/json")

    return get


async def constellation(name, url, ttl):
    # Keep CelesTrak's refresh interval across restarts. Only named payloads qualify.
    path = Path(__file__).resolve().parents[3] / ".cache" / "orbit-data" / (name + ".json")
    pattern = re.compile(r"STARLINK-\d+(?: \[DTC\])?" if name == "starlink" else r"RASSVET-\d+ \d+")
    age = time.time() - path.stat().st_mtime if path.exists() else ttl
    cached = 0 <= age < ttl
    try:
        rows = await asyncio.to_thread(lambda: json.loads(path.read_bytes())) if cached else None
    except (OSError, ValueError):
        rows = None
    if not rows:
        cached = False
        rows = await public_json(url, {})
    if not isinstance(rows, list):
        raise ValueError()
    rows = [r for r in rows if isinstance(r, dict) and pattern.fullmatch(str(r.get("OBJECT_NAME")))]
    if not rows:
        raise ValueError()
    if not cached:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            await asyncio.to_thread(lambda: path.write_text(json.dumps(rows), encoding="utf8"))
        except OSError:
            pass
    return rows, ttl - age if cached else ttl
