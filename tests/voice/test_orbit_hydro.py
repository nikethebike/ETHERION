import unittest
from datetime import date
from importlib.util import find_spec
from unittest.mock import patch


@unittest.skipUnless(find_spec("aiohttp"), "Optional web dependencies")
class HydroTests(unittest.TestCase):
    def test_forecast_is_not_an_observation(self):
        from services.voice.src import orbit_hydro as hydro
        with patch.object(hydro, "city", return_value=None):
            rows = hydro.russian_rows([
                ["Область", "Река", "г. Город", "ниже поймы", "возможен затор льда"],
                ["Область", "Река", "с. Пункт", "зажор", "без изменений"],
                ["Область", "Река", "с. Пункт", "ледостав", "затор не ожидается"],
            ])
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[0]["predicted"])
        self.assertTrue(rows[0]["ice"])
        self.assertFalse(rows[1]["predicted"])
        self.assertEqual(rows[1]["label"], "Ледовый зажор")

    @unittest.skipUnless(find_spec("bs4"), "HTML parser")
    def test_matching_river_and_post(self):
        from services.voice.src.orbit_hydro import ukrainian
        html = '<div class="hydro-oglyad-text"><h6>01.02.2026</h6><p>Паводок на Латориці біля м. Чоп до 2 м. На решті річок спад.</p></div>'
        stations = [dict(P="Чоп", R="Тиса", X=48, Y=22), dict(P="Чоп", R="Латориця", X=49, Y=23)]
        row, = ukrainian(html.encode(), stations, False, date(2026, 2, 1))["rows"]
        self.assertEqual(row["point"], [23, 49])
        self.assertFalse(row["predicted"])
        with self.assertRaises(ValueError):
            ukrainian(html.encode(), stations, False, date(2026, 2, 6))

    @unittest.skipUnless(find_spec("bs4"), "HTML parser")
    def test_warning_without_point(self):
        from services.voice.src.orbit_hydro import ukrainian
        html = "<article><p>Можливі затори льоду.</p><p>Підтоплення не очікується.</p></article>"
        row, = ukrainian(html.encode(), [], True, date.today())["rows"]
        self.assertTrue(row["predicted"])
        self.assertIsNone(row["point"])
