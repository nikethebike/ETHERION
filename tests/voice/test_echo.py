import unittest
from unittest.mock import patch

import numpy as np

from services.voice.src.echo import EchoSuppressor


def pcm(samples):
    return np.rint(samples).astype("<i2").tobytes()


class EchoTests(unittest.TestCase):
    def setUp(self):
        self.filter = EchoSuppressor()
        self.rng = np.random.default_rng(42)

    def test_silence_unrelated_and_expired_reference(self):
        speech = pcm(self.rng.normal(0, 1000, 320))
        self.assertEqual(self.filter.process(speech), speech)
        with patch("services.voice.src.echo.time.monotonic", return_value=1):
            self.filter.reference(bytes(640))
            self.assertEqual(self.filter.process(speech), speech)
            self.filter.reference(pcm(self.rng.normal(0, 2500, 320)))
            self.assertEqual(self.filter.process(speech), speech)
            self.filter.reference(speech)
        with patch("services.voice.src.echo.time.monotonic", return_value=2):
            self.assertEqual(self.filter.process(speech), speech)

    def test_two_delayed_paths_with_simultaneous_local_speech(self):
        speaker = self.rng.normal(0, 2000, 320 * 70)
        local = np.zeros_like(speaker)
        local[9600:16000] = self.rng.normal(0, 2000, 6400)
        echo = np.zeros_like(speaker)
        for delay, gain in [(2743, 0.55), (3652, -0.15)]:
            echo[delay:] += gain * speaker[:-delay]
        frames = []
        for start in range(0, len(speaker), 320):
            frame = slice(start, start + 320)
            self.filter.reference(pcm(speaker[frame]))
            frames.append(self.filter.process(pcm((echo + local)[frame])))
        output = np.frombuffer(b"".join(frames), "<i2")
        self.assertLess(np.std(output[4800:9600]), 3)
        self.assertLess(np.std((output - local)[9600:16000]), 10)
