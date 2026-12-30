import unittest
from importlib.util import find_spec


@unittest.skipUnless(find_spec("aiohttp"), "Optional web dependencies")
class WorldPlacesTests(unittest.TestCase):
    def test_world_search_and_local_identity(self):
        from services.voice.src.orbit_places import search

        for query, code in (("Москва", "RU"), ("Київ", "UA"), ("Токио", "JP"), ("Nairobi", "KE"),
                            ("São Paulo", "BR"), ("Сидней", "AU"), ("London", "GB"), ("Toronto", "CA")):
            with self.subTest(query=query):
                result = search(query)
                self.assertEqual(result[0]["country_code"], code)
                self.assertTrue(result[0]["timezone"])
                self.assertGreater(result[0]["population"], 0)
                self.assertEqual(len(result), len({r["id"] for r in result}))
        moscow = search("Москва")
        self.assertEqual(moscow[0]["id"], 524901)
        self.assertEqual(moscow[0]["name"], "Москва")
        self.assertTrue(any(r["country"] == "Туркменистан" for r in moscow if r.get("country")))

    def test_nearest_place_and_empty_ocean(self):
        from services.voice.src.orbit_places import nearby

        for lat, lon, uid in ((55.752, 37.618, 524901), (-1.283, 36.817, 184745),
                              (35.6895, 139.6917, 1850147)):
            row, = nearby(lat, lon, 3)
            self.assertEqual(row["id"], uid)
            self.assertLess(row["distance"], 1)
        self.assertEqual(nearby(0, 0, 30), [])

    def test_static_markers_match_the_city_catalogue(self):
        import json
        from pathlib import Path
        from services.voice.src.orbit_places import search

        files = Path(__file__).resolve().parents[2] / "apps/web/src"
        for row in json.loads((files / "orbitLandmarks.json").read_text("utf8")):
            match = next(r for r in search(row["name"]) if r["id"] == row["id"])
            self.assertEqual(match["population"], row["population"])
            self.assertEqual(match["country_code"], row["country_code"])
