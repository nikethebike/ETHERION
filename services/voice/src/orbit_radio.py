"""Internet radio for the local HNDS client."""
import asyncio
import io
import os
import re
import secrets
import time
from collections import OrderedDict

import aiohttp
from aiohttp import web
from PIL import Image

from .orbit_camera_cache import CameraCache
from .radio_browser import search, tls
from .radio_library import library
from .radio_sdr import register_sdr
from .radio_stream import chunks, upstream

FAILURES = (aiohttp.ClientError, OSError, TimeoutError, ValueError, KeyError, asyncio.IncompleteReadError)


def public(item):
    return {k: v for k, v in item.items() if k not in ("url", "logo")}


def thumbnail(data):
    with Image.open(io.BytesIO(data), formats=["PNG", "JPEG", "WEBP", "GIF", "ICO"]) as image:
        if image.width * image.height > 4_000_000:
            raise ValueError
        image.thumbnail((128, 128))
        buf = io.BytesIO()
        image.convert("RGBA").save(buf, "PNG")
        return buf.getvalue()


def register_radio(app, path):
    known = OrderedDict()
    sessions = OrderedDict()
    cache = CameraCache(16)
    lock = asyncio.Lock()
    music_key = os.getenv("ETHERION_AUDD_TOKEN", "").strip()

    async def recognition(request):
        if request.method == "GET":
            return web.json_response({"configured": bool(music_key)})
        if not music_key or request.headers.get("X-Radio-Consent") != "AudD":
            raise web.HTTPForbidden()
        clip = await request.read()
        if not 1024 <= len(clip) <= 600000 or not clip.startswith(b"\x1a\x45\xdf\xa3"):
            raise web.HTTPBadRequest()
        form = aiohttp.FormData()
        form.add_field("api_token", music_key)
        form.add_field("file", clip, filename="clip.webm", content_type="audio/webm")
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=18)) as client:
                async with client.post("https://api.audd.io/", data=form, ssl=tls(), allow_redirects=False) as response:
                    result = await response.json()
                    if result.get("status") != "success":
                        raise web.HTTPBadGateway()
                    song = result.get("result") or {}
                    return web.json_response({"title": " — ".join(filter(None, (song.get("artist"), song.get("title"))))})
        except FAILURES:
            raise web.HTTPBadGateway()

    def remember(item):
        known[item["id"]] = item
        known.move_to_end(item["id"])
        if len(known) > 5000:
            known.popitem(last=False)
        return public(item)

    def get(request):
        item = known.get(request.match_info["uid"])
        if not item:
            raise web.HTTPNotFound()
        return item

    async def find(request):
        args = tuple(request.query.get(k, "").strip() for k in ("name", "country", "genre", "city"))
        if any(len(x) > 90 for x in args) or not re.fullmatch("([A-Z]{2})?", args[1]):
            raise web.HTTPBadRequest()
        key = (*args, request.query.get("geo") == "1")
        try:
            items, center = await cache.get(key, 300, lambda: search(*key))
        except FAILURES:
            raise web.HTTPBadGateway()
        return web.json_response({"items": [remember(i) for i in items], "center": center})

    async def saved(request):
        action = request.match_info.get("action", "")
        item = get(request) if action in ("add", "remove", "played") else None
        async with lock:
            rows = await asyncio.to_thread(library, path, action, item)
        return web.json_response([dict(remember(i), favorite=f, played=t) for i, f, t in rows])

    async def prepare(request):
        item = get(request)
        token = secrets.token_urlsafe(24)
        sessions[token] = dict(item=item, title="", expires=time.monotonic()+60)
        if len(sessions) > 32:
            sessions.popitem(last=False)
        return web.json_response({"token": token, "logo": bool(item["logo"])})

    async def live(request):
        state = sessions.get(request.match_info["token"])
        if not state or state["expires"] < time.monotonic():
            raise web.HTTPNotFound()
        state["expires"] = 0
        out = web.StreamResponse(headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})
        try:
            async with upstream(state["item"]["url"]) as response:
                mime = response.content_type
                if mime not in ("audio/mpeg", "audio/mp3", "audio/aac", "audio/aacp", "audio/ogg",
                                "application/ogg", "audio/flac", "audio/x-mpeg", "audio/webm"):
                    raise ValueError
                out.content_type = {"audio/aacp": "audio/aac", "audio/mp3": "audio/mpeg"}.get(mime, mime)
                await out.prepare(request)
                async for block in chunks(response, state):
                    await out.write(block)
        except FAILURES:
            if not out.prepared:
                raise web.HTTPBadGateway()
        return out

    async def metadata(request):
        return web.json_response({"title": sessions.get(request.match_info["token"], {}).get("title", "")})

    async def logo(request):
        item = get(request)
        try:
            async with upstream(item["logo"], False) as response:
                data = bytearray()
                async for block in response.content.iter_chunked(16384):
                    data.extend(block)
                    if len(data) > 800000:
                        raise ValueError
                return web.Response(body=await asyncio.to_thread(thumbnail, data), content_type="image/png")
        except (*FAILURES, Image.DecompressionBombError):
            raise web.HTTPNotFound()

    register_sdr(app)
    app.router.add_get("/api/radio/search", find)
    app.router.add_get("/api/radio/recognition", recognition)
    app.router.add_post("/api/radio/recognition", recognition)
    app.router.add_get("/api/radio/library", saved)
    app.router.add_post("/api/radio/{action:clear}", saved)
    app.router.add_post("/api/radio/{action:add|remove|played}/{uid}", saved)
    app.router.add_post("/api/radio/prepare/{uid}", prepare)
    app.router.add_get("/api/radio/metadata/{token}", metadata)
    app.router.add_get("/api/radio/logo/{uid}", logo)
    app.router.add_get("/radio/live/{token}", live, allow_head=False)

    async def cleanup(_):
        await cache.close()
    app.on_cleanup.append(cleanup)
