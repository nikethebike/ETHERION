
import sys
import unittest
from pathlib import Path
from dataclasses import FrozenInstanceError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services" / "voice" / "src"))

from voice_types import AudioBuffer, Transcript


class AudioBufferTests(unittest.TestCase):

    def test_valid_audio_buffer(self):
        audio = AudioBuffer(data=bytes(640))

        self.assertEqual(audio.duration_seconds, 0.02)

    def test_rejects_empty_audio(self):
        with self.assertRaises(ValueError):
            AudioBuffer(data=b"")

    def test_rejects_non_bytes_audio(self):
        with self.assertRaises(ValueError):
            AudioBuffer(data="not audio")

    def test_rejects_unsupported_audio_format(self):
        invalid_buffers = (
            {"sample_rate_hz": 44100},
            {"channels": 2},
            {"sample_width_bytes": 4},
        )

        for params in invalid_buffers:
            with self.subTest(params=params):
                with self.assertRaises(ValueError):
                    AudioBuffer(data=bytes(640), **params)

    def test_rejects_incomplete_sample(self):
        with self.assertRaises(ValueError):
            AudioBuffer(data=b"\x00")

    def test_rejects_boolean_sample_rate(self):
        with self.assertRaises(ValueError):
            AudioBuffer(data=bytes(640), sample_rate_hz=True)

    def test_rejects_non_positive_format_fields(self):
        invalid_buffers = (
            {"sample_rate_hz": 0},
            {"channels": 0},
            {"sample_width_bytes": 0},
        )

        for params in invalid_buffers:
            with self.subTest(params=params):
                with self.assertRaises(ValueError):
                    AudioBuffer(data=bytes(640), **params)

    def test_audio_buffer_is_immutable(self):
        audio = AudioBuffer(data=bytes(640))

        with self.assertRaises(FrozenInstanceError):
            audio.data = bytes(320)


class TranscriptTests(unittest.TestCase):

    def test_valid_transcript(self):
        transcript = Transcript(
            text="Привет, Эфирион.",
            language="ru",
            confidence=0.98,
        )

        self.assertEqual(transcript.text, "Привет, Эфирион.")
        self.assertEqual(transcript.language, "ru")
        self.assertEqual(transcript.confidence, 0.98)
        self.assertTrue(transcript.is_final)

    def test_rejects_empty_text(self):
        for value in ("", "   "):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    Transcript(text=value)

    def test_rejects_invalid_confidence(self):
        invalid_values = (
            -0.1,
            1.1,
            float("nan"),
            float("inf"),
            float("-inf"),
            True,
        )

        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    Transcript(
                        text="Привет",
                        confidence=value,
                    )

    def test_rejects_invalid_language(self):
        for value in ("", "   "):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    Transcript(
                        text="Привет",
                        language=value,
                    )

    def test_rejects_non_boolean_is_final(self):
        with self.assertRaises(ValueError):
            Transcript(
                text="Привет",
                is_final=1,
            )

    def test_transcript_is_immutable(self):
        transcript = Transcript(text="Привет")

        with self.assertRaises(FrozenInstanceError):
            transcript.text = "Пока"


if __name__ == "__main__":
    unittest.main()
