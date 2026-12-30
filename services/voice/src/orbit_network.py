"""Public connectivity indicators. All upstream URLs are fixed, including for DNS lookups."""
import asyncio
import html
import io
import ipaddress
import json
import os
import re
import ssl
import time
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

import aiohttp
from aiohttp import web

from .orbit_camera_cache import CameraCache

CENTERS = json.loads(Path(__file__).with_name("country_centers.json").read_text())
GDELT = "https://data.gdeltproject.org/gdeltv2/"
RIPE = "https://stat.ripe.net/data/"
IODA = "https://api.ioda.inetintel.cc.gatech.edu/v2/outages/events"
RADAR = "https://api.cloudflare.com/client/v4/radar/annotations/outages/locations"
ERRORS = (ValueError, KeyError, TypeError, IndexError, OSError, TimeoutError, aiohttp.ClientError, zipfile.BadZipFile)


async def fetch(session, url, params=None, *, raw=False, headers=None, limit=5_000_000):
    async with session.get(url, params=params, headers=headers, allow_redirects=False) as response:
        if response.status != 200:
            raise ValueError("upstream")
        data = bytearray()
        async for part in response.content.iter_chunked(65536):
            data.extend(part)
            if len(data) > limit:
                raise ValueError("size")
        return bytes(data) if raw else json.loads(data)


def gdelt_lines(blob, limit):
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        file, = archive.infolist()
        if file.file_size > limit:
            raise ValueError("size")
        with archive.open(file) as stream:
            for line in stream:
                yield line.rstrip(b"\r\n").split(b"\t")


def news(blob, gkg):
    # Join only the matching batch. Never fetch publisher URLs from the feed.
    titles = {}
    for fields in gdelt_lines(gkg, 96_000_000):
        if len(fields) < 27:
            continue
        match = re.search(rb"<PAGE_TITLE>(.*?)</PAGE_TITLE>", fields[26])
        if not match:
            continue
        title = " ".join(html.unescape(match[1].decode("utf8", "replace")).split())
        if title and not re.match(r"(?i)^(?:https?://|www\.)", title):
            titles[fields[4]] = title[:500]
    points = {}
    seen = set()
    for raw in gdelt_lines(blob, 16_000_000):
        if len(raw) != 61 or raw[51] == b"0" or raw[60] not in titles:
            continue
        title = titles[raw[60]]
        fields = [value.decode("utf8", "replace") for value in raw]
        if not fields[52]:
            continue
        name, stamp, link = fields[52], fields[59], fields[60]
        # Events 2.0 ActionGeo_Lat / Long are columns 57 and 58 (one-based).
        lat, lon = fields[56:58]
        try:
            x, y = float(lon), float(lat)
            url = urlsplit(link)
            if not (-180 <= x <= 180 and -90 <= y <= 90 and url.scheme in ("https", "http")
                    and url.hostname and not url.username and "\\" not in link and len(link) <= 1800):
                continue
        except ValueError:
            continue
        if (x, y, title) in seen:
            continue
        seen.add((x, y, title))
        row = points.setdefault((x, y), dict(name=name[:120], count=0, stamp=stamp, links=[]))
        row["count"] += 1
        if len(row["links"]) < 3:
            row["links"].append(dict(url=link, title=title, publisher=url.hostname))
    ordered = sorted(points.items(), key=lambda p: -p[1]["count"])[:100]
    return dict(type="FeatureCollection", features=[
        dict(type="Feature", geometry=dict(type="Point", coordinates=point), properties=row)
        for point, row in ordered])


async def routing(session, item):
    asn = item["location"].split("/")[-1]
    if not asn.isdigit():
        return None

    async def lookup(kind):
        try:
            return (await fetch(session, RIPE+kind+"/data.json", {"resource": "AS"+asn}))["data"]
        except ERRORS:
            return {}

    rir, ris = await asyncio.gather(lookup("rir-stats-country"), lookup("routing-status"))
    cc = next((r["location"] for r in rir.get("located_resources", []) if r.get("location") in CENTERS), None)
    if not cc:
        return None
    return dict(country=cc, point=CENTERS[cc], name=item["location_name"], start=item["start"],
                duration=item["duration"], source="IODA · BGP", visibility=ris.get("visibility"),
                snapshot=ris.get("query_time"), url="https://stat.ripe.net/AS"+asn)


async def gdelt_archive(session, url, limit):
    # A newly announced archive can be temporarily unavailable.
    for attempt in range(2):
        try:
            return await fetch(session, url, raw=True, limit=limit)
        except (aiohttp.ClientError, TimeoutError, ValueError) as exc:
            if attempt or (isinstance(exc, ValueError) and str(exc) != "upstream"):
                raise
            await asyncio.sleep(1)


async def feed(session, layer):
    now = int(time.time())
    if layer == "cables":
        return await fetch(session, "https://www.submarinecablemap.com/api/v3/cable/cable-geo.json")
    if layer == "regional":
        from .orbit_regional_news import regional
        return await regional(session, fetch)
    if layer == "news":
        manifest = await fetch(session, GDELT+"lastupdate.txt", raw=True)
        batch = re.search(rb"/(\d{14})\.export\.CSV\.zip\b", manifest)
        if not batch:
            raise ValueError("missing GDELT batch")
        root = GDELT+batch[1].decode()
        events, gkg = await asyncio.gather(
            gdelt_archive(session, root+".export.CSV.zip", 5_000_000),
            gdelt_archive(session, root+".gkg.csv.zip", 24_000_000))
        return await asyncio.to_thread(news, events, gkg)
    if layer == "radar":
        token = os.getenv("ETHERION_CLOUDFLARE_RADAR_TOKEN")
        if not token:
            raise web.HTTPServiceUnavailable(text="Нужен ETHERION_CLOUDFLARE_RADAR_TOKEN")
        data = await fetch(session, RADAR, {"dateRange": "1d", "limit": 100},
                           headers={"Authorization": "Bearer "+token})
        rows = data["result"]["annotations"]
        return [dict(point=CENTERS[r["clientCountryAlpha2"]], country=r["clientCountryAlpha2"],
                     count=int(r["value"]), source="Cloudflare Radar",
                     url="https://radar.cloudflare.com/outage-center")
                for r in rows if r["clientCountryAlpha2"] in CENTERS]
    bgp = layer == "bgp"
    params = dict(entityType="asn" if bgp else "country", limit=500, extendWindow=0, until=now)
    params["from"] = now-(3600 if bgp else 86400)
    if bgp:
        params["datasource"] = "bgp"
    rows = (await fetch(session, IODA, params))["data"]
    rows = sorted(rows, key=lambda row: -row["start"])
    if bgp:
        selected = {}
        for row in rows:
            selected.setdefault(row["location"], row)
        results = await asyncio.gather(*(routing(session, r) for r in list(selected.values())[:10]))
        if rows and not any(results):
            raise ValueError("No RIPE locations")
        return [row for row in results if row]
    return [dict(country=cc, point=CENTERS[cc], start=r["start"], duration=r["duration"],
                 source="IODA · "+r["datasource"], url="https://ioda.inetintel.cc.gatech.edu/country/"+cc)
            for r in rows if (cc := r["location"].split("/")[-1]) in CENTERS][:120]


def resource(text):
    try:
        addr = ipaddress.ip_address(text)
    except ValueError:
        domain = text.rstrip(".").encode("idna").decode().lower()
        if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", domain):
            raise web.HTTPBadRequest()
        if domain.endswith((".local", ".internal", ".localhost", ".lan", ".home", ".test")):
            raise web.HTTPBadRequest()
        return domain, True
    if not addr.is_global or addr.is_multicast or "%" in text:
        raise web.HTTPBadRequest()
    return str(addr), False


async def network(session, key):
    value, domain = key
    if domain:
        for record in ("A", "AAAA"):
            dns = await fetch(session, "https://dns.google/resolve", dict(name=value, type=record))
            ip = next((r["data"] for r in dns.get("Answer", []) if r["type"] in (1, 28)), None)
            if ip:
                value, is_domain = resource(ip)
                if is_domain:
                    raise ValueError()
                break
        else:
            raise web.HTTPNotFound()
    async def ripe(endpoint):
        try:
            return (await fetch(session, RIPE+endpoint+"/data.json", dict(resource=value)))["data"]
        except ERRORS:
            return {}

    row, registry = await asyncio.gather(ripe("network-info"), ripe("rir-stats-country"))
    countries = {r.get("location") for r in registry.get("located_resources", [])}
    country = countries.pop() if len(countries) == 1 else None
    if not row and not registry:
        raise web.HTTPBadGateway()
    return dict(ip=value, prefix=row.get("prefix"), asns=row.get("asns") or [],
                country=country, point=CENTERS.get(country))


def register_network(app):
    cache = CameraCache(48)

    async def handler(request):
        layer = request.match_info["layer"]
        if layer not in ("news", "regional", "bgp", "ioda", "radar", "cables", "network"):
            raise web.HTTPNotFound()
        key = resource(request.query.get("q", "").strip()[:255]) if layer == "network" else layer

        async def load():
            import truststore
            connector = aiohttp.TCPConnector(ssl=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT), limit=16 if layer == "regional" else 4)
            async with aiohttp.ClientSession(connector=connector, timeout=aiohttp.ClientTimeout(total=40 if layer in ("news", "regional") else 18)) as session:
                data = await network(session, key) if layer == "network" else await feed(session, layer)
                return dict(data=data, fetched=int(time.time()))

        try:
            return web.json_response(await cache.get(key, 86400 if layer == "cables" else 900 if layer == "regional" else 300, load))
        except ERRORS:
            raise web.HTTPBadGateway(text="Источник временно недоступен") from None

    async def cleanup(_):
        await cache.close()

    app.on_cleanup.append(cleanup)
    app.router.add_get("/api/orbit/connectivity/{layer}", handler)
