import json
import unittest
from importlib.util import find_spec
from unittest.mock import patch


@unittest.skipUnless(find_spec("aiohttp"), "Optional web dependencies")
class MastTests(unittest.IsolatedAsyncioTestCase):
    def test_mobile_tag_and_geometry(self):
        from services.voice.src.orbit_surface import mast_rows
        tag = "communication:mobile_phone"
        node = dict(type="node", id=1, lat=55, lon=37, tags={"man_made": "mast"})
        tower = dict(type="way", id=2, center={"lat": 51, "lon": -1},
                     tags={"man_made": "tower", tag: "yes", "height": "38", "operator": "Test"})
        rows = mast_rows([node, tower, dict(node, tags={"man_made": "mast", tag: "no"}),
                          dict(node, lat=200), dict(tower, tags={"man_made": "tower"})])
        self.assertEqual([r["mobile"] for r in rows], [True, False])
        self.assertEqual(rows[0]["point"], [-1, 51])
        self.assertEqual(rows[0]["operator"], "Test")

    async def test_validation_limit_and_cache(self):
        from aiohttp.test_utils import TestClient, TestServer
        from services.voice.src import orbit_surface as surface
        app = surface.web.Application()
        surface.register_surface(app)
        url = "/api/orbit/surface/masts?lat=55&lon=37"
        items = [dict(type="node", id=i, lat=55, lon=37, tags={"man_made": "mast"}) for i in range(501)]
        with patch.object(surface, "download", return_value=json.dumps({"elements": items})) as download:
            async with TestClient(TestServer(app)) as client:
                self.assertEqual((await client.get(url.replace("55", "nan"))).status, 400)
                for _ in range(2):
                    data = await (await client.get(url)).json()
                    self.assertTrue(data["limited"])
                    self.assertEqual(len(data["rows"]), 500)
                download.assert_awaited_once()
