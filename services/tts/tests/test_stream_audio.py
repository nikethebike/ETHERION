import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import torch

from stream_audio import AudioChunks, pcm16


class StreamAudioTests(unittest.TestCase):
    def test_prefix_and_tail_do_not_drop_or_duplicate_samples(self):
        for frames in (5, 18, 35, 65, 305):
            with self.subTest(frames=frames):
                # Simulate the causal decoder with exact per-frame samples.
                samples = np.linspace(-0.7, 0.7, frames * 1920, dtype=np.float32)
                model = Mock()
                model.speech_tokenizer.decode.side_effect = lambda items: (
                    [samples[:len(items[0]["audio_codes"]) * 1920]], 24000
                )
                packets = []
                sink = AudioChunks(model, packets.append)
                sink.collect(None, None, SimpleNamespace(hidden_states=(None,)))
                for i in range(frames):
                    frame = torch.full((1, 16), i)
                    sink.collect(None, None, SimpleNamespace(hidden_states=(frame,)))
                    if i == 17:
                        self.assertEqual(len(packets), 1)
                sink.finish(samples, 24000)
                self.assertEqual(b"".join(packets), pcm16(samples, 24000))
                self.assertTrue(all(0 < len(block) <= 16 * 2560 for block in packets))

    def test_invalid_wave_is_rejected(self):
        for wave, rate in ((np.array([np.nan]), 24000), (np.zeros(1), 44100)):
            with self.assertRaises(ValueError):
                pcm16(wave, rate)
