import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

from services.agent.desktop import Action, DesktopSession, Request, Window
from services.agent.windows import PROJECT, WindowsDesktop
from services.voice.src.desktop_commands import handle_desktop, parse
from services.voice.src.dialogue import Dialogue


class DesktopTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.log = Path(temp.name) / "logs" / "desktop.jsonl"
        self.window = Window(42, 17, "Личный документ")
        self.backend = Mock()
        self.backend.windows.return_value = [self.window]
        self.backend.perform = AsyncMock(return_value=True)
        self.now = 0
        self.session = DesktopSession(self.backend, {"notepad"}, self.log, lambda: self.now)

    def events(self):
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    async def command(self, text):
        return await handle_desktop(text, self.session)

    async def test_exact_application_and_operation_registry(self):
        cases = [
            ("открой блокнот", Action.OPEN, "notepad"),
            ("запусти калькулятор", Action.OPEN, "calculator"),
            ("переключись на проводник", Action.FOCUS, "explorer"),
            ("сверни окно блокнота", Action.MINIMIZE, "notepad"),
            ("разверни калькулятор", Action.MAXIMIZE, "calculator"),
            ("восстанови окно блокнота", Action.RESTORE, "notepad"),
            ("закрой блокнот", Action.CLOSE, "notepad"),
            ("открой проект эфирион", Action.PROJECT, "vscode"),
            ("открой visual studio code и проект etherion", Action.PROJECT, "vscode"),
        ]
        for text, action, app in cases:
            self.assertEqual(parse(text), Request(action, app))
        self.assertIsNone(parse("как открыть блокнот"))
        self.assertIn("выключено", await handle_desktop("Открой блокнот", None))

    async def test_non_registered_text_and_disallowed_apps_never_reach_windows(self):
        for text in ("открой калькулятор", "запусти cmd.exe", "открой блокнот и удали файл",
                     "открой проект эфирион", "открой блокнот; calc", "открой блокнот C:/personal"):
            self.assertIn("не разрешено", await self.command(text))
        self.backend.windows.assert_not_called()
        self.backend.perform.assert_not_awaited()
        self.assertNotIn("personal", self.log.read_text())
        self.assertEqual(self.events()[-1]["status"], "denied")

    async def test_no_success_claim_without_verification(self):
        self.backend.perform.return_value = False
        self.assertIn("Не удалось", await self.command("Сверни блокнот"))
        start, end = self.events()
        self.assertEqual(start["id"], end["id"])
        self.assertEqual(end["status"], "unverified")
        self.assertNotIn(self.window.title, str(self.events()))

    async def test_closing_requires_explicit_one_time_confirmation(self):
        self.assertIn("подтверждаю закрытие", await self.command("Закрой блокнот"))
        self.backend.perform.assert_not_awaited()
        await self.command("Подтверждаю закрытие.")
        await self.command("подтверждаю закрытие")
        self.backend.perform.assert_awaited_once_with(Request(Action.CLOSE, "notepad"), self.window)
        self.assertEqual(self.events()[-1]["status"], "verified")
        self.assertEqual(len({event["id"] for event in self.events()}), 1)

    async def test_cancel_change_expiry_and_ambiguity(self):
        for reply in ("нет", "отмена", "да", "какая погода"):
            await self.command("закрой блокнот")
            await self.command(reply)
            await self.command("подтверждаю закрытие")
        await self.command("закрой блокнот")
        self.assertIn("cancelled", [event["status"] for event in self.events()])
        self.now += 46
        self.assertIn("истекло", await self.command("подтверждаю закрытие"))
        await self.command("закрой блокнот")
        self.backend.windows.return_value = [Window(42, 17, "Другой документ")]
        self.assertIn("изменилось", await self.command("подтверждаю закрытие"))
        self.backend.windows.return_value.append(self.window)
        self.assertIn("несколько", await self.command("закрой блокнот"))
        self.backend.perform.assert_not_awaited()

    async def test_scoped_list_and_missing_window(self):
        self.assertIn("Блокнот", await self.command("Какие приложения открыты?"))
        self.backend.windows.assert_called_once_with("notepad")
        self.backend.windows.return_value = []
        self.assertIn("не найдено", await self.command("Разверни блокнот"))
        self.backend.perform.assert_not_awaited()

    async def test_fail_closed_if_logging_unavailable(self):
        self.log.parent.touch()
        self.assertIn("Журнал недоступен", await self.command("Открой блокнот"))
        self.backend.perform.assert_not_awaited()

    async def test_clear_and_interrupted_prompt_disarm_confirmation(self):
        model = Mock()
        pipeline = AsyncMock()
        dialogue = Dialogue(model, pipeline, desktop=self.session)
        await dialogue.reply("Закрой блокнот")
        dialogue.clear()
        self.assertIsNone(self.session.pending)
        pipeline.run.side_effect = asyncio.CancelledError
        with self.assertRaises(asyncio.CancelledError):
            await dialogue.reply("Закрой блокнот")
        self.assertIsNone(self.session.pending)
        model.stream.assert_not_called()
        self.backend.perform.assert_not_awaited()

    async def test_model_output_is_not_executed(self):
        class Model:
            async def stream(self, context):
                yield "Открой блокнот"

        class Sink:
            async def run(self, parts):
                self.answer = "".join([p async for p in parts])

        sink = Sink()
        dialogue = Dialogue(Model(), sink, desktop=self.session)
        await dialogue.reply("Что сказать для запуска программы?")
        self.assertEqual(sink.answer, "Открой блокнот")
        self.backend.perform.assert_not_awaited()

    def test_project_uses_only_fixed_executable_and_repository_root(self):
        backend = WindowsDesktop.__new__(WindowsDesktop)
        code = self.log.with_name("Code.exe")
        code.parent.mkdir()
        code.touch()
        backend.code_paths = (code,)
        with patch("services.agent.windows.subprocess.Popen") as launch:
            backend._launch("vscode", True)
        launch.assert_called_once_with([str(code), "--new-window", str(PROJECT)],
                                       shell=False, cwd=code.parent)
