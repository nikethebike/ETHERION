import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from services.voice.src.dialogue import Dialogue
from services.voice.src.listener import push_to_talk
from services.voice.src.voice_types import AudioBuffer, Transcript


class Provider:
    def __init__(self):
        self.contexts = []

    async def stream(self, context):
        self.contexts.append(context.messages)
        yield "Зелё"
        yield "ный."


class Playback:
    failure = None

    async def run(self, fragments):
        async for _ in fragments:
            pass
        if self.failure:
            raise self.failure


class DialogueTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.provider = Provider()
        self.output = Playback()
        self.dialogue = Dialogue(self.provider, self.output)

    async def test_complete_pairs_and_clear(self):
        await self.dialogue.reply("Выбери цвет")
        await self.dialogue.reply("Какой?")
        messages = self.provider.contexts[-1]
        self.assertEqual([m.content for m in messages[1:]], ["Выбери цвет", "Зелёный.", "Какой?"])
        self.assertEqual([m.role.value for m in messages], ["system", "user", "assistant", "user"])
        self.dialogue.clear()
        await self.dialogue.reply("Какой?")
        self.assertEqual(len(self.provider.contexts[-1]), 2)

    async def test_failed_or_cancelled_playback_does_not_change_history(self):
        await self.dialogue.reply("Выбери цвет")
        for error in (RuntimeError, asyncio.CancelledError):
            self.output.failure = error
            with self.assertRaises(error):
                await self.dialogue.reply("Незавершённый запрос")
        self.output.failure = None
        await self.dialogue.reply("Повтори")
        self.assertEqual(len(self.provider.contexts[-1]), 4)
        self.assertEqual(self.provider.contexts[-1][1].content, "Выбери цвет")

    async def test_bounded_history_removes_whole_pairs(self):
        for i in range(10):
            await self.dialogue.reply(str(i))
        self.assertEqual(len(self.provider.contexts[-1]), 14)
        await self.dialogue.reply("я" * 300)
        await self.dialogue.reply("б" * 200)
        await self.dialogue.reply("Повтори")
        self.assertEqual(len(self.provider.contexts[-1]), 4)
        self.assertEqual(self.provider.contexts[-1][1].content, "б" * 200)

    async def test_enter_opens_input_for_one_question_only(self):
        events = []

        class Microphone:
            async def utterances(self, detector, *, on_ready):
                events.append("open")
                on_ready()
                try:
                    yield 0, AudioBuffer(bytes(2))
                    raise AssertionError("Unexpected second recording")
                finally:
                    events.append("close")

        async def respond(text):
            events.append(text)

        recognizer = AsyncMock()
        recognizer.transcribe.return_value = Transcript("какой мой любимый цвет")
        with patch("builtins.input", side_effect=["", "/exit"]):
            await push_to_talk(Microphone(), recognizer, respond)
        self.assertEqual(events, ["open", "close", "какой мой любимый цвет"])
