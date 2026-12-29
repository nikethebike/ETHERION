import unittest
from importlib.util import find_spec
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch


@unittest.skipUnless(find_spec("aiohttp"), "Optional web dependencies")
class AirTests(unittest.IsolatedAsyncioTestCase):
    def test_indices_and_zero(self):
        from services.voice.src.orbit_air import model
        current = dict(time=1720000000, us_aqi=82, european_aqi=47, pm2_5=0, pm10=None, ozone=-1)
        result = model([("Город", 37, 55)], {"current": current})[0]
        self.assertEqual(result["indices"], {"us": 82, "european": 47})
        self.assertEqual(result["point"], [37, 55])
        self.assertEqual([r["value"] for r in result["readings"]], [0])

    async def test_openaq_readings_keep_units_and_timestamp(self):
        from services.voice.src import orbit_air as air
        location = dict(id=42, name="Test", provider={"name": "City"},
                        coordinates={"longitude": 37.61, "latitude": 55.74},
                        sensors=[dict(id=123, parameter=dict(name="o3", units="ppb"))])
        now = int(datetime.now(timezone.utc).timestamp())
        readings = [dict(sensorsId=123, datetime={"utc": datetime.fromtimestamp(now-age, timezone.utc).isoformat()},
                         value=value) for age, value in [(600, 5), (3600, 7), (0, -1), (90000, 13)]]
        self.assertIsNone(air.monitor(location, readings[-1:], now))
        client = MagicMock()
        responses = []
        for rows in ([location], readings):
            response = MagicMock()
            response.__aenter__.return_value.raise_for_status = MagicMock()
            response.__aenter__.return_value.json = AsyncMock(return_value={"results": rows})
            responses.append(response)
        client.get.side_effect = responses
        points, partial = await air.stations(client, (37.61, 55.74), "fixture")
        self.assertFalse(partial)
        self.assertEqual(points[0]["indices"], {})
        self.assertEqual(points[0]["readings"], [dict(key="o3", value=5, unit="ppb", time=now-600)])
        self.assertEqual(client.get.call_args_list[0].kwargs["params"]["coordinates"], "55.74,37.61")
        self.assertTrue(client.get.call_args.args[0].endswith("/42/latest"))

    async def test_bad_coordinates_and_cache(self):
        from aiohttp import web
        from aiohttp.test_utils import TestClient, TestServer
        from services.voice.src import orbit_air as air
        app = web.Application()
        air.register_air(app)
        with patch.object(air, "frame", AsyncMock(return_value={"rows": []})) as fetch:
            async with TestClient(TestServer(app)) as client:
                for query in ("?lat=91&lon=2", "?lat=1", "?lat=nan&lon=0"):
                    response = await client.get("/api/orbit/air-quality"+query)
                    self.assertEqual(response.status, 400)
                for _ in range(2):
                    response = await client.get("/api/orbit/air-quality?lon=37.6&lat=55.7")
                    self.assertEqual(response.status, 200)
                fetch.assert_awaited_once()
