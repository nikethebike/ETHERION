import io
import unittest
from importlib.util import find_spec
from unittest.mock import AsyncMock, patch


@unittest.skipUnless(find_spec("aiohttp"), "Optional web dependencies")
class WeatherTests(unittest.IsolatedAsyncioTestCase):
    @unittest.skipUnless(find_spec("h5py"), "Optional GLM decoder")
    def test_quality_filter(self):
        import h5py
        from services.voice.src.orbit_weather import flashes
        buffer = io.BytesIO()
        with h5py.File(buffer, "w") as data:
            data["flash_lon"] = [-74, -80, 320]
            data["flash_lat"] = [20, 15, 44]
            data["flash_quality_flag"] = [0, 1, 0]
        self.assertEqual(flashes(buffer.getvalue()), [[-74, 20]])

    async def test_old_lightning_is_not_live(self):
        from services.voice.src import orbit_weather as w
        now = 1767229200  # 2026-01-01 01:00 UTC
        key = b"GLM-L2-LCFA/2026/001/00/OR_GLM-L2-LCFA_G19_s20260010001000_e1_c1.nc"
        listing = b"<List><Key>" + key + b"</Key></List>"
        with patch.object(w, "download", AsyncMock(return_value=listing)):
            with self.assertRaises(ValueError):
                await w.lightning(None, 19, now)

    async def test_perimeters_keep_holes_and_multipart_boundaries(self):
        from services.voice.src import orbit_weather as w
        import json
        ring = [[-100, 40], [-100, 41], [-99, 41], [-100, 40]]
        features = [dict(geometry=dict(type=kind, coordinates=coords), properties=dict(
            poly_IncidentName="Test", poly_GISAcres=30, poly_DateCurrent=100, attr_FireOutDateTime=None))
            for kind, coords in [("Polygon", [ring, ring]), ("MultiPolygon", [[ring], [ring]])]]
        with patch.object(w, "download", AsyncMock(return_value=json.dumps({"features": features}))):
            rows = await w.perimeters(None, 1767229200)
        self.assertEqual([len(row["rings"]) for row in rows], [2, 2])

    async def test_rain_selects_snapshot_not_average(self):
        from services.voice.src import orbit_weather as w
        idx = b"1:0:d=x:PRATE:surface:0-6 hour ave fcst:\n2:50:d=x:PRATE:surface:6 hour fcst:\n3:80:d=x:OTHER:"
        download = AsyncMock(side_effect=[idx, b"grib"])
        with patch.object(w, "download", download), patch.object(w, "decode_gfs", return_value=b"ok"):
            self.assertEqual(await w.wind(None, 1767225600, 1767225600, "rain"), b"ok")
        self.assertEqual(download.await_args.args[-1], (50, 79))
