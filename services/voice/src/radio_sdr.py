"""Receive-only KiwiSDR audio for explicitly selected public receivers."""
import asyncio
import json
import math
import re
import socket
import time

import aiohttp
from aiohttp import web
from yarl import URL

from .orbit_camera_cache import CameraCache
from .radio_browser import AGENT, tls
from .radio_stream import PublicResolver, check_url

DIRECTORY = "https://cdn.aethersdr.com/kiwi.json"
ERRORS = (aiohttp.ClientError, OSError, TimeoutError, ValueError, KeyError, TypeError)


def receivers(data):
    if data["schema"] != 1:
        raise ValueError("directory version")
    result = {}
    for row in data["receivers"][:2500]:
        try:
            if (row["status"] != "active" or row["offline"] or row.get("flagged")
                    or not 1 <= row["ext_api"] <= 100 or row["freq_offset"] != 0
                    or row.get("ant_connected") is False):
                continue
            url = URL(row["url"])
            check_url(url)
            if url.path != "/" or url.query_string or url.fragment:
                continue
            lat, lon = row["gps"]
            low, high = row["bands"]
            low, high = max(150, math.ceil(low/1000)), min(30000, math.floor(high/1000))
            if not (-90 <= lat <= 90 and -180 <= lon <= 180 and low < high):
                continue
            if not re.fullmatch("[a-zA-Z0-9-]{1,48}", row["id"]):
                continue
            key = "kiwi-"+row["id"]
            result[key] = (url, dict(id=key, name=row["name"][:110], point=[lon, lat],
                                     country=row.get("loc") or "", code="", region="", codec="KiwiSDR",
                                     bitrate=0, language="", tags=row.get("antenna") or "SDR",
                                     checked="", sdr=dict(low=low, high=high, users=row["users"],
                                                          capacity=row["users_max"])))
        except (ValueError, KeyError, TypeError, OverflowError):
            continue
    if not result:
        raise ValueError("empty directory")
    return result


async def directory():
    async with aiohttp.ClientSession(headers={"User-Agent": AGENT}, timeout=aiohttp.ClientTimeout(total=18)) as client:
        async with client.get(DIRECTORY, ssl=tls(), allow_redirects=False) as response:
            if response.status != 200:
                raise ValueError("directory unavailable")
            data = bytearray()
            async for chunk in response.content.iter_chunked(65536):
                data.extend(chunk)
                if len(data) > 4000000:
                    raise ValueError("directory size")
            return receivers(json.loads(data))


async def check_redirect(_, context, params):
    # Kiwi's public reverse proxy moves its WebSocket to the same host on 8073.
    url = params.url
    if (url.port != 80 or not url.host.endswith(".proxy.kiwisdr.com")
            or params.response.headers.get("Location") != str(url.with_port(8073))):
        raise ValueError("unexpected redirect")


async def samples(url, frequency):
    check_url(url)
    trace = aiohttp.TraceConfig()
    trace.on_request_redirect.append(check_redirect)
    conn = aiohttp.TCPConnector(resolver=PublicResolver(), family=socket.AF_INET, ssl=tls())
    timeout = aiohttp.ClientTimeout(total=None, connect=9, sock_read=12)
    path = url.with_path(f"/{int(time.time()*1000)}/SND")
    async with aiohttp.ClientSession(connector=conn, headers={"User-Agent": AGENT}, timeout=timeout,
                                     trace_configs=[trace], cookie_jar=aiohttp.DummyCookieJar()) as client:
        async with client.ws_connect(path, max_msg_size=524288) as ws:
            await ws.send_str("SET auth t=kiwi p=")
            tick = last = time.monotonic()
            rate = 0
            while True:
                message = await ws.receive(timeout=9)
                if message.type != aiohttp.WSMsgType.BINARY:
                    raise OSError("receiver closed")
                packet = message.data
                now = time.monotonic()
                if now-last > 12:
                    raise TimeoutError
                if now-tick > 4:
                    await ws.send_str("SET keepalive")
                    tick = now
                if packet.startswith(b"MSG"):
                    fields = dict(pair.split("=", 1) for pair in packet[3:].decode("ascii", "ignore").split() if "=" in pair)
                    if fields.get("badp", "0") != "0" or {"redirect", "too_busy", "down", "inactivity_timeout"} & fields.keys():
                        raise OSError("unavailable")
                    if "audio_rate" in fields:
                        await ws.send_str(f"SET AR OK in={int(fields['audio_rate'])} out=44100")
                    if "sample_rate" in fields and not rate:
                        rate = round(float(fields["sample_rate"]))
                        if not 8000 <= rate <= 24000:
                            raise ValueError("audio rate")
                        for cmd in ("ident_user=ETHERION", "squelch=0 max=0", "genattn=0", "gen=0 mix=-1",
                                    "compression=0", "agc=1 hang=0 thresh=-100 slope=6 decay=1000 manGain=50",
                                    f"mod=am low_cut=-4000 high_cut=4000 freq={frequency:.3f}"):
                            await ws.send_str("SET "+cmd)
                elif rate and packet.startswith(b"SND") and len(packet) > 10 and not packet[3] & 0x10:
                    pcm = packet[10:]
                    if len(pcm) % 2:
                        raise ValueError("pcm length")
                    if packet[3] & 0x80:
                        swapped = bytearray(len(pcm))
                        swapped[::2], swapped[1::2] = pcm[1::2], pcm[::2]
                        pcm = bytes(swapped)
                    last = now
                    yield rate, pcm


def register_sdr(app):
    cache = CameraCache(1)

    async def serve(request):
        try:
            stations = await cache.get("kiwi", 1800, directory)
            if request.method == "GET":
                return web.json_response([station for _, station in stations.values()])
            url, station = stations[request.match_info["uid"]]
            freq = int(request.query.get("khz", "0"))
            if not station["sdr"]["low"] <= freq <= station["sdr"]["high"]:
                raise web.HTTPBadRequest()
        except ERRORS:
            raise web.HTTPServiceUnavailable() from None
        response = web.StreamResponse(headers={"Content-Type": "audio/L16", "Cache-Control": "no-store"})
        stream = samples(url, freq)
        try:
            async with asyncio.timeout(3600):
                async for rate, pcm in stream:
                    if not response.prepared:
                        response.headers["Content-Type"] = f"audio/L16;rate={rate};channels=1"
                        await response.prepare(request)
                    await response.write(pcm)
        except ERRORS:
            if not response.prepared:
                raise web.HTTPBadGateway() from None
        finally:
            await stream.aclose()
        return response

    async def cleanup(_):
        await cache.close()

    app.router.add_get("/api/radio/sdr", serve, allow_head=False)
    app.router.add_post("/api/radio/sdr/{uid}", serve)
    app.on_cleanup.append(cleanup)
