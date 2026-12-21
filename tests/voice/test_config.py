import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services" / "voice" / "src"))

from config import VoiceConfig


class VoiceConfigTests(unittest.TestCase):

    def test_default_config_is_valid(self):
        VoiceConfig().validate()

    def test_default_audio_format(self):
        config = VoiceConfig()

        self.assertEqual(config.sample_rate_hz, 16000)
        self.assertEqual(config.channels, 1)
        self.assertEqual(config.sample_width_bytes, 2)

    def test_calculates_audio_sizes(self):
        config = VoiceConfig()

        self.assertEqual(config.bytes_per_second, 32000)
        self.assertEqual(config.chunk_size_bytes, 640)
        self.assertEqual(config.max_recording_bytes, 3_840_000)

    def test_rejects_boolean_integer_fields(self):
        fields = (
            "sample_rate_hz",
            "channels",
            "sample_width_bytes",
            "chunk_duration_ms",
            "max_recording_seconds",
            "audio_queue_max_chunks",
        )

        for field in fields:
            with self.subTest(field=field):
                config = VoiceConfig()
                object.__setattr__(config, field, True)

                with self.assertRaises(ValueError):
                    config.validate()

    def test_rejects_non_positive_integer_fields(self):
        fields = (
            "sample_rate_hz",
            "channels",
            "sample_width_bytes",
            "chunk_duration_ms",
            "max_recording_seconds",
            "audio_queue_max_chunks",
        )

        for field in fields:
            with self.subTest(field=field):
                config = VoiceConfig()
                object.__setattr__(config, field, 0)

                with self.assertRaises(ValueError):
                    config.validate()

    def test_rejects_unsupported_audio_format(self):
        with self.assertRaises(ValueError):
            VoiceConfig(sample_rate_hz=44100)

        with self.assertRaises(ValueError):
            VoiceConfig(channels=2)

        with self.assertRaises(ValueError):
            VoiceConfig(sample_width_bytes=4)

    def test_rejects_invalid_chunk_duration(self):
        for duration in (9, 101):
            with self.subTest(duration=duration):
                with self.assertRaises(ValueError):
                    VoiceConfig(chunk_duration_ms=duration)

    def test_rejects_excessive_recording_duration(self):
        with self.assertRaises(ValueError):
            VoiceConfig(max_recording_seconds=601)

    def test_rejects_excessive_queue_size(self):
        with self.assertRaises(ValueError):
            VoiceConfig(audio_queue_max_chunks=10001)


if __name__ == "__main__":
    unittest.main()
