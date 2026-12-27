import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

from services.agent import hardware
from services.agent.system import SystemSession, TemperatureAlerts, power_request
from services.voice.src.dialogue import Dialogue
from services.voice.src.system_commands import handle_system, parse_system


class SystemTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.now = 0
        self.send = Mock()
        self.read = Mock(return_value="Данные компьютера")
        self.log = Path(temp.name) / "events"
        self.session = SystemSession(self.log, monitor=True, power=True, send=self.send,
                                     read=self.read, clock=lambda: self.now)

    async def say(self, text):
        return await handle_system(text, self.session)

    async def test_confirmation_for_each_operation(self):
        for command, confirmation, action in (
            ("Выключи компьютер!", "подтверждаю выключение", "shutdown"),
            ("перезагрузи компьютер", "подтверждаю перезагрузку", "restart"),
            ("усыпи компьютер", "подтверждаю переход в сон", "sleep"),
        ):
            self.send.reset_mock()
            self.assertIn(confirmation, await self.say(command))
            self.send.assert_not_called()
            await self.say(confirmation)
            await self.say(confirmation)
            self.send.assert_called_once_with(action)
        self.assertIn("submitted", self.log.read_text())

    async def test_expiry_wrong_action_cancellation(self):
        for other in ("да", "подтверждаю перезагрузку", "отмена", "пауза", "проверь диски"):
            await self.say("выключи компьютер")
            await self.say(other)
            await self.say("подтверждаю выключение")
        await self.say("выключи компьютер")
        self.now = 45
        await self.say("подтверждаю выключение")
        self.send.assert_not_called()

    async def test_monitor_does_not_authorize_power(self):
        self.session.power = False
        await self.say("перезагрузи компьютер")
        await self.say("подтверждаю перезагрузку")
        self.send.assert_not_called()
        self.assertIn("Данные", await self.say("Сколько места на диске Дэ?"))
        self.read.assert_called_once_with("space", "d")
        self.session.monitor = False
        self.assertIn("отключ", await self.say("температура видеокарты"))
        self.assertIsNone(parse_system("расскажи как выключить компьютер"))
        self.assertIsNone(parse_system("не выключи компьютер"))
        self.assertIsNone(parse_system("выключи компьютер и подтверди выключение"))

    async def test_dialogue_interruption_and_no_history(self):
        provider = Mock()
        dialog = Dialogue(provider, AsyncMock(), system=self.session)
        dialog._speak = AsyncMock()
        await dialog.reply("выключи компьютер")
        self.assertFalse(await dialog.warn("горячо"))
        await dialog.reply("какая громкость")
        await dialog.reply("подтверждаю выключение")
        await dialog.reply("выключи компьютер")
        dialog.clear()
        await dialog.reply("подтверждаю выключение")
        self.send.assert_not_called()
        self.assertTrue(await dialog.warn("горячо"))
        await dialog.reply("состояние компьютера")
        provider.stream.assert_not_called()
        self.assertEqual(dialog.get_messages("voice-cli"), ())

    async def test_audit_and_backend_errors(self):
        self.send.side_effect = OSError()
        await self.say("усыпи компьютер")
        self.assertIn("Не удалось", await self.say("подтверждаю переход в сон"))
        self.assertIn("error", self.log.read_text())
        self.session.journal = self.log.parent
        self.assertIn("Журнал", await self.say("выключи компьютер"))
        self.assertIsNone(self.session.pending)

    def test_shutdown_does_not_force_apps(self):
        with patch("services.agent.system.subprocess.run") as run:
            for action, flag in [("shutdown", "/s"), ("restart", "/r")]:
                power_request(action)
                self.assertEqual(run.call_args.args[0][1:], [flag, "/t", "0"])

    def test_alert_hysteresis(self):
        alerts = TemperatureAlerts(90, 80)
        self.assertIsNone(alerts.update({"процессор": None, "видеокарта 1": 79}))
        self.assertIn("80", alerts.update({"видеокарта 1": 80}))
        self.assertIsNone(alerts.update({"видеокарта 1": 78}))
        self.assertIsNone(alerts.update({"видеокарта 1": 85}))
        alerts.update({"видеокарта 1": 75})
        self.assertIn("81", alerts.update({"видеокарта 1": 81}))

    def test_sensor_selection_and_gpu_fallback(self):
        rows = [("/motherboard/0", "Temperature", "Mainboard", 100),
                ("/amdcpu/0/temperature/1", "Temperature", "Core", 61),
                ("/amdcpu/0/temperature/2", "Temperature", "Package", 65),
                ("/gpu-amd/0/temperature/0", "Temperature", "GPU Core", 55),
                ("/gpu-amd/0/load/0", "Load", "GPU Core", 38)]
        self.assertEqual(hardware.temperatures(rows, "cpu"), 65)
        self.assertIsNone(hardware.temperatures(rows[:1], "cpu"))
        with patch.object(hardware, "nvidia", return_value=[]):
            gpu, = hardware.cards(rows)
            self.assertEqual((gpu.temperature, gpu.load), (55, 38))

    def test_nvidia_multiple_cards_without_missing_value_as_zero(self):
        with patch.object(Path, "is_file", return_value=True), patch.object(hardware.subprocess, "run") as run:
            run.return_value.stdout = b"GPU A, 46, 1, 200, 4096\nGPU B, [N/A], 0, [N/A], [N/A]\n"
            first, second = hardware.nvidia()
            self.assertEqual(first.used, 200)
            self.assertIsNone(second.temperature)

    def test_recognized_voice_variants(self):
        for phrase, action in (
            ("состояние компьютера", "summary"), ("температура видеокарты", "gpu"),
            ("сколько места на диске д", "space"), ("что грузит процессор", "top_cpu"),
            ("в состоянии дисков", "health"), ("сколько свободна оперативная память", "ram"),
        ):
            self.assertEqual(parse_system(phrase)[0], action)

    def test_disk_status(self):
        with patch.object(hardware, "query", return_value=[("SSD", 1), ("HDD", 2)]):
            message = hardware.disk_health()
            self.assertIn("предупреждение", message)
            self.assertIn("неисправен", message)
