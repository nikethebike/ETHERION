import unittest
from importlib.util import find_spec


@unittest.skipUnless(find_spec("aiohttp") and find_spec("PIL"), "Optional web dependencies")
class EarthArchiveTests(unittest.TestCase):
    def test_comparison_excludes_missing_pixels(self):
        import numpy as np
        from services.voice.src.earth_archive import compare
        # The second pixel appears dry but was masked on the later image.
        water = np.array([.1, .2, .15, .02, .04], dtype=np.float32)
        a = np.broadcast_to(water[:, None, None], (5, 1, 2))
        b = a.copy()
        b[3] = .45
        result = compare((a, np.array([[True, True]]), []), (b, np.array([[True, False]]), []))
        self.assertEqual(result["coverage"], 50)
        self.assertEqual(result["changes"]["water"]["before"], 100)
        self.assertEqual(result["changes"]["water"]["after"], 0)

    def test_no_overlap(self):
        import numpy as np
        from services.voice.src.earth_archive import compare
        result = compare((None, np.array([True, False]), []), (None, np.array([False, True]), []))
        self.assertIn("error", result)

    def test_invalid_queries(self):
        from services.voice.src.earth_archive import parameters
        valid = dict(lon="59.6", lat="45.5", km="320", clouds="30", days="15",
                     source="landsat-c2-l2", before="2006-08-15", after="2020-08-15")
        self.assertEqual(parameters(valid)[2].year, 2006)
        for key, value in (("source", "sentinel-2-l2a"), ("lat", "nan"), ("lon", "180"),
                           ("clouds", "-1"), ("days", "300"), ("after", "2006-08-15")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                parameters({**valid, key: value})
