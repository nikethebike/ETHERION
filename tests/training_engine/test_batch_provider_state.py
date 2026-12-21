import json
import sys
import tempfile
import unittest
import random

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "training" / "training_engine" / "src"))

from training_config import TrainingConfig
from data import BatchProvider


class BatchProviderStateTests(unittest.TestCase):

    def setUp(self):
        self.config = TrainingConfig()

    @staticmethod
    def write_dataset(path: Path, token: int) -> None:
        documents = [
            [2, token, 3],
            [2, token + 1, 3],
        ]

        with path.open("w", encoding="utf-8", newline="\n") as file:
            for input_ids in documents:
                record = {
                    "input_ids": input_ids,
                    "token_count": len(input_ids),
                }
                file.write(json.dumps(record) + "\n")

    def test_restores_next_training_batch(self):
        original = BatchProvider(self.config)

        original.get_batch("train")
        original.get_batch("validation")

        state = original.state_dict()

        expected_train = original.get_batch("train")
        expected_validation = original.get_batch("validation")

        restored = BatchProvider(self.config)
        restored.load_state_dict(state)

        actual_train = restored.get_batch("train")
        actual_validation = restored.get_batch("validation")

        self.assertTrue(
            (expected_train[0] == actual_train[0]).all().item()
        )
        self.assertTrue(
            (expected_validation[0] == actual_validation[0]).all().item()
        )

    def test_rejects_different_seed(self):
        original = BatchProvider(self.config)
        state = original.state_dict()

        different_config = TrainingConfig(seed=self.config.seed + 100)
        restored = BatchProvider(different_config)

        with self.assertRaises(ValueError):
            restored.load_state_dict(state)

    def test_rejects_changed_dataset_content(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            train_path = temp_path / "train.jsonl"
            validation_path = temp_path / "validation.jsonl"

            self.write_dataset(train_path, 4)
            self.write_dataset(validation_path, 10)

            config = TrainingConfig(
                train_path=train_path,
                validation_path=validation_path,
                device="cpu",
            )

            original = BatchProvider(config)
            state = original.state_dict()

            for dataset_path, token in (
                (train_path, 20),
                (validation_path, 30),
            ):
                with self.subTest(dataset=dataset_path.name):
                    self.write_dataset(dataset_path, token)

                    restored = BatchProvider(config)

                    with self.assertRaisesRegex(
                        ValueError,
                        "fingerprint mismatch",
                    ):
                        restored.load_state_dict(state)

                    # Restore the original dataset before the next check.
                    original_token = 4 if dataset_path == train_path else 10
                    self.write_dataset(dataset_path, original_token)

    def test_rejects_legacy_state_version(self):
        original = BatchProvider(self.config)
        state = original.state_dict()
        state["version"] = 1

        restored = BatchProvider(self.config)

        with self.assertRaisesRegex(
            ValueError,
            "Unsupported DataLoader state version",
        ):
            restored.load_state_dict(state)

    def test_rejects_invalid_validation_rng_without_partial_restore(self):
        original = BatchProvider(self.config)

        original.get_batch("train")
        original.get_batch("validation")

        state = original.state_dict()

        expected_train_state = original.train_rng.getstate()
        expected_validation_state = original.validation_rng.getstate()

        state["train_rng_state"] = random.Random(100).getstate()
        state["validation_rng_state"] = ("invalid",)

        with self.assertRaisesRegex(ValueError, "Invalid validation RNG state"):
            original.load_state_dict(state)

        self.assertEqual(
            original.train_rng.getstate(),
            expected_train_state,
        )
        self.assertEqual(
            original.validation_rng.getstate(),
            expected_validation_state,
        )

    def test_validate_state_dict_does_not_mutate_rng(self):
        provider = BatchProvider(self.config)

        provider.get_batch("train")
        provider.get_batch("validation")

        state = provider.state_dict()

        expected_train_state = provider.train_rng.getstate()
        expected_validation_state = provider.validation_rng.getstate()

        provider.validate_state_dict(state)

        self.assertEqual(
            provider.train_rng.getstate(),
            expected_train_state,
        )
        self.assertEqual(
            provider.validation_rng.getstate(),
            expected_validation_state,
        )



if __name__ == "__main__":
    unittest.main()