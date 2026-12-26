import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
import soundfile as sf

from tts_engine import TTSEngine, TTSEngineError


class TTSEngineTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.output_dir = Path(self.temp_dir.name)

        self.fake_model = Mock()
        self.fake_model.generate_voice_design.return_value = (
            [np.zeros(2400, dtype=np.float32)],
            24000,
        )

        self.loader_patch = patch(
            "tts_engine.Qwen3TTSModel.from_pretrained",
            return_value=self.fake_model,
        )
        self.cuda_patch = patch(
            "tts_engine.torch.cuda.is_available",
            return_value=True,
        )
        self.empty_cache_patch = patch(
            "tts_engine.torch.cuda.empty_cache",
        )

        self.mock_loader = self.loader_patch.start()
        self.mock_cuda = self.cuda_patch.start()
        self.mock_empty_cache = self.empty_cache_patch.start()

        self.addCleanup(self.loader_patch.stop)
        self.addCleanup(self.cuda_patch.stop)
        self.addCleanup(self.empty_cache_patch.stop)

        self.engine = TTSEngine(output_dir=self.output_dir)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_generate_creates_valid_wav(self):
        output = self.engine.generate(
            "Тестовая фраза.",
            "etherion_male_02",
        )

        self.assertTrue(output.is_file())
        self.assertGreater(output.stat().st_size, 44)

        audio_info = sf.info(output)
        self.assertEqual(audio_info.samplerate, 24000)
        self.assertEqual(audio_info.channels, 1)

    def test_model_is_loaded_only_once(self):
        self.engine.generate(
            "Первая фраза.",
            "etherion_male_02",
        )
        self.engine.generate(
            "Вторая фраза.",
            "eleonora_female_02",
        )

        self.mock_loader.assert_called_once()
        self.assertEqual(
            self.fake_model.generate_voice_design.call_count,
            2,
        )

    def test_empty_text_is_rejected(self):
        with self.assertRaises(TTSEngineError):
            self.engine.generate("", "etherion_male_02")

        self.mock_loader.assert_not_called()

    def test_unknown_profile_is_rejected(self):
        with self.assertRaises(TTSEngineError):
            self.engine.generate("Тест.", "unknown_profile")

        self.mock_loader.assert_not_called()

    def test_text_over_5000_characters_is_rejected(self):
        with self.assertRaises(TTSEngineError):
            self.engine.generate(
                "А" * 5001,
                "etherion_male_02",
            )

        self.mock_loader.assert_not_called()

    def test_close_releases_model_reference(self):
        self.engine.load("test-model")

        self.assertTrue(self.engine.loaded)

        self.engine.close()

        self.assertFalse(self.engine.loaded)
        self.mock_empty_cache.assert_called_once()

    def test_cuda_unavailable_is_reported(self):
        self.mock_cuda.stop()
        unavailable_patch = patch(
            "tts_engine.torch.cuda.is_available",
            return_value=False,
        )
        unavailable_patch.start()
        self.addCleanup(unavailable_patch.stop)

        with self.assertRaises(TTSEngineError):
            self.engine.generate(
                "Тест.",
                "etherion_male_02",
            )

        self.mock_loader.assert_not_called()

    def test_context_manager_closes_engine(self):
        with self.engine as engine:
            engine.generate(
                "Контекстный тест.",
                "etherion_male_02",
            )
            self.assertTrue(engine.loaded)

        self.assertFalse(self.engine.loaded)


if __name__ == "__main__":
    unittest.main(verbosity=2)
