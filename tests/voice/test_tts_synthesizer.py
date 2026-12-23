from __future__ import annotations

import tempfile
import wave
import unittest
from pathlib import Path
from unittest.mock import AsyncMock

from services.voice.src.tts_synthesizer import (
    QwenSpeechSynthesizer,
    TTSSynthesisError,
)
from services.voice.src.voice_types import AudioBuffer


class QwenSpeechSynthesizerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.audio_path = Path(self.temp_dir.name) / "generated.wav"
        self.client = AsyncMock()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def write_wav(
        self,
        *,
        channels: int = 1,
        sample_width: int = 2,
        sample_rate: int = 16_000,
        frames: bytes = b"\x01\x00" * 160,
    ) -> None:
        with wave.open(str(self.audio_path), "wb") as wav:
            wav.setnchannels(channels)
            wav.setsampwidth(sample_width)
            wav.setframerate(sample_rate)
            wav.writeframes(frames)

    async def test_synthesize_returns_audio_buffer(self) -> None:
        self.write_wav()

        self.client.synthesize.return_value = self.audio_path

        synthesizer = QwenSpeechSynthesizer(self.client)

        result = await synthesizer.synthesize("Привет, ETHERION!")

        self.assertIsInstance(result, AudioBuffer)
        self.assertEqual(result.sample_rate_hz, 16_000)
        self.assertEqual(result.channels, 1)
        self.assertEqual(result.sample_width_bytes, 2)
        self.assertEqual(result.data, b"\x01\x00" * 160)

        self.client.synthesize.assert_awaited_once_with(
            text="Привет, ETHERION!",
            profile_id="etherion_male_02",
        )

    async def test_custom_profile_is_used(self) -> None:
        self.write_wav()
        self.client.synthesize.return_value = self.audio_path

        synthesizer = QwenSpeechSynthesizer(
            self.client,
            profile_id="eleonora_female_02",
        )

        self.assertEqual(
            synthesizer.profile_id,
            "eleonora_female_02",
        )

        await synthesizer.synthesize("Тест")

        self.client.synthesize.assert_awaited_once_with(
            text="Тест",
            profile_id="eleonora_female_02",
        )

    async def test_rejects_empty_profile_id(self) -> None:
        with self.assertRaises(ValueError):
            QwenSpeechSynthesizer(self.client, profile_id=" ")

    async def test_rejects_stereo_audio(self) -> None:
        self.write_wav(channels=2, frames=b"\x01\x00" * 320)

        with self.assertRaises(TTSSynthesisError):
            QwenSpeechSynthesizer._read_audio(self.audio_path)

    async def test_rejects_unsupported_sample_width(self) -> None:
        self.write_wav(sample_width=1, frames=b"\x01" * 160)

        with self.assertRaises(TTSSynthesisError):
            QwenSpeechSynthesizer._read_audio(self.audio_path)

    async def test_rejects_wrong_sample_rate(self) -> None:
        self.write_wav(sample_rate=22_050)

        with self.assertRaises(TTSSynthesisError):
            QwenSpeechSynthesizer._read_audio(self.audio_path)

    async def test_rejects_empty_wav(self) -> None:
        self.write_wav(frames=b"")

        with self.assertRaises(TTSSynthesisError):
            QwenSpeechSynthesizer._read_audio(self.audio_path)

    async def test_rejects_corrupted_wav(self) -> None:
        self.audio_path.write_bytes(b"not a wav file")

        with self.assertRaises(TTSSynthesisError):
            QwenSpeechSynthesizer._read_audio(self.audio_path)

    async def test_rejects_missing_wav(self) -> None:
        with self.assertRaises(TTSSynthesisError):
            QwenSpeechSynthesizer._read_audio(
                self.audio_path / "missing.wav"
            )


if __name__ == "__main__":
    unittest.main()
