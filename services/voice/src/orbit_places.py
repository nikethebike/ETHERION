"""Local GeoNames index. Each lookup inflates only matching name prefixes."""
import asyncio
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
                 latitude=float(lat), longitude=float(lon), exact=not partial)
            for partial, _, uid, name, region, country, lat, lon in sorted(matches)[:60]]


async def places(request):
    query = request.query.get("q", "").strip()
    if not 2 <= len(query) <= 100:
        raise web.HTTPBadRequest()
    return web.json_response({"rows": await asyncio.to_thread(lookup, query)})
