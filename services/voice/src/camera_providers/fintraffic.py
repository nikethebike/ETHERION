"""Fintraffic / Digitraffic. No client-supplied media URLs or redirects."""
import re
import time
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlencode, urlsplit

from .base import CameraProvider

BASE = "https://tie.digitraffic.fi/api/weathercam/v1/stations"
IMAGES = "https://weathercam.digitraffic.fi/"
SOURCE = {"id": "fintraffic", "name": "Fintraffic / Digitraffic", "type": "snapshot",
          "url": "https://www.digitraffic.fi/en/road-traffic/#weather-cameras",
          "license": "https://creativecommons.org/licenses/by/4.0/", "historyHours": 24}
OK = {None, "OK", "OK_FAULT_DOUBT_CANCELLED", "REPAIR_MAINTENANCE_DONE"}


def millis(value):
    return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp() * 1000)


def utc(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Fintraffic(CameraProvider):
    headers = {**CameraProvider.headers, "Digitraffic-User": "ETHERION/0.1"}

    async def stations(self):
        async def load():
            features = (await self.fetch(BASE))["features"]
            result = {}
            for f in features:
                p, point, code = f["properties"], f["geometry"]["coordinates"][:2], f["id"]
                if not re.fullmatch(r"C\d{5}", code) or p.get("collectionStatus") != "GATHERING":
                    continue
                views = [v["id"] for v in p["presets"] if v.get("inCollection")
                         and re.fullmatch(code+r"\d{2}", v["id"])]
                if not views or len(point) != 2 or not (18 <= point[0] <= 33 and 59 <= point[1] <= 71):
                    continue
                result[code] = {"id": code, "name": p["name"].replace("_", " · "), "point": point,
                                "views": views, "fault": p.get("state") not in OK,
                                "provider": SOURCE["id"], "type": "snapshot"}
            return result
        return await self.catalog.get("stations", 1800, load)

    async def details(self, code):
        async def load():
            p = (await self.fetch(BASE + "/" + code))["properties"]
            return {"labels": {v["id"]: v.get("presentationName") or v["id"]
                               for v in p["presets"] if v.get("inCollection")},
                    "meteo": p.get("nearestWeatherStationId"), "interval": p.get("collectionInterval")}
        return await self.meta.get(code, 1800, load)

    async def history(self, preset):
        async def load():
            data = await self.fetch(BASE + "/" + preset + "/history")
            frames = {}
            for view in data["presets"]:
                if view["id"] != preset:
                    continue
                for item in view["history"]:
                    url = urlsplit(item["imageUrl"])
                    version = parse_qs(url.query).get("versionId", [""])[0]
                    if url.path == "/" + preset + ".jpg" and re.fullmatch(r"[a-zA-Z0-9._~-]{1,256}", version):
                        frames[millis(item["lastModified"])] = version
            return frames
        return await self.meta.get(("archive", preset), 180, load)

    async def frame(self, preset, at=None, thumb=False):
        suffix = "?thumbnail=true" if thumb else ""
        stamp = None
        if at is not None:
            versions = await self.history(preset)
            stamp = max((t for t in versions if 0 <= at - t <= 1800000), default=None)
            if stamp is None:
                raise LookupError("no image at this time")
            suffix = "?" + urlencode({"versionId": versions[stamp]})

        async def load():
            data, modified = await self.fetch(IMAGES + preset + ".jpg" + suffix, True)
            if stamp is None and not modified:
                async def timestamps():
                    raw = await self.fetch(BASE + "/data")
                    return {v["id"]: millis(v["measuredTime"]) for s in raw["stations"]
                            for v in s["presets"] if v.get("measuredTime")}
                times = await self.catalog.get("times", 120, timestamps)
                modified = times.get(preset)
            return data, stamp or modified
        return await self.frames.get((preset, suffix), 1800 if stamp else 120, load)

    async def temperatures(self, code):
        station = (await self.details(code))["meteo"]
        if not isinstance(station, int):
            return []
        async def load():
            now = time.time()
            query = urlencode({"sensorId": 1, "from": utc(now - 86280), "to": utc(now)})
            data = await self.fetch(f"https://tie.digitraffic.fi/api/weather/v1/stations/{station}/data/history?{query}")
            return [[millis(v["measuredTime"]), v["value"]] for v in data["values"]
                    if v.get("id") == 1 and isinstance(v.get("value"), (float, int))]
        return await self.meta.get(("temperature", station), 300, load)
