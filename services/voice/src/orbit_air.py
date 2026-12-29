"""Keep modelled AQI and time-stamped OpenAQ instrument readings distinct."""
import asyncio
import math
import os
import ssl
import time
from datetime import datetime

import aiohttp
from aiohttp import web

from .orbit_camera_cache import CameraCache

METEO = "https://air-quality-api.open-meteo.com/v1/air-quality"
OPENAQ = "https://api.openaq.org/v3/locations"
FIELDS = {"pm2_5": "pm25", "pm10": "pm10", "nitrogen_dioxide": "no2", "ozone": "o3",
          "sulphur_dioxide": "so2", "carbon_monoxide": "co"}
CITIES = [
    ("Москва", 37.62, 55.75), ("Киев", 30.52, 50.45), ("Донецк", 37.80, 48.01),
    ("Санкт-Петербург", 30.31, 59.94), ("Минск", 27.56, 53.90), ("Алматы", 76.89, 43.24),
    ("Новосибирск", 82.92, 55.03), ("Владивосток", 131.88, 43.12), ("Якутск", 129.73, 62.03),
    ("Лондон", -.13, 51.51), ("Париж", 2.35, 48.86), ("Берлин", 13.40, 52.52),
    ("Мадрид", -3.70, 40.42), ("Стамбул", 28.98, 41.01), ("Каир", 31.24, 30.04),
    ("Дубай", 55.27, 25.20), ("Тегеран", 51.39, 35.69), ("Дели", 77.21, 28.61),
    ("Пекин", 116.41, 39.90), ("Токио", 139.69, 35.68), ("Сеул", 126.98, 37.57),
    ("Бангкок", 100.50, 13.76), ("Сингапур", 103.82, 1.35), ("Сидней", 151.21, -33.87),
    ("Найроби", 36.82, -1.29), ("Кейптаун", 18.42, -33.92), ("Лагос", 3.38, 6.52),
    ("Нью-Йорк", -74.01, 40.71), ("Торонто", -79.38, 43.65), ("Лос-Анджелес", -118.24, 34.05),
    ("Мехико", -99.13, 19.43), ("Лима", -77.04, -12.05), ("Сан-Паулу", -46.63, -23.55),
    ("Буэнос-Айрес", -58.38, -34.60), ("Ванкувер", -123.12, 49.28), ("Чикаго", -87.63, 41.88),
]
ERRORS = (aiohttp.ClientError, TimeoutError, ValueError, KeyError, TypeError, OSError)


def number(n):
    return type(n) in (float, int) and math.isfinite(n) and n >= 0


def model(points, rows):
    if isinstance(rows, dict):
        rows = [rows]
    result = []
    for (name, lon, lat), row in zip(points, rows, strict=True):
        current = row.get("current") or {}
        stamp = current.get("time")
        if not number(stamp):
            continue
        indices = {scale: round(current[scale+"_aqi"]) for scale in ("us", "european")
                   if number(current.get(scale+"_aqi"))}
        if not indices:
            continue
        readings = [{"key": key, "value": current[field], "unit": "мкг/м³", "time": stamp}
                    for field, key in FIELDS.items() if number(current.get(field))]
        result.append(dict(id=f"model:{lon}:{lat}", name=name, point=[lon, lat], time=stamp,
                           indices=indices, readings=readings, source="Open-Meteo · CAMS"))
    return result


def monitor(location, rows, now):
    coords = location["coordinates"]
    sensors = {s["id"]: s["parameter"] for s in location["sensors"]}
    values = {}
    for row in rows:
        p = sensors.get(row["sensorsId"])
        if not p or p["name"] not in FIELDS.values() or not number(row.get("value")):
            continue
        stamp = int(datetime.fromisoformat(row["datetime"]["utc"].replace("Z", "+00:00")).timestamp())
        key = p["name"]
        if not 0 <= now-stamp <= 86400 or stamp <= values.get(key, {}).get("time", 0):
            continue
        values[key] = dict(key=key, value=row["value"], time=stamp, unit=p["units"])
    if not values:
        return
    return dict(id=str(location["id"]), name=location["name"] or str(location["id"]),
                point=[coords["longitude"], coords["latitude"]], indices={},
                source="OpenAQ · " + (location.get("provider") or {}).get("name", "—"),
                readings=list(values.values()), time=max(v["time"] for v in values.values()))


async def stations(client, center, key):
    async def get(url, params=None):
        async with client.get(url, params=params, headers={"X-API-Key": key}, allow_redirects=False) as r:
            r.raise_for_status()
            return (await r.json())["results"]

    x, y = center
    rows = await get(OPENAQ, {"coordinates": f"{y},{x}", "radius": 25000, "limit": 100, "mobile": "false"})
    locations = sorted((s for s in rows if not s.get("isMobile") and s.get("coordinates")
                        and any(p["parameter"]["name"] in FIELDS.values() for p in s["sensors"])),
                       key=lambda s: s.get("distance") or 0)[:6]

    async def latest(location):
        rows = await get(f"{OPENAQ}/{int(location['id'])}/latest")
        return monitor(location, rows, time.time())

    results = await asyncio.gather(*(latest(s) for s in locations), return_exceptions=True)
    return [s for s in results if isinstance(s, dict)], any(isinstance(s, Exception) for s in results)


async def frame(center, key):
    import truststore
    points = CITIES if center is None else [("Центр карты", *center)]
    connector = aiohttp.TCPConnector(ssl=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT), limit=4)
    async with aiohttp.ClientSession(connector=connector, timeout=aiohttp.ClientTimeout(total=12)) as client:
        async def forecast():
            params = {"longitude": ",".join(str(p[1]) for p in points),
                      "latitude": ",".join(str(p[2]) for p in points),
                      "timeformat": "unixtime", "current": ",".join(["us_aqi", "european_aqi", *FIELDS])}
            async with client.get(METEO, params=params, allow_redirects=False) as r:
                r.raise_for_status()
                return model(points, await r.json())

        tasks = [forecast()]
        if center and key:
            tasks.append(stations(client, center, key))
        results = await asyncio.gather(*tasks, return_exceptions=True)
        models = results[0] if isinstance(results[0], list) else []
        readings = []
        status = "ready" if key else "missing"
        if len(results) > 1:
            if isinstance(results[1], Exception):
                status = "error"
            else:
                readings, partial = results[1]
                status = "partial" if partial else "ok" if readings else "empty"
        if not models and not readings and status not in ("empty", "error", "partial"):
            raise ValueError("Air data unavailable")
        return dict(rows=models + readings, openaq=status, model=bool(models))


def register_air(app):
    cache = CameraCache(48)
    key = os.getenv("ETHERION_OPENAQ_API_KEY") or os.getenv("OPENAQ_API_KEY")

    async def handler(request):
        center = None
        if request.query:
            try:
                x, y = float(request.query["lon"]), float(request.query["lat"])
                if not (abs(x) <= 180 and abs(y) <= 90):
                    raise ValueError
                center = round(x, 4), round(y, 4)
            except (KeyError, ValueError):
                raise web.HTTPBadRequest()
        try:
            return web.json_response(await cache.get(center, 900, lambda: frame(center, key)))
        except ERRORS:
            raise web.HTTPBadGateway()

    app.router.add_get("/api/orbit/air-quality", handler)

    async def cleanup(_):
        await cache.close()
    app.on_cleanup.append(cleanup)
