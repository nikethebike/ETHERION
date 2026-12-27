import asyncio
import unittest
from unittest.mock import AsyncMock

from services.voice.src.dialogue import Dialogue
from services.voice.src.listener import listen
from services.voice.src.streaming_pipeline import StreamingSpeechPipeline
from services.voice.src.voice_types import AudioBuffer, Transcript


class BargeInTests(unittest.IsolatedAsyncioTestCase):
    async def test_interruption_drains_pipeline_before_replacement(self):
        for interrupt in ("Марк, остановись!", "Эфирион стоп", "Марк, новый вопрос"):
            with self.subTest(interrupt=interrupt):
                async with asyncio.timeout(3):
                    await self.run_interruption(interrupt)

    async def run_interruption(self, interrupt):
        playing = asyncio.Event()
        stopped = asyncio.Event()
        completed = asyncio.Event()
        played = []
        contexts = []
        old = AudioBuffer(bytes(4))
        new = AudioBuffer(bytes(8))

        class Provider:
            async def stream(self, context):
                contexts.append(context)
                if len(contexts) == 1:
                    yield "Первый ответ. Остаток старого ответа. Ещё текст."
                else:
                    yield "Совершенно новый ответ."

        class Synth:
            async def synthesize(self, text):
                return new if "новый" in text else old

        class Output:
            async def play(self, audio):
                played.append(audio)
                if audio == old:
                    playing.set()
                    await asyncio.Event().wait()

            async def stop(self):
                await asyncio.sleep(0)
                stopped.set()

        class Mic:
            async def utterances(self, detector):
                yield 0, old
                await playing.wait()
                yield 1, old  # Background speech must not cancel the reply.
                assert not stopped.is_set()
                yield 2, old
                if "новый" not in interrupt:
                    assert stopped.is_set()
                    yield 3, new
                await completed.wait()

        recognizer = AsyncMock()
        recognizer.transcribe.side_effect = [
            Transcript("Эфирион, сказка"), Transcript("остановись"),
            Transcript(interrupt), Transcript("Эфирион, новый вопрос"),
        ]
        dialogue = Dialogue(Provider(), StreamingSpeechPipeline(Synth(), Output()))

        async def respond(request):
            if request != "сказка":
                self.assertTrue(stopped.is_set())
                self.assertEqual(request, "новый вопрос")
            await dialogue.reply(request)
            completed.set()

        await listen(Mic(), recognizer, respond, barge_in=True)
        self.assertEqual(played, [old, new])
        self.assertEqual(len(contexts), 2)
        self.assertEqual([m.content for m in contexts[-1].messages[1:]], ["новый вопрос"])
        self.assertEqual([m.content for m in dialogue.get_messages("voice-cli")],
                         ["новый вопрос", "Совершенно новый ответ."])

    async def test_window_opens_only_after_playback_and_closes_on_standby(self):
        recognizer = AsyncMock()
        finished = asyncio.Queue()
        responses = []
        standby = AsyncMock()
        items = iter(["Марк, вопрос", "эхо", "уточнение", "достаточно", "фон"])

        class Mic:
            async def utterances(self, detector):
                for phrase in items:
                    if phrase in ("эхо", "достаточно"):
                        await finished.get()
                    started = asyncio.get_running_loop().time()
                    if phrase == "эхо":
                        started -= 1
                    recognizer.transcribe.return_value = Transcript(phrase)
                    yield started, AudioBuffer(bytes(2))

        async def respond(text):
            responses.append(text)
            finished.put_nowait(text)

        async with asyncio.timeout(3):
            await listen(Mic(), recognizer, respond, barge_in=True, on_standby=standby)
        self.assertEqual(responses, ["вопрос", "уточнение"])
        standby.assert_awaited_once()

    async def test_name_interrupts_then_waits_for_one_follow_up(self):
        started = asyncio.Event()
        finished = asyncio.Event()
        requests = []
        phrases = iter(["Марк, сказка", "Эфирион", "другой вопрос"])

        class Mic:
            async def utterances(self, detector):
                for phrase in phrases:
                    if phrase == "Эфирион":
                        await started.wait()
                    recognizer.transcribe.return_value = Transcript(phrase)
                    yield asyncio.get_running_loop().time(), AudioBuffer(bytes(2))
                await finished.wait()

        async def respond(request):
            requests.append(request)
            if request == "сказка":
                started.set()
                await asyncio.Event().wait()
            if request == "другой вопрос":
                finished.set()

        recognizer = AsyncMock()
        async with asyncio.timeout(3):
            await listen(Mic(), recognizer, respond, barge_in=True)
        self.assertEqual(requests, ["сказка", "", "другой вопрос"])
