"""Public Radio Browser mirrors. Keep station URLs on the server."""
import asyncio
import ssl
from uuid import UUID

import aiohttp

from .orbit_places import lookup, normalize

AGENT = "ETHERION-Orbit/0.1 (github.com/nikethebike/ETHERION)"
MIRRORS = ("de1", "fi1")


def tls():
    import truststore
    return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)


async def catalog(path, params):
    async with aiohttp.ClientSession(headers={"User-Agent": AGENT},
                                     timeout=aiohttp.ClientTimeout(total=12)) as client:
        for host in MIRRORS:
            try:
                async with client.get(f"https://{host}.api.radio-browser.info/json/{path}",
                                      params=params, ssl=tls(), allow_redirects=False) as response:
                    if response.status != 200:
                        continue
                    rows = await response.json(content_type=None)
                    if isinstance(rows, list):
                        return rows
            except (aiohttp.ClientError, TimeoutError, ValueError):
                continue
    raise OSError("Radio Browser unavailable")


def station(row):
    try:
        uid = str(UUID(row["stationuuid"]))
        url = row.get("url_resolved") or row["url"]
        if not url.startswith(("https://", "http://")) or row.get("hls") or ".m3u8" in url.lower():
            return
        lat, lon = row.get("geo_lat"), row.get("geo_long")
        point = None
        if lat is not None and lon is not None and -90 <= lat <= 90 and -180 <= lon <= 180 and (lat or lon):
            point = [lon, lat]
        def field(name, size=120):
            return str(row.get(name) or "").strip()[:size]
        return dict(id=uid, name=field("name"), country=field("country"), code=field("countrycode"),
                    region=field("state"), language=field("language"), tags=field("tags", 200),
                    point=point, codec=field("codec"), bitrate=int(row.get("bitrate") or 0),
                    checked=field("lastcheckoktime_iso8601"), url=url, logo=field("favicon", 1024))
    except (TypeError, KeyError, ValueError, AttributeError):
        return


async def search(name, country, genre, city, geo):
    params = dict(hidebroken="true", limit=400, order="clickcount", reverse="true")
    if geo:
        params["has_geo_info"] = "true"
    if country:
        params["countrycode"] = country
    if genre:
        params["tag"] = genre
    if name:
        params["name"] = name
    center = None
    if city:
        matches = await asyncio.to_thread(lookup, city)
        if matches and matches[0]["exact"]:
            center = [matches[0]["longitude"], matches[0]["latitude"]]
            x, y = center
            params.update(geo_lat_min=y-.45, geo_lat_max=y+.45, geo_long_min=x-.65, geo_long_max=x+.65)
        else:
            params["state"] = city
    rows = await catalog("stations/search", params)
    if city:
        names = {"москва": ["moscow", "moskva"], "донецк": ["donetsk", "donets'k"]}
        terms = [city, *names.get(normalize(city), [])]
        if center:
            rows = [r for r in rows if r.get("geo_long") is not None and r.get("geo_lat") is not None
                    and abs(r["geo_long"]-x) <= .65 and abs(r["geo_lat"]-y) <= .45]
        extras = await asyncio.gather(*(catalog("stations/search", {k: v for k, v in params.items()
                                      if not k.startswith("geo_")} | {"state": term})
                                      for term in terms), return_exceptions=True)
        for group in extras:
            if isinstance(group, list):
                rows.extend(group)
    result = {}
    for row in rows:
        item = station(row)
        if item and item["name"] and (not geo or item["point"]):
            result[item["id"]] = item
    items = list(result.values())
    if name:
        items.sort(key=lambda i: (normalize(i["name"]) != normalize(name), not i["url"].startswith("https")))
    return items[:350], center
