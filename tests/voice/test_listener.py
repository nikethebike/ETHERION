import asyncio
import unittest
from contextlib import aclosing, contextmanager
from unittest.mock import AsyncMock, Mock, patch

from services.voice.src import stream_reply
from services.voice.src.asr import NoSpeech, RussianRecognizer
from services.voice.src.audio_input import SoundDeviceAudioInput
from services.voice.src.listener import FOLLOW_UP_SECONDS, command, listen
from services.voice.src.vad import EnergyVAD
from services.voice.src.voice_types import AudioBuffer, Transcript


class ListenerTests(unittest.IsolatedAsyncioTestCase):
    def test_wake_prefix(self):
        for name in ("Эфирион", "марк", "ЭФЕРИОН", "МАРК"):
            self.assertEqual(command(f"«{name}!»"), "")
            self.assertEqual(command(f"  {name}, который час?"), "который час?")
        for text in ("маркет", "марка машины", "маркер", "эфирионов", "прямой эфир",
                     "как дела", "скажи Марк", "Марк2", "Марк-твен"):
            self.assertIsNone(command(text))

    async def test_repeated_follow_ups_and_input_closed_during_reply(self):
        phrases = iter([
            (0, "фоновый разговор"), (0, "Эфирион"), (0, None),
            (1, "который час"), (2, "а в Москве"), (0, "Марк"),
            (FOLLOW_UP_SECONDS + 1, "слишком поздно"), (0, "Марк, привет"),
        ])
        mic_open = False
        recognizer = AsyncMock()
        replies = []

        class Microphone:
            async def utterances(self, detector):
                nonlocal mic_open
                mic_open = True
                try:
                    for delay, phrase in phrases:
                        recognizer.transcribe.side_effect = NoSpeech if phrase is None else None
                        if phrase:
                            recognizer.transcribe.return_value = Transcript(phrase)
                        yield asyncio.get_running_loop().time() + delay, AudioBuffer(bytes(2))
                finally:
                    mic_open = False

        async def respond(text):
            self.assertFalse(mic_open)
            replies.append(text)

        await listen(Microphone(), recognizer, respond)
        self.assertEqual(replies, ["", "который час", "а в Москве", "", "привет"])

    async def test_local_standby_requires_a_new_wake_phrase(self):
        for phrase in ("Спасибо!", "Достаточно.", "Спасибо, достаточно", "режим ожидания",
                       "режем ожидания", "Марк, перейди в режим ожидания"):
            with self.subTest(phrase=phrase):
                lines = iter(["Марк, вопрос", "спасибо, а почему", phrase, "фон", "Эфирион, ещё"])
                recognizer = AsyncMock()
                responses = []

                class Mic:
                    async def utterances(self, detector):
                        for text in lines:
                            recognizer.transcribe.return_value = Transcript(text)
                            yield asyncio.get_running_loop().time(), AudioBuffer(bytes(2))

                async def respond(text):
                    responses.append(text)

                standby = AsyncMock()
                await listen(Mic(), recognizer, respond, on_standby=standby)
                standby.assert_awaited_once()
                self.assertEqual(responses, ["вопрос", "спасибо, а почему", "ещё"])

    async def test_failed_answer_does_not_accept_background_speech(self):
        recognizer = AsyncMock()
        lines = iter(["Марк, вопрос", "фон"])

        class Mic:
            async def utterances(self, detector):
                for text in lines:
                    recognizer.transcribe.return_value = Transcript(text)
                    yield asyncio.get_running_loop().time(), AudioBuffer(bytes(2))

        respond = AsyncMock(return_value=False)
        await listen(Mic(), recognizer, respond)
        respond.assert_awaited_once_with("вопрос")

    async def test_check_mode_does_not_start_models_or_print_commands(self):
        class Microphone:
            sent = False

            async def utterances(self, detector):
                if not self.sent:
                    self.sent = True
                    yield 0, AudioBuffer(bytes(2))

        with (
            patch.object(stream_reply, "SoundDeviceAudioInput", Microphone),
            patch.object(stream_reply, "RussianRecognizer") as recognizer,
            patch.object(stream_reply, "QwenTTSWorkerClient") as tts,
            patch.object(stream_reply, "LlamaCppProvider") as llm,
            patch("builtins.print") as output,
        ):
            recognizer.return_value.transcribe = AsyncMock(return_value=Transcript("Марк, секрет"))
            await stream_reply.speak(None, "", "", "", check_wake=True)
            tts.assert_not_called()
            llm.assert_not_called()
            output.assert_any_call("Команда принята", flush=True)
            self.assertNotIn("секрет", str(output.call_args_list))

    async def test_long_command_is_split_without_losing_samples(self):
        recognizer = RussianRecognizer.__new__(RussianRecognizer)
        recognizer._recognizer = Mock()
        lengths = []

        def accept(rate, samples):
            self.assertEqual(rate, 16000)
            self.assertLessEqual(len(samples), rate * 12)
            lengths.append(len(samples))

        def create_stream():
            stream = Mock()
            stream.accept_waveform.side_effect = accept
            return stream

        recognizer._recognizer.create_stream.side_effect = create_stream
        texts = iter(["марк запомни", "", "поездка", "в мае"])

        def decode(stream):
            stream.result.text = next(texts)

        recognizer._recognizer.decode_stream.side_effect = decode
        result = await recognizer.transcribe(AudioBuffer(bytes(30 * 32000)))
        self.assertEqual(sum(lengths), 30 * 16000)
        self.assertEqual(result.text, "марк запомни поездка в мае")

    def test_missing_model(self):
        from pathlib import Path

        with self.assertRaisesRegex(FileNotFoundError, "setup_asr"):
            RussianRecognizer(Path(__file__).parent / "missing-model")

    async def test_microphone_vad_and_cleanup(self):
        closed = False

        @contextmanager
        def factory(*, callback, blocksize, **kwargs):
            nonlocal closed
            quiet = bytes(blocksize * 2)
            signal = b"\x00\x20" * blocksize
            for frame in [quiet] * 30 + [signal] * 15 + [quiet] * 35:
                callback(frame, blocksize, None, False)
            try:
                yield
            finally:
                closed = True

        microphone = SoundDeviceAudioInput(stream_factory=factory)
        ready = []
        detector = EnergyVAD()
        capture = microphone.utterances(detector, on_ready=lambda: ready.append(detector.calibrated))
        async with aclosing(capture) as segments:
            _, audio = await anext(segments)
            self.assertIn(b"\x00\x20" * 320, audio.data)
        self.assertTrue(closed)
        self.assertEqual(ready, [True])
