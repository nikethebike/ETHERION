"""Compare co-registered reflectance mosaics from the public Planetary Computer."""
import asyncio
import base64
import io
import json
import math
import ssl
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode

import aiohttp
import numpy as np
from aiohttp import web
from PIL import Image, ImageDraw

from .orbit_camera_cache import CameraCache

ROOT = "https://planetarycomputer.microsoft.com/api/"
LANDSAT = "landsat-c2-l2"
SENTINEL = "sentinel-2-l2a"
BANDS = {LANDSAT: ["red", "green", "blue", "nir08", "swir16", "qa_pixel"],
         SENTINEL: ["B04", "B03", "B02", "B08", "B11", "SCL"]}
SIZE = 512


def parameters(q):
    lon, lat = float(q["lon"]), float(q["lat"])
    width, clouds, days = int(q["km"]), int(q["clouds"]), int(q["days"])
    first, last = date.fromisoformat(q["before"]), date.fromisoformat(q["after"])
    source = q["source"]
    if not (abs(lat) <= 80 and width in (10, 40, 100, 320) and 0 <= clouds <= 100
            and days in (0, 15, 30) and source in BANDS and
            date(1982 if source == LANDSAT else 2015, 1, 1) <= first < last <= datetime.now(timezone.utc).date()):
        raise ValueError
    dy = width / 222.64
    dx = dy / math.cos(math.radians(lat))
    if not abs(lon) + dx <= 180:
        raise ValueError
    box = tuple(round(v, 6) for v in (lon-dx, lat-dy, lon+dx, lat+dy))
    return box, source, first, last, clouds, days


def select(features, box, target, clouds):
    """Cover new ground first, preferring clear scenes close to the chosen date."""
    west, south, east, north = box
    options = []
    for item in features:
        props = item["properties"]
        cloud = props.get("eo:cloud_cover")
        if cloud is None or not 0 <= cloud <= clouds or not item["id"].isascii():
            continue
        day = date.fromisoformat(props["datetime"][:10])
        shape = item["geometry"]
        polygons = [shape["coordinates"]] if shape["type"] == "Polygon" else shape["coordinates"]
        mask = Image.new("L", (48, 48))
        for rings in polygons:
            points = [((p[0]-west)*48/(east-west), (north-p[1])*48/(north-south)) for p in rings[0]]
            ImageDraw.Draw(mask).polygon(points, fill=1)
        quality = 1 / (1 + cloud/25 + abs((day-target).days)/25)
        if item["id"].startswith("LE07") and day >= date(2003, 5, 31):
            quality *= .25  # Prefer images without scan-line gaps.
        options.append((np.asarray(mask).astype(bool), quality, item))
    remaining = np.ones((48, 48), dtype=bool)
    chosen = []
    while options and remaining.any() and len(chosen) < 16:
        index = max(range(len(options)), key=lambda i: (options[i][0] & remaining).sum()*options[i][1])
        area, _, item = options.pop(index)
        if not (remaining & area).any():
            break
        remaining &= ~area
        chosen.append(item)
    return chosen


async def download(client, path, params, limit):
    async with client.get(ROOT + path + "?" + urlencode(params, doseq=True),
                          allow_redirects=False) as response:
        if response.status != 200:
            raise OSError("archive HTTP " + str(response.status))
        data = bytearray()
        async for part in response.content.iter_chunked(65536):
            data.extend(part)
            if len(data) > limit:
                raise OSError("archive size")
        return data


async def scene(client, source, item, box):
    coords = ",".join(map(str, box))
    data = await download(client, f"data/v1/item/bbox/{coords}/{SIZE}x{SIZE}.npy",
                          {"collection": source, "item": item["id"], "assets": BANDS[source],
                           "dst_crs": "EPSG:4326", "resampling": "nearest"}, 4_000_000)
    if not data.startswith(b"\x93NUMPY"):
        raise ValueError
    raw = np.load(io.BytesIO(data), allow_pickle=False)
    if raw.shape != (7, SIZE, SIZE) or raw.dtype != np.uint16:
        raise ValueError
    qa = raw[5]
    valid = raw[6] > 0
    values = raw[:5].astype(np.float32)
    if source == LANDSAT:
        valid &= (qa & 63) == 0  # fill, dilated cloud, cirrus, cloud, shadow, snow
        values = values * .0000275 - .2
    else:
        valid &= np.isin(qa, [4, 5, 6])
        baseline = float(item["properties"]["s2:processing_baseline"])
        values = (values - (1000 if baseline >= 4 else 0)) / 10000
    return values.clip(0, 1), valid


async def mosaic(client, slots, box, source, target, clouds, start, end):
    params = {"collections": source, "bbox": ",".join(map(str, box)),
              "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z", "limit": 500,
              "fields": "id,geometry,properties.datetime,properties.eo:cloud_cover,properties.s2:processing_baseline"}
    catalog = json.loads(await download(client, "stac/v1/search", params, 12_000_000))
    items = select(catalog["features"], box, target, clouds)
    pixels = np.zeros((5, SIZE, SIZE), dtype=np.float32)
    covered = np.zeros((SIZE, SIZE), dtype=bool)
    used = []

    async def load(item):
        async with slots:
            try:
                return await scene(client, source, item, box)
            except (aiohttp.ClientError, OSError, ValueError, KeyError, TimeoutError):
                return None

    for offset in range(0, len(items), 4):
        batch = items[offset:offset+4]
        results = await asyncio.gather(*(load(i) for i in batch))
        for item, result in zip(batch, results):
            if result is None:
                continue
            values, mask = result
            add = mask & ~covered
            if add.any():
                pixels[:, add] = values[:, add]
                covered |= add
                p = item["properties"]
                used.append({"id": item["id"], "date": p["datetime"][:10],
                             "clouds": round(p["eo:cloud_cover"], 1)})
    if items and not used:
        raise OSError("no readable pixels")
    return pixels, covered, used


def png(rgb):
    stream = io.BytesIO()
    Image.fromarray(rgb).save(stream, "PNG")
    return base64.b64encode(stream.getvalue()).decode("ascii")


def compare(a, b):
    common = a[1] & b[1]
    count = int(common.sum())
    if not count:
        return {"error": "Нет общих видимых участков. Измените даты, облачность или область."}
    images = []
    for values, valid, used in (a, b):
        rgb = (np.sqrt(np.clip(values[:3]/.42, 0, 1))*255).astype(np.uint8).transpose(1, 2, 0).copy()
        rgb[~valid] = [22, 26, 30]
        images.append({"png": png(rgb), "items": used})

    def masks(values):
        red, green, _, nir, swir = values
        water = (green-nir)/(green+nir+1e-6) > .1
        vegetation = (nir-red)/(nir+red+1e-6) > .45
        built = ((swir-nir)/(swir+nir+1e-6) > .1) & ~water & ~vegetation
        return {"water": water, "green": vegetation, "built": built}

    before, after = masks(a[0]), masks(b[0])
    changes = {}
    for key, old in before.items():
        new = after[key]
        overlay = np.zeros((*common.shape, 4), dtype=np.uint8)
        overlay[common & new & ~old] = [64, 230, 215, 200]
        overlay[common & old & ~new] = [255, 139, 77, 200]
        def percent(mask):
            return round(100 * int((common & mask).sum()) / count, 1)
        changes[key] = {"before": percent(old), "after": percent(new), "png": png(overlay)}
    return {"images": images, "coverage": round(100*count/common.size, 1), "changes": changes}


def register_archive(app):
    cache = CameraCache(6)
    slots = asyncio.Semaphore(4)

    async def handler(request):
        try:
            key = parameters(request.query)
        except (ValueError, KeyError, OverflowError):
            raise web.HTTPBadRequest()
        box, source, first, last, clouds, days = key

        async def run():
            import truststore
            context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            connector = aiohttp.TCPConnector(ssl=context)
            delta = timedelta(days=days)
            middle = first + (last-first)//2
            async with aiohttp.ClientSession(connector=connector, timeout=aiohttp.ClientTimeout(total=70)) as client:
                args = client, slots, box, source
                a, b = await asyncio.gather(
                    mosaic(*args, first, clouds, first-delta, min(first+delta, middle)),
                    mosaic(*args, last, clouds, max(last-delta, middle+timedelta(days=1)),
                           min(last+delta, datetime.now(timezone.utc).date())))
                return await asyncio.to_thread(compare, a, b)
        try:
            return web.json_response(await cache.get(key, 1800, run))
        except (aiohttp.ClientError, OSError, ValueError, KeyError, TimeoutError):
            raise web.HTTPBadGateway()

    app.router.add_get("/api/orbit/earth-archive", handler)
    async def cleanup(_):
        await cache.close()
    app.on_cleanup.append(cleanup)
