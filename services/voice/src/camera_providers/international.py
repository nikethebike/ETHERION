"""Only agency-published cameras. Never relay arbitrary user or feed URLs."""
import re

from .base import CameraProvider

NORWAY = ("https://ogckart-sn1.atlas.vegvesen.no/ogc/features/v1/collections/"
          "datex_3_1:CctvSimple/items?f=application/geo%2Bjson&limit=5000")
LONDON = "https://api.tfl.gov.uk/Place/Type/JamCam/"
SOURCES = {
    "vegvesen": {"id": "vegvesen", "name": "Statens vegvesen", "type": "snapshot+hls",
                 "url": "https://dataut.vegvesen.no/dataset/webkamera", "historyHours": 0},
    "tfl": {"id": "tfl", "name": "Powered by TfL Open Data", "type": "snapshot",
            "url": "https://tfl.gov.uk/corporate/terms-and-conditions/transport-data-service", "historyHours": 0},
}
BEARINGS = {"north": 0, "northeast": 45, "east": 90, "southeast": 135,
            "south": 180, "southwest": 225, "west": 270, "northwest": 315}


def stream_url(code):
    return f"https://kamera.vegvesen.no/public/{code[3:]}/manifest.m3u8"


def row(code, provider, name, point, heading=None, hls=False):
    return {"id": code, "name": name, "point": point, "views": [code], "heading": heading,
            "provider": provider, "type": "hls" if hls else "snapshot", "fault": False}


class International(CameraProvider):
    async def stations(self, provider):
        loader = self.norway if provider == "vegvesen" else self.london
        return await self.catalog.get(provider, 900, loader)

    async def norway(self):
        stations = {}
        for f in (await self.fetch(NORWAY))["features"]:
            p = f["properties"]
            key = p.get("cameraId", "")
            if not re.fullmatch(r"[0-9]{1,14}_[0-9]{1,3}", key) or not f.get("geometry"):
                continue
            if p.get("status.stillImageAvailability") != "videoOrImagesAvailable":
                continue
            lon, lat = f["geometry"]["coordinates"][:2]
            if not (3 <= lon <= 32 and 57 <= lat <= 72):
                continue
            code = "NO-" + key
            name = " · ".join(filter(None, (p.get("roadNumber"), p.get("description"),
                                             p.get("orientationDescription"))))
            hls = p.get("videoUrl") == stream_url(code) and p.get("videoEncodingStandard") == "hls"
            stations[code] = row(code, "vegvesen", name or key, [lon, lat], hls=hls)
        return stations

    async def london(self):
        stations = {}
        for item in await self.fetch(LONDON):
            key = item["id"].removeprefix("JamCams_")
            data = {a["key"]: a.get("value") for a in item["additionalProperties"]}
            if not re.fullmatch(r"[0-9]{5}\.[0-9]{5}", key) or data.get("available") != "true":
                continue
            lon, lat = item["lon"], item["lat"]
            if not (-1 <= lon <= 1 and 51 <= lat <= 52):
                continue
            code = "GB-" + key
            angle = BEARINGS.get(re.sub("[^a-z]", "", (data.get("view") or "").lower()))
            stations[code] = row(code, "tfl", "London · " + item["commonName"], [lon, lat], angle)
        return stations

    async def frame(self, code):
        url = ("https://kamera.atlas.vegvesen.no/api/images/" + code[3:] if code.startswith("NO-")
               else "https://s3-eu-west-1.amazonaws.com/jamcams.tfl.gov.uk/" + code[3:] + ".jpg")
        return await self.frames.get(code, 90, lambda: self.fetch(url, True))
