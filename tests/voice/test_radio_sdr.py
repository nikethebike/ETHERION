import unittest
from importlib.util import find_spec
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch


@unittest.skipUnless(find_spec('aiohttp'), 'Optional web dependencies')
class SdrTests(unittest.IsolatedAsyncioTestCase):
    def test_public_receivers(self):
        from services.voice.src.radio_sdr import receivers
        row = dict(id='rx1', status='active', offline=False, ext_api=1, freq_offset=0,
                   url='http://rx.example.org:8073', gps=[50, 20], bands=[0, 30000000],
                   name='Test', users=0, users_max=4)
        bad = [dict(row, id=str(i), **changes) for i, changes in enumerate([
            dict(ext_api=0), dict(offline=True), dict(url='http://127.0.0.1:8073'),
            dict(gps=[200, 1]), dict(url='http://user:pass@example.org')])]
        rows = receivers(dict(schema=1, receivers=[row, *bad]))
        self.assertEqual(list(rows), ['kiwi-rx1'])
        self.assertEqual(rows['kiwi-rx1'][1]['point'], [20, 50])
        self.assertNotIn('url', rows['kiwi-rx1'][1])

    async def test_redirect(self):
        from services.voice.src.radio_sdr import URL, check_redirect
        url = URL('http://rx.proxy.kiwisdr.com/123/SND')
        headers = {'Location': str(url.with_port(8073))}
        params = SimpleNamespace(url=url, response=SimpleNamespace(headers=headers))
        await check_redirect(None, None, params)
        headers['Location'] = 'http://localhost:8073/123/SND'
        with self.assertRaises(ValueError):
            await check_redirect(None, None, params)

    async def test_audio(self):
        from services.voice.src import radio_sdr as sdr
        ws = AsyncMock()
        ws.receive.side_effect = [SimpleNamespace(type=sdr.aiohttp.WSMsgType.BINARY, data=b)
                                  for b in [b'MSG sample_rate=11999.9', b'MSG audio_rate=12000',
                                            b'SND'+bytes(7)+bytes([1, 2, 3, 4])]]
        session = MagicMock()
        session.ws_connect.return_value.__aenter__.return_value = ws
        with patch.object(sdr.aiohttp, 'ClientSession') as client, patch.object(sdr, 'tls'), patch.object(sdr.aiohttp, 'TCPConnector'):
            client.return_value.__aenter__.return_value = session
            stream = sdr.samples(sdr.URL('http://rx.example.org:8073'), 10000)
            self.assertEqual(await anext(stream), (12000, bytes([1, 2, 3, 4])))
            ws.send_str.assert_any_await('SET mod=am low_cut=-4000 high_cut=4000 freq=10000.000')
            await stream.aclose()
