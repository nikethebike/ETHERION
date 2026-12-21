import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import sounddevice as sd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from services.voice.src.audio_input import (
    AudioCaptureError,
    AudioInputDeviceError,
    SoundDeviceAudioInput,
)
from services.voice.src.config import VoiceConfig


class FakeInputStream:
    def __init__(
        self,
        *,
        callback,
        blocksize,
        overflow=False,
        **kwargs,
    ):
        self.callback = callback
        self.blocksize = blocksize
        self.overflow = overflow
        self.stopped = False

    def __enter__(self):
        status = SimpleNamespace(input_overflow=self.overflow)
        chunk = b"\x01\x00" * self.blocksize

        for _ in range(100):
            result = self.callback(
                chunk,
                self.blocksize,
                None,
                status,
            )

            if result in (sd.CallbackStop, sd.CallbackAbort):
                break

        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def stop(self):
        self.stopped = True


class AudioInputTests(unittest.IsolatedAsyncioTestCase):

    async def test_captures_audio_into_pcm_buffer(self):
        input_device = SoundDeviceAudioInput(
            config=VoiceConfig(),
            device_id=1,
            stream_factory=FakeInputStream,
        )

        audio = await input_device.capture(1)

        self.assertEqual(len(audio.data), 32_000)
        self.assertEqual(audio.sample_rate_hz, 16_000)
        self.assertEqual(audio.channels, 1)
        self.assertEqual(audio.sample_width_bytes, 2)
        self.assertEqual(audio.duration_seconds, 1.0)

    async def test_rejects_zero_duration(self):
        input_device = SoundDeviceAudioInput(
            stream_factory=FakeInputStream,
        )

        with self.assertRaises(ValueError):
            await input_device.capture(0)

    async def test_rejects_boolean_duration(self):
        input_device = SoundDeviceAudioInput(
            stream_factory=FakeInputStream,
        )

        with self.assertRaises(ValueError):
            await input_device.capture(True)

    async def test_rejects_duration_above_configured_limit(self):
        input_device = SoundDeviceAudioInput(
            config=VoiceConfig(max_recording_seconds=2),
            stream_factory=FakeInputStream,
        )

        with self.assertRaises(ValueError):
            await input_device.capture(3)

    async def test_reports_input_overflow(self):
        def overflow_stream(**kwargs):
            return FakeInputStream(overflow=True, **kwargs)

        input_device = SoundDeviceAudioInput(
            stream_factory=overflow_stream,
        )

        with self.assertRaisesRegex(
            AudioCaptureError,
            "overflowed",
        ):
            await input_device.capture(1)

    async def test_reports_device_open_error(self):
        def failing_stream(**kwargs):
            raise RuntimeError("Device unavailable")

        input_device = SoundDeviceAudioInput(
            stream_factory=failing_stream,
        )

        with self.assertRaises(AudioInputDeviceError):
            await input_device.capture(1)


if __name__ == "__main__":
    unittest.main()
