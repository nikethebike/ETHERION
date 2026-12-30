from dataclasses import replace
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
import soundfile as sf
import torch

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
        self.fake_model.generate_voice_clone.return_value = (
            [np.zeros(3600, dtype=np.float32)],
            24000,
        )

        offline = patch("tts_engine.HF_HUB_OFFLINE", False)
        offline.start()
        self.addCleanup(offline.stop)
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

        self.reference = self.output_dir / "reference.wav.fixture"
        self.reference.touch()
        self.engine._profiles["etherion_clone_01"] = replace(
            self.engine._profiles["etherion_clone_01"], audio_path=self.reference
        )

    def test_missing_clone_reference_does_not_block_design(self):
        self.reference.unlink()
        with self.assertRaisesRegex(TTSEngineError, "Missing voice clone reference"):
            self.engine.generate("Test", "etherion_clone_01")
        self.mock_loader.assert_not_called()
        self.engine.generate("Test", "etherion_male_02")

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

    @patch("tts_engine.HF_HUB_OFFLINE", True)
    @patch("tts_engine.snapshot_download", return_value="cached-model")
    def test_offline_load_forbids_tokenizer_download(self, snapshot):
        self.engine.load("test-model")
        snapshot.assert_called_once_with(repo_id="test-model", local_files_only=True)
        self.assertEqual(self.mock_loader.call_args.args[0], "cached-model")
        self.assertTrue(self.mock_loader.call_args.kwargs["local_files_only"])

    def test_voice_design_uses_fp16(self):
        self.engine.generate(
            "Тест VoiceDesign.",
            "etherion_male_02",
        )

        self.assertEqual(
            self.mock_loader.call_args.kwargs["dtype"],
            torch.float16,
        )
        self.fake_model.generate_voice_design.assert_called_once()

    def test_primary_clone_stream_uses_reference_and_skips_design_hook(self):
        profile = self.engine._profiles["etherion_clone_02"]
        self.engine._profiles[profile.profile_id] = replace(profile, audio_path=self.reference)
        packets = []
        self.engine.stream("Проверка.", profile.profile_id, packets.append)
        self.fake_model.create_voice_clone_prompt.assert_called_once_with(
            ref_audio=str(self.reference), ref_text=profile.sample_text,
        )
        self.fake_model.generate_voice_design.assert_not_called()
        self.fake_model.model.talker.register_forward_hook.assert_not_called()
        self.assertEqual(len(b"".join(packets)), 4800)

    def test_missing_primary_reference_does_not_substitute_another_voice(self):
        profile = self.engine._profiles["etherion_clone_02"]
        self.engine._profiles[profile.profile_id] = replace(
            profile, audio_path=self.output_dir / "missing.wav"
        )
        with self.assertRaisesRegex(TTSEngineError, "Missing voice clone reference"):
            self.engine.prepare(profile.profile_id)
        self.mock_loader.assert_not_called()

    def test_russian_prompt_prepared_for_both_generation_methods(self):
        for profile, generate in (("etherion_clone_01", self.fake_model.generate_voice_clone),
                                  ("etherion_male_02", self.fake_model.generate_voice_design)):
            self.engine.generate("Каталог МКС 12000", profile)
            self.assertEqual(generate.call_args.kwargs["text"], "КаталОг эм ка эс двенадцать тысяч")

    def test_voice_clone_uses_fp32(self):
        self.engine.generate(
            "Тест клонирования.",
            "etherion_clone_01",
        )

        self.assertEqual(
            self.mock_loader.call_args.kwargs["dtype"],
            torch.float32,
        )
        self.fake_model.generate_voice_clone.assert_called_once()

    def test_voice_clone_passes_reference_audio_and_transcript(self):
        profile = self.engine._profiles["etherion_clone_01"]

        self.engine.generate(
            "Проверка клонированного голоса.",
            "etherion_clone_01",
        )

        self.fake_model.create_voice_clone_prompt.assert_called_once_with(
            ref_audio=str(profile.audio_path), ref_text=profile.sample_text,
        )
        kwargs = self.fake_model.generate_voice_clone.call_args.kwargs
        self.assertIs(kwargs["voice_clone_prompt"], self.fake_model.create_voice_clone_prompt.return_value)
        self.assertEqual(kwargs["language"], profile.language)
        # 31 characters allow 15.5 s, rounded up to 194 frames plus two.
        self.assertEqual(kwargs["max_new_tokens"], 196)

    def test_short_clone_has_a_bounded_token_budget(self):
        self.engine.generate("Hello", "etherion_clone_01")
        self.assertEqual(self.fake_model.generate_voice_clone.call_args.kwargs["max_new_tokens"], 190)

    def test_reference_is_reused_until_changed_or_closed(self):
        for _ in range(2):
            self.engine.generate("Hello", "etherion_clone_01")
        self.fake_model.create_voice_clone_prompt.assert_called_once()
        self.reference.write_bytes(b"new")
        self.engine.generate("Hello", "etherion_clone_01")
        self.assertEqual(self.fake_model.create_voice_clone_prompt.call_count, 2)
        self.engine.close()
        self.assertIsNone(self.engine._clone_prompt)

    def test_voice_clone_rejects_abnormally_long_audio(self):
        self.fake_model.generate_voice_clone.return_value = (
            [np.zeros(24000 * 60, dtype=np.float32)],
            24000,
        )

        with self.assertRaisesRegex(
            TTSEngineError,
            "abnormally long audio",
        ):
            self.engine.generate(
                "Привет.",
                "etherion_clone_01",
            )

        generated_files = list(self.output_dir.glob("*.wav"))
        self.assertEqual(generated_files, [])

    def test_voice_clone_creates_valid_wav(self):
        output = self.engine.generate(
            "Тест клонированного WAV.",
            "etherion_clone_01",
        )

        self.assertTrue(output.is_file())
        self.assertGreater(output.stat().st_size, 44)

        audio_info = sf.info(output)
        self.assertEqual(audio_info.samplerate, 24000)
        self.assertEqual(audio_info.channels, 1)

    def test_model_is_loaded_only_once_for_voice_design_profiles(self):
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

    def test_switching_generation_methods_reloads_model(self):
        self.engine.generate(
            "Голос по описанию.",
            "etherion_male_02",
        )
        self.engine.generate(
            "Клонированный голос.",
            "etherion_clone_01",
        )

        self.assertEqual(self.mock_loader.call_count, 2)

        first_call = self.mock_loader.call_args_list[0]
        second_call = self.mock_loader.call_args_list[1]

        self.assertEqual(
            first_call.kwargs["dtype"],
            torch.float16,
        )
        self.assertEqual(
            second_call.kwargs["dtype"],
            torch.float32,
        )

        self.assertEqual(
            self.fake_model.generate_voice_design.call_count,
            1,
        )
        self.assertEqual(
            self.fake_model.generate_voice_clone.call_count,
            1,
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
        self.assertIsNone(self.engine._model_id)
        self.assertIsNone(self.engine._model_dtype)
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
