import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from etherion_conversation import MemoryStore
from services.voice.src import stream_reply
from services.voice.src.dialogue import Dialogue
from services.voice.src.desktop_commands import UPDATE_REPORT


class Provider:
    def __init__(self):
        self.contexts = []

    async def stream(self, context):
        self.contexts.append(context)
        yield "Ответ."


class Playback:
    async def run(self, chunks):
        self.last = "".join([chunk async for chunk in chunks])


class MemoryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "memory" / "personal.sqlite3"
        self.model = Provider()
        self.output = Playback()
        self.restart()

    def restart(self):
        self.store = MemoryStore(self.path)
        self.dialogue = Dialogue(self.model, self.output, memory=self.store)

    async def ask(self, text):
        await self.dialogue.reply(text)
        return self.output.last

    async def test_only_explicit_notes_survive_restart(self):
        await self.ask("Меня зовут Антон.")
        self.assertFalse(self.path.exists())
        await self.ask("Запомни, что меня зовут Илья.")
        await self.ask("Запомни, мой любимый цвет зелёный")
        self.dialogue.clear()
        self.restart()
        self.assertIn("Илья", await self.ask("Как меня зовут?"))
        self.assertIn("зелёный", await self.ask("Какой мой любимый цвет?"))
        self.assertNotIn("Антон", await self.ask("Что ты помнишь обо мне?"))
        self.assertEqual(len(self.model.contexts), 1)
        self.assertEqual(self.dialogue.get_messages("voice-cli"), ())

    async def test_edit_and_forget_invalidate_context(self):
        await self.ask("Запомни мой любимый цвет зелёный")
        await self.ask("Предложи мой любимый цвет для стен")
        self.assertIn("зелёный", self.model.contexts[-1].content)
        await self.ask("Исправь мой любимый цвет на синий.")
        self.assertEqual(self.dialogue.get_messages("voice-cli"), ())
        self.restart()
        self.assertIn("синий", await self.ask("Какой мой любимый цвет"))
        await self.ask("Посоветуй цвет")
        await self.ask("Забудь мой любимый цвет")
        await self.ask("Посоветуй цвет")
        messages = self.model.contexts[-1].messages
        self.assertEqual(len(messages), 2)
        self.assertNotIn("синий", str(messages))
        self.restart()
        self.assertEqual(self.store.entries(), ())

    async def test_find_habits_and_events_without_ambiguous_deletion(self):
        await self.ask("Запомни, утром я пью чай")
        await self.ask("Запомни, утром я пью чай")
        await self.ask("Запомни, утром в пятницу встреча")
        self.assertEqual(len(self.store.entries()), 2)
        result = await self.ask("Найди в памяти встреча")
        self.assertIn("пятницу", result)
        self.assertNotIn("чай", result)
        self.assertIn("несколько", await self.ask("Забудь утром"))
        await self.ask("Исправь запись номер два на встреча в среду")
        await self.ask("Забудь запись один")
        self.restart()
        self.assertEqual([e.value for e in self.store.entries()], ["встреча в среду"])
        self.assertFalse(self.model.contexts)

    async def test_stale_record_cannot_delete_newer_version(self):
        self.store.save("имя", "Пётр")
        old, = self.store.entries()
        self.store.save("имя", "Иван")
        self.assertFalse(self.store.change(old, None))
        self.assertEqual(self.store.entries()[0].id, old.id)
        self.assertEqual(self.store.entries()[0].value, "Иван")

    async def test_style_and_address_are_persistent_and_data_stays_out_of_system_role(self):
        await self.ask("Отвечай кратко")
        await self.ask("Называй меня Капитан")
        await self.ask("Запомни, в пятницу репетиция")
        self.restart()
        await self.ask("Объясни радугу")
        context = self.model.contexts[-1]
        self.assertIn("concise", context.messages[0].content)
        self.assertNotIn("Капитан", context.messages[0].content)
        self.assertIn("Капитан", context.content)
        self.assertNotIn("репетиция", context.content)
        await self.ask("Отвечай как обычно")
        await self.ask("Забудь обращение")
        await self.ask("Объясни радугу")
        self.assertNotIn("concise", self.model.contexts[-1].messages[0].content)
        self.assertEqual(self.model.contexts[-1].content, "Объясни радугу")

    async def test_disabled_session_does_not_send_save_request_to_provider(self):
        self.dialogue = Dialogue(self.model, self.output)
        self.assertIn("отключена", await self.ask("Запомни мой любимый цвет зелёный"))
        self.assertFalse(self.model.contexts)
        self.assertFalse(self.path.exists())

    async def test_report_and_constraints(self):
        self.assertEqual(await self.ask("Что нового в Эфирионе?"), UPDATE_REPORT)
        await self.ask("Запомни " + "а" * 301)
        self.assertFalse(self.path.exists())
        self.assertFalse(self.model.contexts)

    async def test_custom_server_and_explicit_opt_out_bypass_database(self):
        for url, disabled in [("https://example.org", False), ("http://localhost", True)]:
            with (
                patch.object(stream_reply, "MemoryStore") as storage,
                patch.object(stream_reply, "QwenTTSWorkerClient"),
                patch.object(stream_reply, "Dialogue", return_value=AsyncMock()) as dialogue,
            ):
                await stream_reply.speak("вопрос", url, "model", "voice", no_memory=disabled)
                storage.assert_not_called()
                self.assertIsNone(dialogue.call_args.kwargs["memory"])
