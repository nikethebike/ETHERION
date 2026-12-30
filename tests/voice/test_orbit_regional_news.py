import unittest
from email.utils import formatdate
from importlib.util import find_spec
from unittest.mock import patch


def fixture(title, date=1000000, url="https://example.org/article"):
    return f"""<rss><channel><item><title>{title}</title><link>{url}</link>
        <pubDate>{formatdate(date)}</pubDate></item></channel></rss>""".encode()


@unittest.skipUnless(find_spec("aiohttp"), "Optional web dependencies")
class RegionalNewsTests(unittest.IsolatedAsyncioTestCase):
    def test_places_and_duplicates(self):
        from services.voice.src.orbit_regional_news import collection, parse
        items = [parse(fixture(t), 1000000) for t in
                 ("В Москве открыли парк", "У Києві відкрили парк", "В Москве открыли парк")]
        rows = collection(items)["features"]
        self.assertEqual(len(rows), 2)
        self.assertEqual({r["properties"]["region"] for r in rows}, {"RU", "UA"})
        self.assertEqual(sum(r["properties"]["count"] for r in rows), 2)

    def test_rejects_bad_links_old_and_unlocated(self):
        from services.voice.src.orbit_regional_news import parse
        self.assertFalse(parse(fixture("Москва", 1), 1000000))
        self.assertFalse(parse(fixture("Москва", url="javascript:alert(1)"), 1000000))
        self.assertFalse(parse(fixture("В Подмосковье похолодало"), 1000000))

    async def test_partial_outage(self):
        from services.voice.src import orbit_regional_news as rss

        async def read(session, url, **kwargs):
            if url == "b":
                raise TimeoutError
            return fixture("У Львові відкрили музей")

        with patch.object(rss, "FEEDS", ("a", "b")), patch.object(rss.time, "time", return_value=1000000):
            data = await rss.regional(None, read)
        self.assertEqual(data["feeds"], 1)
        self.assertEqual(data["features"][0]["properties"]["name"], "Львов")
