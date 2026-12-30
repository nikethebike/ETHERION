"""Local GeoNames index. Each lookup inflates only matching name prefixes."""
import asyncio
import math
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile
from aiohttp import web

INDEX = Path(__file__).with_name("data") / "places.zip"


def normalize(text):
    return "".join(c for c in text.casefold().replace("ё", "е") if c.isalnum())


@lru_cache(maxsize=32)
def shard(prefix):
    with ZipFile(INDEX) as db:
        try:
            return db.read(prefix).decode().splitlines()
        except KeyError:
            return []


def lookup(text):
    city, _, area = text.partition(",")
    term, area = normalize(city), normalize(area)
    if len(term) < 2:
        return []
    matches = []
    for line in shard(term[:2]):
        keys, uid, name, region, country, lat, lon, population = line.split("\t")
        names = keys.split("|")
        if area and area not in normalize(region + country):
            continue
        if any(s.startswith(term) for s in names):
            matches.append((term not in names, -int(population), uid, name, region, country, lat, lon))
    return [dict(id=int(uid), name=name, admin1=region, country=country,
                 latitude=float(lat), longitude=float(lon), exact=not partial, population=-population)
            for partial, population, uid, name, region, country, lat, lon in sorted(matches)[:60]]


@lru_cache(maxsize=1)
def world():
    return ZipFile(INDEX.with_name("world_places.zip"))


@lru_cache(maxsize=24)
def records(key):
    try:
        return world().read(key).decode().splitlines()
    except KeyError:
        return []


def place(fields):
    uid, name, region, code, lat, lon, pop, zone, height, kind, updated = fields
    return dict(id=int(uid), name=name, admin1=region, country_code=code, latitude=float(lat),
                longitude=float(lon), population=int(pop or 0), timezone=zone, feature_code=kind,
                elevation=int(height) if height else None, updated=updated)


def search(text):
    local = {r["id"]: r for r in lookup(text)}
    name, _, area = text.partition(",")
    term = normalize(name)
    if len(term) < 2:
        return []
    for line in records(term[:2]):
        aliases, *fields = line.split("\t")
        names = [s for s in aliases.split("|") if normalize(s).startswith(term)]
        if not names:
            continue
        row = place(fields)
        if area and normalize(area) not in normalize(row["admin1"]+row["country_code"]):
            continue
        exact = next((s for s in names if normalize(s) == term), None)
        row["exact"] = bool(exact)
        if exact and any("а" <= c <= "я" for c in term):
            row["name"] = exact
        uid = row["id"]
        local[uid] = {**row, **local.get(uid, {})}
    return sorted(local.values(), key=lambda r: (not r["exact"], -r["population"]))[:60]


def nearby(lat, lon, radius):
    # Search only intersecting five-degree cells, wrapping at the antimeridian.
    delta = radius / 110
    dx = min(180, delta / max(.001, math.cos(math.radians(min(90, abs(lat)+delta)))))
    best = None
    for y in range(math.floor((lat-delta)/5), math.floor((lat+delta)/5)+1):
        for x in range(math.floor((lon-dx)/5), math.floor((lon+dx)/5)+1):
            for line in records(f"@{y},{(x+36)%72-36}"):
                fields = line.split("\t")
                a, b = float(fields[4]), float(fields[5])
                if abs(a-lat) > delta:
                    continue
                d = (math.sin(math.radians(a-lat)/2)**2 + math.cos(math.radians(lat)) *
                     math.cos(math.radians(a))*math.sin(math.radians(b-lon)/2)**2)
                km = 12742*math.asin(math.sqrt(min(1, d)))
                if km <= radius:
                    best, radius = fields, km
    return [dict(place(best), distance=round(radius, 2))] if best else []


async def places(request):
    if "lat" in request.query:
        try:
            lat, lon = float(request.query["lat"]), float(request.query["lon"])
            radius = float(request.query.get("radius", 10))
            if not (-90 <= lat <= 90 and -180 <= lon <= 180 and 0 < radius <= 30):
                raise ValueError()
        except (ValueError, KeyError):
            raise web.HTTPBadRequest() from None
        return web.json_response({"rows": await asyncio.to_thread(nearby, lat, lon, radius)})
    query = request.query.get("q", "").strip()
    if not 2 <= len(query) <= 100:
        raise web.HTTPBadRequest()
    return web.json_response({"rows": await asyncio.to_thread(search, query)})
