
import json
import sys
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

import torch

ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(ROOT / "training" / "transformer" / "src"))
sys.path.insert(0, str(ROOT / "training" / "training_engine" / "src"))

import train as train_module

from training_config import TrainingConfig


class TrainingResumeIntegrationTests(unittest.TestCase):

    def _write_dataset(self, path: Path) -> None:
        documents = [
            [2, 10, 11, 12, 13, 14, 15, 16, 17, 3],
            [2, 18, 19, 20, 21, 22, 23, 24, 25, 3],
        ]

        with path.open("w", encoding="utf-8") as file:
            for index, input_ids in enumerate(documents, start=1):
                record = {
                    "input_ids": input_ids,
                    "token_count": len(input_ids),
                    "source": f"test-document-{index}",
                }
                file.write(json.dumps(record) + "\n")

    def _write_run_config(
        self,
        path: Path,
        checkpoint_path: Path,
        max_steps: int,
    ) -> None:
        config = {
            "epochs": 1,
            "steps_per_epoch": 2,
            "validation_steps": 1,
            "checkpoint_interval": 1,
            "checkpoint_path": str(checkpoint_path),
            "log_interval": 1,
            "max_steps": max_steps,
        }

        path.write_text(
            json.dumps(config, indent=2),
            encoding="utf-8",
        )

    def test_training_can_resume_from_checkpoint(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)

            train_path = temp / "train.jsonl"
            validation_path = temp / "validation.jsonl"
            checkpoint_path = temp / "latest.pt"

            first_config_path = temp / "first-run.json"
            second_config_path = temp / "resume-run.json"

            self._write_dataset(train_path)
            self._write_dataset(validation_path)

            training_config = TrainingConfig(
                train_path=train_path,
                validation_path=validation_path,
                batch_size=2,
                block_size=8,
                vocab_size=391,
                device="cpu",
            )

            # Первый запуск: обучаемся до шага 1.
            self._write_run_config(
                first_config_path,
                checkpoint_path,
                max_steps=1,
            )

            train_module.STOP_REQUESTED = False

            with (
                patch.object(
                    train_module,
                    "TrainingConfig",
                    return_value=training_config,
                ),
                patch.object(
                    train_module.signal,
                    "signal",
                ),
                patch.object(
                    sys,
                    "argv",
                    [
                        "train.py",
                        "--config",
                        str(first_config_path),
                    ],
                ),
            ):
                train_module.main()

            self.assertTrue(checkpoint_path.is_file())

            first_checkpoint = torch.load(
                checkpoint_path,
                map_location="cpu",
                weights_only=False,
            )

            self.assertEqual(first_checkpoint["step"], 1)

            # Второй запуск: продолжаем до шага 2.
            self._write_run_config(
                second_config_path,
                checkpoint_path,
                max_steps=2,
            )

            train_module.STOP_REQUESTED = False

            with (
                patch.object(
                    train_module,
                    "TrainingConfig",
                    return_value=training_config,
                ),
                patch.object(
                    train_module.signal,
                    "signal",
                ),
                patch.object(
                    sys,
                    "argv",
                    [
                        "train.py",
                        "--config",
                        str(second_config_path),
                        "--resume",
                    ],
                ),
            ):
                train_module.main()

            final_checkpoint = torch.load(
                checkpoint_path,
                map_location="cpu",
                weights_only=False,
            )

            self.assertEqual(final_checkpoint["step"], 2)

            self.assertEqual(
                final_checkpoint["extra"]["run_config"]["max_steps"],
                2,
            )


if __name__ == "__main__":
    unittest.main()
