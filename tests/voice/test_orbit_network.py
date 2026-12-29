import io
import unittest
import zipfile
from importlib.util import find_spec
from unittest.mock import patch


@unittest.skipUnless(find_spec("aiohttp"), "Optional web dependencies")
class NetworkTests(unittest.IsolatedAsyncioTestCase):
    async def test_domain_points_to_registered_country(self):
        from services.voice.src import orbit_network as net

        async def sample(session, url, params):
            if "dns.google" in url:
                return {"Answer": [{"type": 1, "data": "8.8.8.8"}]}
            self.assertEqual(params["resource"], "8.8.8.8")
            if "network-info" in url:
                return {"data": {"prefix": "8.8.8.0/24", "asns": ["15169"]}}
            return {"data": {"located_resources": [{"location": "US"}]}}

        with patch.object(net, "fetch", sample):
            row = await net.network(None, net.resource("dns.google"))
            self.assertEqual(row["point"], net.CENTERS["US"])
            self.assertEqual(row["country"], "US")
            self.assertEqual(row["asns"], ["15169"])

    async def test_registry_failure_keeps_network_info_without_pin(self):
        from services.voice.src import orbit_network as net

        async def sample(session, url, params):
            if "rir-stats-country" in url:
                raise TimeoutError
            return {"data": {"prefix": "8.8.8.0/24", "asns": ["15169"]}}

        with patch.object(net, "fetch", sample):
            row = await net.network(None, net.resource("8.8.8.8"))
            self.assertIsNone(row["point"])
            self.assertEqual(row["prefix"], "8.8.8.0/24")

    def test_public_resources(self):
        from aiohttp import web
        from services.voice.src.orbit_network import resource
        for query in ("localhost", "127.0.0.1", "::1", "10.0.0.2", "file:///test", "host.local"):
            with self.assertRaises(web.HTTPBadRequest):
                resource(query)
        self.assertEqual(resource("example.org."), ("example.org", True))

    def test_geojson(self):
        from services.voice.src.orbit_network import news
        fields = [""] * 61
        fields[51:53] = ["2", "London"]
        fields[56:60] = ["51.5", "-0.1", "1", "20261229123000"]
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            archive.writestr("events", "\n".join("\t".join(fields[:-1]+[link]) for link in
                             ("https://example.org/article", "https://example.org/article", "javascript:void(0)")))
        feature, = news(data.getvalue())["features"]
        self.assertEqual(feature["geometry"]["coordinates"], (-0.1, 51.5))
        self.assertEqual(feature["properties"]["count"], 1)

    async def test_radar(self):
        from services.voice.src import orbit_network as net
        payload = {"result": {"annotations": [{"clientCountryAlpha2": "DE", "value": "3"}]}}
        with patch.dict(net.os.environ, ETHERION_CLOUDFLARE_RADAR_TOKEN="fixture"), patch.object(net, "fetch", return_value=payload):
            row, = await net.feed(None, "radar")
            self.assertEqual(row["count"], 3)
            self.assertEqual(row["point"], net.CENTERS["DE"])

    async def test_missing_ris_snapshot(self):
        from services.voice.src import orbit_network as net
        async def sample(_, url, params):
            if "routing-status" in url:
                raise TimeoutError
            return {"data": {"located_resources": [{"location": "NL"}]}}
        with patch.object(net, "fetch", sample):
            event = dict(location="asn/3333", location_name="AS3333", start=1200, duration=600)
            row = await net.routing(None, event)
            self.assertEqual(row["country"], "NL")
            self.assertIsNone(row["visibility"])
