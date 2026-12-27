import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

from services.agent.media import MediaAction as A, MediaSession, Output
from services.voice.src.audio_output import SoundDeviceAudioOutput
from services.voice.src.dialogue import Dialogue
from services.voice.src.media_commands import handle_media, parse_media


class MediaTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.log = Path(temp.name) / "media.jsonl"
        self.phone = Output("one", "Динамики (Redragon Gaming Headset)", 18, False)
        self.speaker = Output("two", "Динамики (High Definition Audio Device)", 67, False)
        self.other = Output("three", "Динамики (Fifine Microphone)", 45, False)
        self.digital = Output("four", "S/PDIF (High Definition Audio Device)", 100, False)
        self.backend = Mock()
        self.backend.current.return_value = self.phone
        self.backend.outputs.return_value = [self.other, self.phone, self.speaker, self.digital]
        self.backend.change.return_value = True
        self.backend.transport = AsyncMock(return_value=True)
        self.names = {self.phone.name: "наушники", self.speaker.name: "колонки", self.other.name: None}
        self.now = 1
        self.session = MediaSession(self.backend, self.log, lambda: self.now, names=self.names)

    async def say(self, text):
        return await handle_media(text, self.session)

    async def test_aliases_distinguish_analog_and_digital(self):
        for phrase in ("переключи звук на колонке", "переключи звук с наушников на колонки",
                       "переключи звук на High Definition Audio Device",
                       "переключи источник вывода звука на динамики"):
            await self.say(phrase)
            self.assertEqual(self.session.pending.device, self.speaker)
        await self.say("переключи звук на цифровой выход")
        self.assertEqual(self.session.pending.device, self.digital)
        self.backend.change.assert_not_called()

    async def test_device_selection_confirmation_and_return(self):
        self.assertIn("наушники", await self.say("Куда идёт звук?"))
        self.assertIn("67%", await self.say("Переключи звук на колонки"))
        self.backend.change.assert_not_called()
        await self.say("Подтверждаю звук.")
        self.backend.change.assert_called_once_with(self.speaker, A.SWITCH, 67)
        self.backend.current.return_value = self.speaker
        await self.say("Верни прежний выход")
        self.backend.change.assert_called_with(self.phone, A.SWITCH, 18)
        log = self.log.read_text()
        self.assertNotIn("Redragon", log)
        self.assertNotIn("колонки", log)
        self.assertEqual(json.loads(log.splitlines()[-1])["status"], "verified")

    async def test_stale_and_cancelled_confirmation_is_rejected(self):
        await self.say("Переключи на динамики")
        await self.say("Отмена")
        await self.say("Подтверждаю звук")
        await self.say("Переключи на динамики")
        self.now += 46
        await self.say("Подтверждаю звук")
        await self.say("Переключи на динамики")
        self.backend.outputs.return_value = [replace(self.speaker, volume=99)]
        await self.say("Подтверждаю звук")
        self.backend.change.assert_not_called()

    async def test_device_numbers_stay_bound_after_hotplug(self):
        self.assertIn("список", await self.say("Выбери выход номер два"))
        listing = await self.say("Какие есть аудиовыходы?")
        self.assertNotIn("Fifine", listing)
        self.assertIn("Номер 2. колонки", listing)
        self.backend.outputs.return_value = [self.phone, self.digital]
        self.assertIn("не найден", await self.say("Выбери выход номер два"))
        self.assertIn("не найден", await self.say("Переключи на колонки"))
        self.backend.change.assert_not_called()

    async def test_unverified_change_does_not_replace_previous_output(self):
        self.backend.change.return_value = False
        await self.say("переключи на колонки")
        self.assertIn("Не удалось", await self.say("подтверждаю звук"))
        self.assertIsNone(self.session.previous)

    async def test_excluded_and_ambiguous_names(self):
        self.assertIn("не найден", await self.say("Переключи звук на fifine"))
        self.assertIn("несколько", await self.say("Переключи звук на High Definition Audio"))
        self.backend.change.assert_not_called()

    async def test_russian_volume_and_limits(self):
        await self.say("Установи громкость на тридцать пять процентов")
        self.backend.change.assert_called_with(self.phone, A.SET, 35)
        await self.say("сделай тише на 20%")
        self.backend.change.assert_called_with(self.phone, A.SET, 0)
        await self.say("погромче")
        self.backend.change.assert_called_with(self.phone, A.SET, 23)
        self.backend.change.reset_mock()
        for phrase in ("громкость 120", "громкость -1", "громкость сорок два три", "громкость 100%"):
            await self.say(phrase)
        self.backend.change.assert_not_called()
        await self.say("выключи звук")
        self.backend.change.assert_called_once_with(self.phone, A.MUTE, 18)
        await self.say("включи звук")
        self.backend.change.assert_called_with(self.phone, A.UNMUTE, 18)

    async def test_player_support_and_permissions(self):
        for phrase, action in [("включи музыку", A.PLAY), ("поставь на паузу", A.PAUSE),
                               ("следующая песня", A.NEXT), ("предыдущий трек", A.PREVIOUS)]:
            await self.say(phrase)
            self.backend.transport.assert_awaited_with(action)
        self.backend.transport.return_value = None
        self.assertIn("Нет активного", await self.say("пауза"))
        self.backend.transport.return_value = False
        self.assertIn("не принял", await self.say("пауза"))
        self.assertIn("отключено", await handle_media("пауза", None))
        self.assertIsNone(parse_media("переключись на блокнот"))
        self.assertIsNone(parse_media("как переключить звук на колонки"))

    async def test_dialogue_intercepts_commands_and_clear_resets_confirmation(self):
        provider = Mock()
        dialogue = Dialogue(provider, AsyncMock(), media=self.session)
        await dialogue.reply("переключи звук на колонки")
        self.assertIsNotNone(self.session.pending)
        dialogue.clear()
        await dialogue.reply("подтверждаю звук")
        provider.stream.assert_not_called()
        self.backend.change.assert_not_called()

    def test_speech_route_is_committed_only_after_windows_change(self):
        output = SoundDeviceAudioOutput()
        with (
            patch("sounddevice.query_hostapis", return_value=[{"name":"Windows WASAPI","devices":[7]}]),
            patch("sounddevice.query_devices", return_value={"name":"Test","max_output_channels":2}),
            patch("sounddevice.WasapiSettings"), patch("sounddevice.check_output_settings"),
        ):
            with self.assertRaises(OSError):
                output.prepare_route("Other")
            commit = output.prepare_route("Test")
            self.assertIsNone(output._device_id)
            commit()
            self.assertEqual(output._device_id, 7)
