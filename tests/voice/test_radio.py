import asyncio
from contextlib import nullcontext
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch


@unittest.skipUnless(find_spec("aiohttp") and find_spec("truststore"), "Optional web dependencies")
class RadioTests(unittest.IsolatedAsyncioTestCase):
    async def test_metadata_is_removed_from_audio(self):
        from services.voice.src.radio_stream import chunks
        class Response:
            headers = {"icy-metaint": "3"}
            content = asyncio.StreamReader()
        Response.content.feed_data(b"abc\x02" + b"StreamTitle='Artist - Song';".ljust(32, b"\0") + b"def\0")
        Response.content.feed_eof()
        state = {}
        self.assertEqual(b"".join([b async for b in chunks(Response, state)]), b"abcdef")
        self.assertEqual(state["title"], "Artist - Song")

    def test_library(self):
        from services.voice.src import radio_library
        import sqlite3
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        with patch.object(radio_library.sqlite3, "connect", return_value=db), patch.object(
                radio_library, "closing", nullcontext):
            item = {"id": "test"}
            def update(action):
                return radio_library.library(Path(":memory:"), action, item)
            update("add")
            self.assertGreater(update("played")[0][2], 0)
            self.assertEqual(update("clear"), [(item, True, 0)])
            self.assertEqual(update("remove"), [])

    def test_stream_addresses(self):
        from services.voice.src.radio_stream import check_url
        from yarl import URL
        for url in ("file:///music", "http://127.0.0.1:8000", "http://localhost", "http://10.2.3.4", "https://[::1]"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                check_url(URL(url))
        check_url(URL("https://example.org/stream"))
