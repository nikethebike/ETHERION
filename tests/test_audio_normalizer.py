import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

from audio_normalizer import normalize_wav_to_16khz_pcm16


class AudioNormalizerTests(unittest.TestCase):

    def test_resamples_24khz_to_16khz_pcm16_mono(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "test_signal.wav"

            sample_rate = 24000
            duration = 1.0
            time = np.arange(
                int(sample_rate * duration),
                dtype=np.float32,
            ) / sample_rate

            signal = 0.5 * np.sin(2 * np.pi * 440 * time)

            sf.write(
                source,
                signal,
                sample_rate,
                subtype="PCM_16",
            )

            output = normalize_wav_to_16khz_pcm16(source)
            info = sf.info(output)

            self.assertTrue(output.is_file())
            self.assertEqual(info.samplerate, 16000)
            self.assertEqual(info.channels, 1)
            self.assertEqual(info.subtype, "PCM_16")
            self.assertEqual(info.frames, 16000)
            self.assertTrue(source.is_file())

    def test_output_is_separate_from_source(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source.wav"

            sf.write(
                source,
                np.zeros(24000, dtype=np.float32),
                24000,
                subtype="PCM_16",
            )

            output = normalize_wav_to_16khz_pcm16(source)

            self.assertNotEqual(source.resolve(), output.resolve())
            self.assertEqual(source.name, "source.wav")
            self.assertEqual(output.name, "source_16k_pcm16.wav")


if __name__ == "__main__":
    unittest.main()
