import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, AsyncMock

from services.agent.desktop import DesktopSession
from services.agent.media import MediaSession, Output
from services.agent.files import FileSession
from services.voice.src.file_commands import handle_files
from services.voice.src.dialogue import Dialogue


class FileTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        # Windows runners may use an 8.3 alias (RUNNER~1) in TEMP.
        # FileScope requires canonical paths for explicitly granted folders.
        self.base = Path(temp.name).resolve(strict=True)
        self.root = self.base / "Desktop"
        self.root.mkdir()
        self.src = self.root / "Договор.txt"
        self.src.write_text("Только локально", encoding="utf-8")
        self.log = self.base / "audit"
        self.now = 0
        self.trash = Mock(side_effect=lambda path: path.rename(self.base / "trash"))
        self.open = Mock()
        self.session = FileSession([self.root], self.log, trash=self.trash, opener=self.open,
                                   clock=lambda: self.now)

    def say(self, text):
        return handle_files(text, self.session)

    def test_find_read_and_audit(self):
        self.assertIn("Договор.txt", self.say("Найди файл с названием договор."))
        self.assertIn("Только локально", self.say("прочитай содержимое документа"))
        self.assertIn("Только локально", self.say("прочитай содержимое документы"))
        self.assertIn("Договор", self.say("покажи самые большие файлы"))
        self.assertNotIn("Договор", self.log.read_text())
        self.assertNotIn("локально", self.log.read_text())
        self.assertIn("отключён", handle_files("удали этот файл", None))
        self.assertIsNone(self.say("как создать папку"))
        self.assertIsNone(self.say("открой калькулятор"))

    def test_create_open_move_undo(self):
        self.say("создай папку Проекты на рабочем столе")
        folder = self.root / "Проекты"
        self.say("открой папку проекты")
        self.open.assert_called_once_with(folder)
        self.say("перемести файл договор в папку проекты")
        self.assertTrue(self.src.exists())
        self.say("подтверждаю перенос")
        self.assertTrue((folder / self.src.name).exists())
        self.say("отмени последнее действие")
        self.assertTrue(self.src.exists())

    def test_create_undo_and_nonempty_guard(self):
        self.say("создай папку первая")
        self.say("отмени последнее действие")
        self.assertFalse((self.root / "первая").exists())
        self.say("создай папку вторая")
        child = self.root / "вторая" / "data"
        child.touch()
        self.say("отмени последнее действие")
        self.assertTrue(child.exists())

    def test_confirmation_expired_cancelled_or_file_changed(self):
        for other in ("отмена", "какая громкость", "подтверждаю перенос", "да"):
            self.say("удали файл договор")
            self.say(other)
            self.say("подтверждаю удаление")
        self.say("удали файл договор")
        self.now = 46
        self.say("подтверждаю удаление")
        self.say("удали файл договор")
        self.src.write_bytes(b"changed")
        self.say("подтверждаю удаление")
        self.trash.assert_not_called()
        self.say("удали файл договор")
        self.say("подтверждаю удаление")
        self.trash.assert_called_once_with(self.src)

    def test_duplicate_names_and_selection(self):
        folder = self.root / "copies"
        folder.mkdir()
        (folder / self.src.name).touch()
        self.assertIn("Номер 2", self.say("удали файл договор"))
        self.assertIsNone(self.session.pending)
        self.say("выбери файл номер два")
        self.assertIn("copies", self.say("удали этот файл"))
        self.trash.assert_not_called()

    def test_photo_batch_and_collision(self):
        for i in range(4):
            (self.root / f"{i}.jpg").touch()
        self.say("создай папку Фото")
        self.say("перемести последние фотографии в эту папку")
        self.say("подтверждаю перенос")
        self.assertEqual(len(list((self.root / "Фото").glob("*.jpg"))), 3)
        self.say("отмени последние действия")
        self.assertEqual(len(list(self.root.glob("*.jpg"))), 4)
        collision = self.root / "Фото" / self.src.name
        collision.touch()
        self.say("открой папку фото")
        self.say("найди файл договор")
        self.say("файл номер один")
        self.assertIn("подтверждаю перенос", self.say("перемести этот файл в эту папку"))
        self.say("подтверждаю перенос")
        self.assertEqual(collision.stat().st_size, 0)
        self.assertTrue(self.src.exists())

    def test_unavailable_audit(self):
        self.session.journal = self.root
        self.assertIn("Журнал", self.say("создай папку test"))
        self.assertFalse((self.root / "test").exists())

    def test_paths_and_links(self):
        for name in ("..", "../outside", "D:\\outside", ".git", "a:b", "a/b", "a\\b"):
            self.say("создай папку " + name)
        self.assertEqual(list(self.root.iterdir()), [self.src])
        outside = self.base / "outside.txt"
        outside.touch()
        os.link(outside, self.root / "secret.txt")
        self.assertIn("не найдены", self.say("найди файл secret"))
        with self.assertRaises(ValueError):
            FileSession([Path(self.root.anchor)], self.log)

    async def test_command_groups_cancel_other_confirmations(self):
        backend = Mock()
        backend.current.return_value = Output("one", "Test", 10, False)
        media = MediaSession(backend, self.log)
        desktop = DesktopSession(Mock(), {"calculator"}, self.log)
        dialogue = Dialogue(Mock(), AsyncMock(), files=self.session, desktop=desktop, media=media)
        await dialogue.reply("громкость 90")
        self.assertIsNotNone(media.pending)
        await dialogue.reply("удали файл договор")
        self.assertIsNone(media.pending)
        self.assertIsNotNone(self.session.pending)
        await dialogue.reply("какие приложения разрешены")
        await dialogue.reply("подтверждаю удаление")
        self.trash.assert_not_called()
        backend.change.assert_not_called()

    def test_scoped_drive_and_multiple_roots(self):
        downloads = self.base / "Downloads"
        downloads.mkdir()
        self.session = FileSession([self.root, downloads], self.log, opener=self.open)
        self.say("открой папку загрузок")
        self.open.assert_called_once_with(downloads)
        self.say("создай папку Проекты на рабочем столе")
        self.assertTrue((self.root / "Проекты").exists())
        self.assertIn("нет разрешённых", self.say("покажи самые большие файлы на диске Z"))

    def test_selection_rejected_after_failed_search(self):
        self.say("найди файл договор")
        self.say("найди файл другое")
        self.say("удали этот файл")
        self.assertIsNone(self.session.pending)

    def test_read_limit_and_formats(self):
        self.src.write_text("я" * 800, encoding="utf-8")
        self.assertEqual(self.say("прочитай файл договор").count("яя"), 300)
        (self.root / "test.exe").touch()
        self.assertIn("UTF-8", self.say("прочитай файл test.exe"))

    async def test_dialogue_never_sends_contents_to_model(self):
        provider = Mock()
        dialogue = Dialogue(provider, Mock(), files=self.session)
        dialogue._speak = AsyncMock()
        await dialogue.reply("прочитай файл договор")
        self.assertIn("Только локально", dialogue._speak.await_args.args[0])
        self.assertEqual(dialogue.get_messages("voice-cli"), ())
        await dialogue.reply("удали файл договор")
        dialogue.clear()
        await dialogue.reply("подтверждаю удаление")
        self.trash.assert_not_called()
        provider.stream.assert_not_called()
