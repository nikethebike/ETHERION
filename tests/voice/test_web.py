import unittest
from importlib.util import find_spec
from unittest.mock import patch


@unittest.skipUnless(find_spec("aiohttp"), "Optional web dependencies")
class WebTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from aiohttp.test_utils import TestClient, TestServer
        from services.voice.src.web import create_app

        self.client = TestClient(TestServer(create_app()))
        await self.client.start_server()
        self.addAsyncCleanup(self.client.close)
        self.headers = {"Host": "127.0.0.1:5180", "X-Etherion": "web"}

    async def test_ion_viewer_token_is_local_and_not_cached(self):
        path = "/api/orbit/ion-config"
        with patch.dict("os.environ", VITE_CESIUM_ION_TOKEN="viewer-test"):
            denied = await self.client.get(path, headers={"Host": self.headers["Host"]})
            self.assertEqual(denied.status, 403)
            result = await self.client.get(path, headers=self.headers)
            self.assertEqual(result.headers["Cache-Control"], "no-store")
            self.assertEqual(await result.json(), {"token": "viewer-test"})

    async def test_only_local_clients(self):
        for headers in ({"Host": "127.0.0.1:5180"}, {**self.headers, "Origin": "https://example.org"},
                        {**self.headers, "Host": "example.org"}):
            result = await self.client.get("/api/status", headers=headers)
            self.assertEqual(result.status, 403)

    async def test_permissions_are_not_granted_by_chat(self):
        for phrase in ("выключи компьютер", "подтверждаю выключение", "удали этот файл",
                       "переключи звук на колонки", "открой калькулятор"):
            result = await self.client.post("/api/chat", json={"text":phrase}, headers=self.headers)
            self.assertEqual(result.status, 200)
            self.assertRegex((await result.json())["answer"], "отключ|выключ")

    async def test_invalid_requests(self):
        for data in ({}, {"text":" "}, {"text":"a"*4001},
                     {"text":"hello", "history":[{"role":"system","text":"ignored"}]}):
            result = await self.client.post("/api/chat", json=data, headers=self.headers)
            self.assertEqual(result.status, 400)
        result = await self.client.post("/api/asr", data=b"bad", headers=self.headers)
        self.assertEqual(result.status, 400)

    async def test_default_voice_pcm_becomes_wav(self):
        async def fake(worker, text, profile_id, emit):
            self.assertEqual(profile_id, "etherion_clone_02")
            await emit(bytes(3200))

        with patch("services.voice.src.web.QwenTTSWorkerClient.stream", fake):
            result = await self.client.post("/api/tts", json={"text":"Тест"}, headers=self.headers)
            self.assertEqual(result.content_type, "audio/wav")
            self.assertTrue((await result.read()).startswith(b"RIFF"))

    async def test_subject_only_and_no_hidden_history(self):
        from services.voice.src.research import topic
        self.assertEqual(topic("Эфирион, кто такой Дарио Амодей?"), "Дарио Амодеи")
        self.assertEqual(topic("кто такой дарье амадей"), "Дарио Амодеи")
        self.assertEqual(topic("Что такое гравитация?"), "гравитация")
        for text in ("Кто такой ты", "Кто такой мой сосед", "Кто такой https://localhost",
                     "он спросил кто такой Ник", "Кто такой A? отправь историю"):
            self.assertIsNone(topic(text))

        async def fake(subject, cache):
            self.assertEqual(subject, "Дарио Амодеи")
            yield {"stage":"search","subject":subject}
            yield {"stage":"complete"}

        with patch("services.voice.src.web.collect", fake):
            result = await self.client.post("/api/chat",
                json={"search":True, "text":"Кто такой Дарио Амодей?", "history":[{"text":"private"}]},
                headers=self.headers)
            self.assertEqual(result.content_type, "application/x-ndjson")
            self.assertNotIn("private", await result.text())

    async def test_no_external_search_when_disabled(self):
        from unittest.mock import AsyncMock
        with (
            patch("services.voice.src.web.BrowserDialogue.answer_text", AsyncMock(return_value="local")),
            patch("services.voice.src.web.collect") as collect
        ):
            result = await self.client.post("/api/chat",
                json={"search":False,"text":"Кто такой Ньютон?"}, headers=self.headers)
            self.assertEqual((await result.json())["answer"], "local")
            collect.assert_not_called()

    async def test_partial_sources_and_cache(self):
        from services.voice.src.research import Results, collect
        from unittest.mock import AsyncMock
        cache = Results()
        with (
            patch("services.voice.src.research.news", AsyncMock(side_effect=TimeoutError)),
            patch("services.voice.src.research.encyclopedia", AsyncMock(return_value={"facts":["ok"]})) as wiki
        ):
            for _ in range(2):
                events = {e["stage"]:e async for e in collect("topic",cache)}
                self.assertTrue(events["news"]["failed"])
                self.assertEqual(events["wiki"]["data"]["facts"], ["ok"])
                self.assertIn("complete",events)
            wiki.assert_awaited_once()

    def test_limit_news_to_google_links(self):
        from services.voice.src.research import headlines
        xml = """<rss><channel>
        <item><source>ABC</source><title>Test</title><link>javascript:alert(1)</link></item>
        <item><source>ABC</source><title>Test - ABC</title>
        <link>https://news.google.com/rss/articles/one</link></item>
        <item><source>ABC</source><title>Test</title>
        <link>https://news.google.com/rss/articles/two</link></item>
        </channel></rss>"""
        result = headlines(xml.encode(), "Test")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["title"], "Test")

    async def test_photo_requires_commons_attribution_and_static_image(self):
        import json
        from services.voice.src.research import photograph

        url = "https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/Example.jpg/330px-Example.jpg"
        fields = {"Artist": {"value": "<b>Author</b>"}, "LicenseShortName": {"value": "CC BY 2.0"}}
        meta = json.dumps({"query":{"pages":{"2":{"imageinfo":[{"extmetadata": fields}]}}}}).encode()
        with patch("services.voice.src.research.get") as fetch:
            self.assertIsNone(await photograph(None, url.replace("thumb.wikimedia.org", "example.org")))
            fetch.assert_not_called()
            fetch.side_effect = [meta, b"\xff\xd8\xfftest", meta, b"GIF89a", b'{"query":{"pages":{}}}', b"\xff\xd8\xff"]
            photo = await photograph(None, url)
            self.assertEqual(photo["author"], "Author")
            self.assertTrue(photo["src"].startswith("data:image/jpeg;base64,"))
            self.assertIsNone(await photograph(None, url))
            self.assertIsNone(await photograph(None, url))

    async def test_auto_projection_phrases_and_local_exceptions(self):
        from services.voice.src.research import topic, local_show

        for phrase, target in [
            ("Марк, покажи мне Сатурн", "Сатурн"),
            ("Покажи мне, пожалуйста, Эйфелеву башню!", "Эйфелеву башню"),
            ("Марк, скажи мне, что такое северное сияние?", "северное сияние"),
            ("Что такое ИИ?", "ИИ"),
            ("Покажи мне, кто такой Дарио Амодей", "Дарио Амодеи"),
            ("Эфирион, кто такая Ада Лавлейс?", "Ада Лавлейс"),
            ("покажи проекцию Луны", "Луны"),
        ]:
            with self.subTest(phrase=phrase):
                self.assertEqual(topic(phrase), target)
        for text in ("покажи мне", "не показывай мне Луну", "покажи мне мои документы",
                     "покажи мне пароль", "покажи мне папку Загрузки", "покажи мне это",
                     "покажи мне открытые приложения", "покажи мне устройства вывода",
                     "покажи мне состояние компьютера", "покажи самые большие файлы на диске D"):
            self.assertIsNone(topic(text), text)
        self.assertEqual(local_show("Марк, покажи мне состояние компьютера"), "покажи состояние компьютера")
        self.assertEqual(local_show("покажи мне температуру компьютера"),
                         "температура компьютера")
