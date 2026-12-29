"""Plant inventory and national annual output have different scopes and dates."""
import asyncio
import math
import re
import time

import aiohttp
from aiohttp import web

from .orbit_camera_cache import CameraCache
from .orbit_network import fetch
from .radio_browser import AGENT, tls

GEM = "https://publicgemdata.nyc3.cdn.digitaloceanspaces.com/Current_maps/gnpt/gnpt_map_2026-08.geojson"
PRIS = "https://pris-stats.iaea.org/countrystatistics/country-statistics/"
TRAINS = "https://cdn.mbta.com/realtime/VehiclePositions.json"
COUNTRIES = {
    "Argentina": "AR", "Armenia": "AM", "Belarus": "BY", "Belgium": "BE", "Brazil": "BR",
    "Bulgaria": "BG", "Canada": "CA", "China": "CN", "Czech Republic": "CZ", "Finland": "FI",
    "France": "FR", "Hungary": "HU", "India": "IN", "Iran": "IR", "Japan": "JP", "Mexico": "MX",
    "Netherlands": "NL", "North Korea": "KP", "Pakistan": "PK", "Romania": "RO", "Russia": "RU",
    "Slovakia": "SK", "Slovenia": "SI", "South Africa": "ZA", "South Korea": "KR", "Spain": "ES",
    "Sweden": "SE", "Switzerland": "CH", "Ukraine": "UA", "United Arab Emirates": "AE",
    "United Kingdom": "GB", "United States": "US",
}
ERRORS = (aiohttp.ClientError, OSError, TimeoutError, ValueError, TypeError, KeyError)


def valid(x, y):
    return all(type(a) in (float, int) and abs(a) <= limit for a, limit in ((x, 180), (y, 90)))


def plants(features, stats):
    annual = {}
    for stat in stats:
        if stat.get("statisticType") != "NuclearShare":
            continue
        year = re.search(r"\b20\d\d\b", str(stat.get("numberOfReactors")))
        try:
            gwh, share = float(stat["unit"]), float(stat["capacity"])
        except (ValueError, KeyError, TypeError):
            continue
        if year and math.isfinite(gwh) and gwh >= 0 and 0 <= share <= 100:
            annual[stat["countryCode"]] = dict(year=year[0], gwh=gwh, share=share)
    sites = {}
    for feature in features:
        props = feature["properties"]
        if props["status"] != "operating":
            continue
        x, y = feature["geometry"]["coordinates"]
        if not valid(x, y):
            continue
        code = COUNTRIES.get(props["country-area1"])
        site = sites.setdefault(props["project-id"], dict(
            id=props["project-id"], name=props["name"].removesuffix(" nuclear power plant"),
            country=code, point=[x, y], units=0, mw=0, annual=annual.get(code)))
        site["units"] += 1
        power = props.get("capacity")
        if type(power) not in (int, float) or not 0 < power < 10000:
            site["mw"] = None
        elif site["mw"] is not None:
            site["mw"] += power
    return sorted(sites.values(), key=lambda s: s["name"])


def trains(entities, now):
    result = []
    for item in entities:
        vehicle = item.get("vehicle", {})
        route = vehicle.get("trip", {}).get("route_id", "")
        if not route.startswith("CR-"):
            continue
        pos = vehicle.get("position", {})
        x, y, stamp = pos.get("longitude"), pos.get("latitude"), vehicle.get("timestamp")
        if not valid(x, y) or type(stamp) is not int or not now-180 <= stamp <= now+30:
            continue
        speed = pos.get("speed")
        kmh = round(speed*3.6) if type(speed) in (int, float) and 0 <= speed <= 100 else None
        result.append(dict(id=item["id"], name=vehicle.get("vehicle", {}).get("label") or item["id"],
                           route=route[3:], point=[x, y], stamp=stamp, speed=kmh))
    return result


async def load(kind):
    connector = aiohttp.TCPConnector(ssl=tls())
    async with aiohttp.ClientSession(connector=connector, headers={"User-Agent": AGENT},
                                     timeout=aiohttp.ClientTimeout(total=18)) as session:
        if kind == "trains":
            data = await fetch(session, TRAINS)
            return trains(data["entity"], time.time())
        gem, stats = await asyncio.gather(fetch(session, GEM), fetch(session, PRIS), return_exceptions=True)
        if isinstance(gem, Exception):
            raise gem
        return plants(gem["features"], stats.get("items", []) if isinstance(stats, dict) else [])


def register_world(app):
    cache = CameraCache(2)

    async def handler(request):
        kind = request.match_info["kind"]
        try:
            rows = await cache.get(kind, 15 if kind == "trains" else 86400, lambda: load(kind))
            return web.json_response(rows)
        except ERRORS:
            raise web.HTTPBadGateway() from None

    async def cleanup(_):
        await cache.close()

    app.router.add_get("/api/orbit/world/{kind:trains|nuclear}", handler)
    app.on_cleanup.append(cleanup)
