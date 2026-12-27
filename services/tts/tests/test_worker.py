import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from worker import TTSWorker


class TTSWorkerTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.output_path = Path(self.temp_dir.name) / "test.wav"
        self.output_path.write_bytes(b"test")

        self.normalized_path = (
            Path(self.temp_dir.name) / "test_16k_pcm16.wav"
        )

        self.engine = Mock()
        self.engine.loaded = False
        self.engine.generate.return_value = self.output_path

        self.profiles = {
            "etherion_male_02": Mock(),
            "eleonora_female_02": Mock(),
        }

        self.engine_patch = patch(
            "worker.TTSEngine",
            return_value=self.engine,
        )
        self.profiles_patch = patch(
            "worker.load_profiles",
            return_value=self.profiles,
        )
        self.normalizer_patch = patch(
            "worker.normalize_wav_to_16khz_pcm16",
            return_value=self.normalized_path,
        )

        self.engine_patch.start()
        self.profiles_patch.start()
        self.normalizer = self.normalizer_patch.start()

        self.addCleanup(self.engine_patch.stop)
        self.addCleanup(self.profiles_patch.stop)
        self.addCleanup(self.normalizer_patch.stop)
        self.addCleanup(self.temp_dir.cleanup)

        self.worker = TTSWorker()

    def test_prepare_loads_voice_without_generating_audio(self):
        response = self.worker.handle({"command": "prepare", "profile_id": "etherion_male_02"})
        self.engine.prepare.assert_called_once_with("etherion_male_02")
        self.engine.generate.assert_not_called()
        self.assertTrue(response["data"]["model_loaded"])

    def test_status_excludes_clone_without_sample(self):
        self.worker.profiles["clone"] = Mock(
            generation_method="voice_clone", audio_path=Path(self.temp_dir.name) / "missing.wav"
        )
        result = self.worker.handle({"command": "status"})
        self.assertNotIn("clone", result["data"]["available_profiles"])

    def test_status_returns_profiles_and_model_state(self):
        response = self.worker.handle({
            "command": "status",
            "request_id": "status-1",
        })

        self.assertTrue(response["success"])
        self.assertFalse(response["data"]["model_loaded"])
        self.assertEqual(
            response["data"]["available_profiles"],
            ["eleonora_female_02", "etherion_male_02"],
        )

    def test_stream_returns_ordered_packets_then_end_for_same_request(self):
        def send(text, profile, emit):
            emit(bytes([1, 2]))
            emit(bytes([3, 4]))

        self.engine.stream.side_effect = send
        self.worker.output = io.StringIO()
        end = self.worker.handle({
            "command": "stream", "request_id": "stream-1",
            "text": "Test", "profile_id": "etherion_male_02",
        })
        packets = [json.loads(line) for line in self.worker.output.getvalue().splitlines()]
        self.assertEqual([p["data"]["pcm"] for p in packets], ["AQI=", "AwQ="])
        self.assertTrue(all(p["request_id"] == "stream-1" for p in packets + [end]))
        self.assertEqual(end["data"], {"done": True})
        self.engine.generate.assert_not_called()

    def test_synthesize_uses_requested_profile(self):
        response = self.worker.handle({
            "command": "synthesize",
            "request_id": "synth-1",
            "text": "Привет.",
            "profile_id": "etherion_male_02",
        })

        self.assertTrue(response["success"])
        self.assertEqual(
            response["data"]["profile_id"],
            "etherion_male_02",
        )
        self.engine.generate.assert_called_once_with(
            "Привет.",
            "etherion_male_02",
        )

    def test_synthesize_returns_normalized_audio_path(self):
        response = self.worker.handle({
            "command": "synthesize",
            "text": "Привет.",
            "profile_id": "eleonora_female_02",
        })

        self.assertEqual(
            response["data"]["audio_path"],
            str(self.normalized_path.resolve()),
        )

        self.normalizer.assert_called_once_with(self.output_path)

    def test_normalization_receives_generated_audio(self):
        self.worker.handle({
            "command": "synthesize",
            "text": "Проверка.",
            "profile_id": "etherion_male_02",
        })

        self.engine.generate.assert_called_once()
        self.normalizer.assert_called_once_with(self.output_path)

    def test_unknown_profile_is_rejected(self):
        from tts_engine import TTSEngineError

        with self.assertRaises(TTSEngineError):
            self.worker.handle({
                "command": "synthesize",
                "text": "Привет.",
                "profile_id": "unknown",
            })

        self.engine.generate.assert_not_called()
        self.normalizer.assert_not_called()

    def test_shutdown_changes_worker_state(self):
        response = self.worker.handle({
            "command": "shutdown",
            "request_id": "shutdown-1",
        })

        self.assertTrue(response["success"])
        self.assertFalse(self.worker.running)

    def test_close_releases_engine(self):
        self.worker.close()
        self.engine.close.assert_called_once()


if __name__ == "__main__":
    unittest.main(verbosity=2)
