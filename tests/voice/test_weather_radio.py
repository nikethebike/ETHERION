import unittest
from importlib.util import find_spec


@unittest.skipUnless(find_spec("aiohttp"), "Optional web dependencies")
class WeatherRadioTests(unittest.TestCase):
    def setUp(self):
        from services.voice.src.weather_radio import bulletin
        self.bulletin = bulletin
        self.now = 1800000000
        self.data = {"current": {"time": self.now-60, "temperature_2m": -4,
                                 "weather_code": 71, "wind_speed_10m": 0},
                     "daily": {"time": [self.now, self.now+86400],
                               "temperature_2m_min": [-5, -7],
                               "temperature_2m_max": [0, -2]}}

    def test_explicit_source_and_forecast(self):
        result = self.bulletin(self.data, self.now)
        self.assertIn("минус 4", result["text"])
        self.assertIn("снег", result["text"])
        self.assertIn("0 метров", result["text"])
        self.assertIn("от минус 7 до минус 2", result["text"])
        self.assertIn("предупреждения этим эфиром не проверяются", result["text"])
        self.assertEqual(result["observedAt"], (self.now-60)*1000)

    def test_stale_is_not_current(self):
        self.data["current"]["time"] = self.now - 3601
        with self.assertRaises(ValueError):
            self.bulletin(self.data, self.now)

    def test_missing_is_not_zero(self):
        del self.data["current"]["wind_speed_10m"]
        text = self.bulletin(self.data, self.now)["text"]
        self.assertNotIn("Скорость ветра", text)

    def test_missing_all(self):
        with self.assertRaises(ValueError):
            self.bulletin({"current": {"time": self.now}}, self.now)


@unittest.skipUnless(find_spec("aiohttp"), "Optional web dependencies")
class WeatherRadioHandlerTests(unittest.IsolatedAsyncioTestCase):
    async def test_validation_cache_and_unavailable(self):
        from aiohttp import web
        from aiohttp.test_utils import TestClient, TestServer
        from unittest.mock import AsyncMock, patch
        import time
        from services.voice.src.weather_radio import weather_radio_handler

        app = web.Application()
        app.router.add_get("/weather", weather_radio_handler())
        async with TestClient(TestServer(app)) as client:
            response = await client.get("/weather?lat=91&lon=0")
            self.assertEqual(response.status, 400)
            fixture = {"current": {"time": int(time.time()), "temperature_2m": 0}}
            with patch("services.voice.src.weather_radio.public_json",
                       new=AsyncMock(return_value=fixture)) as fetch:
                for _ in range(2):
                    response = await client.get("/weather?lat=60&lon=25")
                    self.assertEqual(response.status, 200)
                    self.assertIn("0 градусов", (await response.json())["text"])
                self.assertEqual(fetch.await_count, 1)
            with patch("services.voice.src.weather_radio.public_json",
                       new=AsyncMock(side_effect=ValueError)):
                response = await client.get("/weather?lat=61&lon=25")
                self.assertEqual(response.status, 502)
