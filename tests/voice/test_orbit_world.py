import unittest
from importlib.util import find_spec
from unittest.mock import patch


@unittest.skipUnless(find_spec("aiohttp"), "Optional web dependencies")
class WorldTests(unittest.IsolatedAsyncioTestCase):
    def test_site_and_country(self):
        from services.voice.src.orbit_world import plants

        def unit(status, mw):
            props = {"country-area1": "France", "project-id": "s1", "name": "Test",
                     "status": status, "capacity": mw}
            return dict(properties=props, geometry=dict(coordinates=[2, 45]))

        rows = [unit("operating", 800), unit("operating", 810), unit("cancelled", 1200)]
        share = dict(statisticType="NuclearShare", countryCode="FR", capacity=64.1,
                     unit="301000.000", numberOfReactors="Nuclear Production in 2024")
        site, = plants(rows, [share])
        self.assertEqual((site["units"], site["mw"]), (2, 1610))
        self.assertEqual(site["annual"], {"year": "2024", "share": 64.1, "gwh": 301000})
        self.assertIsNone(plants(rows, [dict(share, unit="N/A")])[0]["annual"])
        self.assertIsNone(plants([unit("operating", None)], [])[0]["mw"])

    def test_rail_only_recent_observations(self):
        from services.voice.src.orbit_world import trains

        def vehicle(route="CR-Fairmount", age=20, x=-71, speed=0):
            return dict(id="12", vehicle=dict(trip=dict(route_id=route), timestamp=1000-age,
                                                position=dict(latitude=42, longitude=x, speed=speed)))

        rows = trains([vehicle("55"), vehicle(age=181), vehicle(x=201), vehicle(), vehicle(speed=5)], 1000)
        self.assertEqual([r["speed"] for r in rows], [0, 18])
        self.assertEqual(rows[0]["point"], [-71, 42])

    async def test_pris_unavailable(self):
        from services.voice.src import orbit_world as world

        async def sample(session, url):
            if url == world.PRIS:
                raise TimeoutError
            return {"features": []}

        with patch.object(world, "fetch", sample), patch.object(world, "tls", return_value=True):
            self.assertEqual(await world.load("nuclear"), [])
