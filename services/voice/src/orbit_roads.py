"""Road sensor readings and inbound US port reports. No inference from opening hours."""
import asyncio
import json
import ssl
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from aiohttp import web

from .orbit_camera_cache import CameraCache

MADRID = "https://informo.madrid.es/informo/tmadrid/pm.xml"
PORTS = "https://bwt.cbp.gov/api/waittimes"
LOCATIONS = "https://gis.fema.gov/arcgis/rest/services/Partner/BorderPorts_CBP/FeatureServer/0/query?where=1%3D1&outFields=*&outSR=4326&f=geojson"


def read(url):
    import truststore
    context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    req = Request(url, headers={"User-Agent": "ETHERION-Orbit/0.1 (github.com/nikethebike/ETHERION)"})
    with urlopen(req, context=context, timeout=18) as r:
        data = r.read(8_000_001)
        if len(data) > 8_000_000 or r.url.split("?")[0] != url.split("?")[0]:
            raise ValueError("unexpected upstream response")
        return data


def madrid():
    from pyproj import Transformer
    transform = Transformer.from_crs(25830, 4326, always_xy=True)
    data = read(MADRID)
    if b"<!DOCTYPE" in data.upper():
        raise ValueError("unexpected XML")
    root = ET.fromstring(data)
    local = datetime.strptime(root.findtext("fecha_hora"), "%d/%m/%Y %H:%M:%S")
    observed = int(local.replace(tzinfo=ZoneInfo("Europe/Madrid")).timestamp()) * 1000
    rows = []
    for pm in root.findall("pm"):
        if pm.findtext("error") != "N" or pm.findtext("nivelServicio") not in ("0", "1", "2", "3"):
            continue
        try:
            x, y = transform.transform(*(float(pm.findtext(k, "").replace(",", ".")) for k in ("st_x", "st_y")))
        except ValueError:
            continue
        if not (-3.95 <= x <= -3.4 and 40.2 <= y <= 40.7):
            continue
        level = int(pm.findtext("nivelServicio"))
        flow = pm.findtext("intensidad", "")
        rows.append({"id": pm.findtext("idelem"), "point": [round(x, 6), round(y, 6)],
                     "name": pm.findtext("descripcion") or pm.findtext("idelem"),
                     "level": level, "flow": int(flow) if flow.isdecimal() else None})
    if not rows:
        raise ValueError("empty traffic feed")
    rows.sort(key=lambda r: -r["level"])
    return {"rows": rows, "observed": observed, "expires": observed + 30 * 60000}


def locations():
    result = {}
    for feature in json.loads(read(LOCATIONS))["features"]:
        p = feature["properties"]
        x, y = (feature.get("geometry") or {}).get("coordinates", [None, None])[:2]
        if x is not None and y is not None and -141 <= x <= -65 and 24 <= y <= 55:
            key = p["port_number"], p["border"]
            point = [round(x, 6), round(y, 6)]
            result[key] = point if result.get(key, point) == point else None
    return result


def lanes(port, kind):
    lane = (port.get(kind + "_lanes") or {}).get("standard_lanes") or {}
    status = str(lane.get("operational_status")).lower()
    if status == "lanes closed":
        return {"closed": True}
    minutes = str(lane.get("delay_minutes", ""))
    if status == "delay" and minutes.isdecimal() and lane.get("update_time"):
        return {"minutes": int(minutes), "time": lane["update_time"]}
    return None


def ports():
    rows = []
    now = time.time()
    eastern = ZoneInfo("America/New_York")
    pacific = ZoneInfo("America/Los_Angeles")
    for p in json.loads(read(PORTS)):
        if p.get("port_status") not in ("Open", "Closed") or p.get("border") not in ("Canadian Border", "Mexican Border"):
            continue
        try:
            report = datetime.strptime(p["date"] + " " + p["time"], "%m/%d/%Y %H:%M:%S")
        except (ValueError, KeyError, TypeError):
            continue
        # CBP publishes wall times local to each port without a zone field.
        # Reject dates outside the reporting window across the contiguous US.
        if (report.replace(tzinfo=eastern).timestamp() > now + 300 or
                report.replace(tzinfo=pacific).timestamp() < now - 5400):
            continue
        rows.append({"id": p["port_number"], "name": " · ".join(filter(None, (p["port_name"], p.get("crossing_name")))),
                     "border": p["border"], "open": p["port_status"] == "Open",
                     "report": report.strftime("%d.%m.%Y %H:%M"), "hours": p.get("hours"),
                     "cars": lanes(p, "passenger_vehicle"), "trucks": lanes(p, "commercial_vehicle")})
    if not rows:
        raise ValueError("no explicit port statuses")
    return {"rows": rows, "fetched": int(now * 1000), "expires": int((now + 600) * 1000)}


def register_roads(app):
    cache = CameraCache(3)
    async def close(_):
        await cache.close()

    async def handler(request):
        try:
            if request.match_info["kind"] == "traffic":
                result = await cache.get("madrid", 240, lambda: asyncio.to_thread(madrid))
                if not -120000 <= time.time()*1000-result["observed"] < 1800000:
                    raise web.HTTPServiceUnavailable()
                return web.json_response(result)
            data, geo = await asyncio.gather(
                cache.get("ports", 300, lambda: asyncio.to_thread(ports)),
                cache.get("geo", 86400, lambda: asyncio.to_thread(locations)), return_exceptions=True)
            if isinstance(data, BaseException):
                raise data
            if not isinstance(geo, dict):
                geo = {}
            rows = [{**p, "point": geo.get((p["id"], p["border"]))} for p in data["rows"]]
            return web.json_response({**data, "rows": rows})
        except (OSError, ValueError, TypeError, KeyError, ImportError, ET.ParseError) as exc:
            raise web.HTTPBadGateway() from exc

    app.on_cleanup.append(close)
    app.router.add_get("/api/orbit/roads/{kind:traffic|borders}", handler)
