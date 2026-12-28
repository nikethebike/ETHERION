"""Orbit camera routes. Only presets from the public station catalogue are accepted."""
import asyncio
import time
from aiohttp import ClientError, web
from .camera_providers.fintraffic import Fintraffic, SOURCE
from .camera_providers.international import International, SOURCES, stream_url


def register_cameras(app):
    international = International()
    app.on_cleanup.append(international.close)
    provider = Fintraffic()
    app.on_cleanup.append(provider.close)
    prefix = "/api/orbit/cameras"
    health = {}

    async def handle(request):
        code = request.match_info.get("id", "")
        action = request.match_info.get("action", "")
        if code == "providers":
            return web.json_response({"rows": [SOURCE, *SOURCES.values()]})
        if code == "health":
            return web.json_response({"checked": len(health), "presets": health})
        preset = ""
        try:
            name = ({"NO-": "vegvesen", "GB-": "tfl"}.get(code[:3], "fintraffic")
                    if code else request.query.get("provider", "fintraffic"))
            if name not in SOURCES and name != "fintraffic":
                raise web.HTTPNotFound()
            source = SOURCES.get(name, SOURCE)
            foreign = name in SOURCES
            catalog = await international.stations(name) if foreign else await provider.stations()
            if not code:
                return web.json_response({"rows": list(catalog.values()), "source": source})
            station = catalog.get(code if foreign else code[:6])
            if not station or (code != station["id"] and code not in station["views"]):
                raise web.HTTPNotFound()
            preset = code if len(code) > 6 else station["views"][0]
            if foreign:
                if not action:
                    return web.json_response({**station, "labels": {code: station["name"]}, "source": source})
                if action == "stream" and station["type"] == "hls":
                    return web.json_response({"type": "hls", "id": code, "url": stream_url(code)})
                if action in ("history", "weather") or "at" in request.query:
                    raise web.HTTPNotFound()
            if not action:
                return web.json_response({**station, **await provider.details(station["id"]), "source": SOURCE})
            if action == "stream":
                return web.json_response({"type": "snapshot", "id": preset, "url": f"{prefix}/{preset}/frame"})
            if action == "history":
                return web.json_response({"times": sorted(await provider.history(preset))})
            if action == "weather":
                return web.json_response({"values": await provider.temperatures(station["id"])})
            if action != "frame":
                raise web.HTTPNotFound()
            value = request.query.get("at")
            now = int(time.time()*1000)
            if value is not None and (not value.isascii() or not value.isdigit() or len(value) != 13
                                      or not now-86400000 <= int(value) <= now):
                raise web.HTTPBadRequest()
            archived = value is not None
            if foreign:
                body, stamp = await international.frame(code)
            else:
                body, stamp = await provider.frame(preset, int(value) if archived else None,
                                                   request.query.get("thumbnail") == "1")
            status = "archive" if archived else "unknown" if not stamp else "stale" if now-stamp>1800000 else "snapshot"
            if not archived:
                health[preset] = {"checked": now, "status": status, "captured": stamp}
            return web.Response(body=body, content_type="image/jpeg", headers={
                "X-Camera-Preset": preset, "X-Camera-Source": source["id"],
                "X-Camera-State": status, "X-Camera-Time": str(stamp or ""),
                "X-Content-Type-Options": "nosniff"})
        except LookupError as exc:
            if action == "frame" and type(exc) is LookupError:
                raise web.HTTPNotFound() from exc
            raise web.HTTPBadGateway() from exc
        except (ValueError, ClientError, asyncio.TimeoutError, TypeError, AttributeError) as exc:
            if preset and action == "frame" and "at" not in request.query:
                health[preset] = {"checked": int(time.time()*1000), "status": "unavailable"}
            raise web.HTTPBadGateway() from exc

    app.router.add_get(prefix, handle)
    app.router.add_get(prefix + "/{id}", handle)
    app.router.add_get(prefix + "/{id}/{action}", handle)
