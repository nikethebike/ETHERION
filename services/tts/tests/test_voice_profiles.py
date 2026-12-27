import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from voice_profiles import (
    VoiceProfileError,
    get_profile,
    load_profiles,
)


class VoiceProfilesTests(unittest.TestCase):

    def test_loads_all_selected_profiles(self):
        profiles = load_profiles()

        self.assertEqual(len(profiles), 4)
        self.assertIn("etherion_male_02", profiles)
        self.assertIn("eleonora_female_02", profiles)
        self.assertIn("etherion_clone_01", profiles)

    def test_primary_uses_selected_recording(self):
        with patch("voice_profiles.DATA_DIR", Path.cwd()):
            primary = [p for p in load_profiles().values() if p.role == "primary_assistant"]
        self.assertEqual(len(primary), 1)
        profile = primary[0]
        self.assertEqual(profile.profile_id, "etherion_clone_02")
        self.assertEqual(profile.generation_method, "voice_clone")
        self.assertEqual(profile.audio_path, Path.cwd() / "voices/cloned/etherion_clone_test.wav")
        self.assertEqual(profile.sample_text, "Система готова к работе. Чем я могу вам помочь?")

    def test_profile_paths_use_configured_data_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            with patch("voice_profiles.DATA_DIR", root):
                profiles = load_profiles()
            for profile in profiles.values():
                with self.subTest(profile=profile.profile_id):
                    self.assertTrue(profile.audio_path.is_relative_to(root / "voices"))

    def test_get_profile_returns_correct_profile(self):
        profile = get_profile("eleonora_female_02")

        self.assertEqual(profile.name, "Элеонора")
        self.assertEqual(profile.gender, "female")

    def test_clone_profile_has_correct_configuration(self):
        profile = get_profile("etherion_clone_01")

        self.assertEqual(profile.generation_method, "voice_clone")
        self.assertEqual(
            profile.model,
            "Qwen/Qwen3-TTS-12Hz-0.6B-Base",
        )
        self.assertEqual(profile.language, "Russian")
        self.assertEqual(
            profile.sample_text,
            "Антон Ванко был Советским Физиком бежавшим в сша в 1963 году, "
            "однако, уже в 67-ом году он был обвинён в шпионаже и депортирован",
        )

    def test_voice_design_profiles_remain_unchanged(self):
        profiles = load_profiles()

        for profile_id in (
            "etherion_male_02",
            "eleonora_female_02",
        ):
            with self.subTest(profile=profile_id):
                self.assertEqual(
                    profiles[profile_id].generation_method,
                    "voice_design",
                )
                self.assertEqual(
                    profiles[profile_id].model,
                    "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign",
                )

    def test_unknown_profile_raises_error(self):
        with self.assertRaises(VoiceProfileError):
            get_profile("unknown_voice")

    def test_missing_profiles_directory_raises_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            missing_dir = Path(temp_dir) / "missing"

            with self.assertRaises(VoiceProfileError):
                load_profiles(missing_dir)

    def test_invalid_json_raises_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            profile_file = Path(temp_dir) / "broken.json"
            profile_file.write_text("{invalid json", encoding="utf-8")

            with self.assertRaises(VoiceProfileError):
                load_profiles(temp_dir)

    def test_missing_required_field_raises_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            profile_file = Path(temp_dir) / "incomplete.json"
            profile_file.write_text(
                json.dumps({"profile_id": "incomplete"}),
                encoding="utf-8",
            )

            with self.assertRaises(VoiceProfileError):
                load_profiles(temp_dir)

    def test_missing_audio_file_raises_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            profile = {
                "profile_id": "missing_audio",
                "name": "Missing Audio",
                "role": "test",
                "language": "Russian",
                "gender": "male",
                "model": "test-model",
                "generation_method": "voice_design",
                "audio_path": str(Path(temp_dir) / "missing.wav"),
                "sample_text": "Test",
                "voice_description": "Test voice",
            }

            profile_file = Path(temp_dir) / "missing_audio.json"
            profile_file.write_text(
                json.dumps(profile),
                encoding="utf-8",
            )

            with self.assertRaises(VoiceProfileError):
                load_profiles(temp_dir)

    def test_duplicate_profile_ids_raise_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            audio_file = Path(temp_dir) / "voice.wav"
            audio_file.write_bytes(b"test")

            profile = {
                "profile_id": "duplicate",
                "name": "Test",
                "role": "test",
                "language": "Russian",
                "gender": "male",
                "model": "test-model",
                "generation_method": "voice_design",
                "audio_path": str(audio_file),
                "sample_text": "Test",
                "voice_description": "Test voice",
            }

            for filename in ("first.json", "second.json"):
                (Path(temp_dir) / filename).write_text(
                    json.dumps(profile),
                    encoding="utf-8",
                )

            with self.assertRaises(VoiceProfileError):
                load_profiles(temp_dir)


if __name__ == "__main__":
    unittest.main(verbosity=2)
