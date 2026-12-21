import copy
import random
import sys
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(ROOT / "training" / "transformer" / "src"))
sys.path.insert(0, str(ROOT / "training" / "training_engine" / "src"))

from config import TransformerConfig
from model import EtherionTransformer
from training_config import TrainingConfig
from checkpoint import save_checkpoint, load_checkpoint
import checkpoint as checkpoint_module


class CheckpointTests(unittest.TestCase):

    def setUp(self):
        torch.manual_seed(42)
        random.seed(42)
        np.random.seed(42)

        self.device = torch.device(
            "cuda" if torch.cuda.is_available() else "cpu"
        )

        self.training_config = TrainingConfig(
            device=self.device.type
        )

        self.model_config = TransformerConfig(
            vocab_size=self.training_config.vocab_size,
            block_size=self.training_config.block_size,
            n_layer=2,
            n_head=4,
            n_embd=128,
            dropout=0.1,
        )

        self.model = EtherionTransformer(
            self.model_config
        ).to(self.device)

        self.optimizer = torch.optim.AdamW(
            self.model.parameters(),
            lr=self.training_config.learning_rate,
            weight_decay=self.training_config.weight_decay,
        )

        def train_one_step(self):
            self.model.train()

        input_ids = torch.randint(
            0,
            self.training_config.vocab_size,
            (2, 32),
            device=self.device,
        )

        self.optimizer.zero_grad(set_to_none=True)

        _, loss = self.model(input_ids, input_ids)

        loss.backward()
        self.optimizer.step()

    def train_one_step(self):
        self.model.train()

        input_ids = torch.randint(
            0,
            self.training_config.vocab_size,
            (2, 32),
            device=self.device,
        )

        self.optimizer.zero_grad(set_to_none=True)

        _, loss = self.model(input_ids, input_ids)

        loss.backward()
        self.optimizer.step()

    def create_checkpoint_file(self, path: Path) -> dict:
        save_checkpoint(
            path=path,
            model=self.model,
            optimizer=self.optimizer,
            epoch=1,
            step=10,
            training_config=self.training_config,
            model_config=self.model_config,
            extra={"test": "checkpoint"},
        )

        return torch.load(
            path,
            map_location="cpu",
            weights_only=False,
        )


    def test_checkpoint_restores_model_and_optimizer(self):

        self.train_one_step()

        expected_model = {
            key: value.detach().clone()
            for key, value in self.model.state_dict().items()
        }

        expected_optimizer = self.optimizer.state_dict()

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.pt"

            save_checkpoint(
                path=path,
                model=self.model,
                optimizer=self.optimizer,
                epoch=2,
                step=15,
                training_config=self.training_config,
                model_config=self.model_config,
                extra={"test": "checkpoint"},
            )

            self.assertTrue(path.is_file())

            with torch.no_grad():
                for parameter in self.model.parameters():
                    parameter.add_(1.0)

            metadata = load_checkpoint(
                path=path,
                model=self.model,
                optimizer=self.optimizer,
                device=self.device,
            )

        for key, expected in expected_model.items():
            self.assertTrue(
                torch.equal(
                    self.model.state_dict()[key],
                    expected,
                ),
                f"Model parameter was not restored: {key}",
            )

        restored_optimizer = self.optimizer.state_dict()

        self.assertEqual(
            expected_optimizer["param_groups"],
            restored_optimizer["param_groups"],
        )

        self.assertEqual(
            expected_optimizer["state"].keys(),
            restored_optimizer["state"].keys(),
        )

        for parameter_id, expected_state in expected_optimizer["state"].items():
            actual_state = restored_optimizer["state"][parameter_id]

            for key, expected_value in expected_state.items():
                actual_value = actual_state[key]

                if isinstance(expected_value, torch.Tensor):
                    self.assertTrue(
                        torch.equal(actual_value, expected_value),
                        f"Optimizer state mismatch: {key}",
                    )
                else:
                    self.assertEqual(actual_value, expected_value)

        self.assertEqual(metadata["epoch"], 2)
        self.assertEqual(metadata["step"], 15)
        self.assertEqual(metadata["extra"]["test"], "checkpoint")

    def test_checkpoint_restores_random_states(self):

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rng.pt"

            save_checkpoint(
                path,
                self.model,
                self.optimizer,
                epoch=0,
                step=0,
            )

            expected_python = random.random()
            expected_numpy = np.random.random()
            expected_torch = torch.rand(4, device=self.device)

            random.random()
            np.random.random()
            torch.rand(4, device=self.device)

            load_checkpoint(
                path,
                self.model,
                self.optimizer,
                device=self.device,
            )

            self.assertEqual(random.random(), expected_python)
            self.assertEqual(np.random.random(), expected_numpy)

            actual_torch = torch.rand(4, device=self.device)

            self.assertTrue(
                torch.equal(actual_torch, expected_torch)
            )

    def test_save_rejects_boolean_progress(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.pt"

            with self.assertRaisesRegex(ValueError, "Invalid checkpoint epoch"):
                save_checkpoint(
                    path, self.model, self.optimizer,
                    epoch=True, step=0,
                )

            with self.assertRaisesRegex(ValueError, "Invalid checkpoint step"):
                save_checkpoint(
                    path, self.model, self.optimizer,
                    epoch=0, step=False,
                )



    def test_load_rejects_boolean_progress(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.pt"
            checkpoint = self.create_checkpoint_file(path)

            checkpoint["epoch"] = True
            torch.save(checkpoint, path)

            with self.assertRaisesRegex(ValueError, "Invalid checkpoint epoch"):
                load_checkpoint(path, self.model, self.optimizer)

    def test_rejects_training_config_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.pt"
            self.create_checkpoint_file(path)

            changed_config = TrainingConfig(
                device=self.device.type,
                learning_rate=self.training_config.learning_rate * 2,
            )

            with self.assertRaisesRegex(ValueError, "TrainingConfig mismatch"):
                load_checkpoint(
                    path,
                    self.model,
                    self.optimizer,
                    training_config=changed_config,
                    model_config=self.model_config,
                )

        def test_save_rejects_boolean_progress(self):
                            with tempfile.TemporaryDirectory() as directory:
                                path = Path(directory) / "invalid.pt"

                            with self.assertRaisesRegex(ValueError, "Invalid checkpoint epoch"):
                                save_checkpoint(
                                    path, self.model, self.optimizer,
                                    epoch=True, step=0,
                                )

                            with self.assertRaisesRegex(ValueError, "Invalid checkpoint step"):
                                save_checkpoint(
                                    path, self.model, self.optimizer,
                                    epoch=0, step=False,
                                )

    def test_rejects_model_config_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model-config.pt"
            self.create_checkpoint_file(path)

            changed_config = TransformerConfig(
                vocab_size=self.model_config.vocab_size,
                block_size=self.model_config.block_size,
                n_layer=self.model_config.n_layer + 1,
                n_head=self.model_config.n_head,
                n_embd=self.model_config.n_embd,
                dropout=self.model_config.dropout,
            )

            with self.assertRaisesRegex(ValueError, "TransformerConfig mismatch"):
                load_checkpoint(
                    path,
                    self.model,
                    self.optimizer,
                    training_config=self.training_config,
                    model_config=changed_config,
                )

    def test_rejects_invalid_rng_without_mutating_model(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid-rng.pt"
            checkpoint = self.create_checkpoint_file(path)

            checkpoint["rng_state"]["python"] = ("invalid",)
            torch.save(checkpoint, path)

            expected_model = {
                key: value.detach().clone()
                for key, value in self.model.state_dict().items()
            }

            with self.assertRaisesRegex(ValueError, "Invalid Python RNG state"):
                load_checkpoint(
                    path,
                    self.model,
                    self.optimizer,
                    restore_rng=True,
                )

            for key, expected in expected_model.items():
                self.assertTrue(
                    torch.equal(self.model.state_dict()[key], expected),
                    f"Model changed after invalid RNG: {key}",
                )

    def test_rejects_invalid_optimizer_without_mutating_model(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid-optimizer.pt"
            checkpoint = self.create_checkpoint_file(path)

            checkpoint["optimizer_state_dict"] = []
            torch.save(checkpoint, path)

            expected_model = {
                key: value.detach().clone()
                for key, value in self.model.state_dict().items()
            }

            with self.assertRaisesRegex(ValueError, "Invalid optimizer state"):
                load_checkpoint(
                    path,
                    self.model,
                    self.optimizer,
                )

            for key, expected in expected_model.items():
                self.assertTrue(
                    torch.equal(self.model.state_dict()[key], expected),
                    f"Model changed after invalid optimizer: {key}",
                )

    def test_failed_rng_restore_rolls_back_model_and_optimizer(self):
        # Создаём checkpoint с первым состоянием модели.
        self.train_one_step()

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rollback.pt"

            save_checkpoint(
                path=path,
                model=self.model,
                optimizer=self.optimizer,
                epoch=1,
                step=10,
                training_config=self.training_config,
                model_config=self.model_config,
            )

            # Изменяем модель и оптимизатор после сохранения.
            self.train_one_step()

            expected_model = {
                key: value.detach().clone()
                for key, value in self.model.state_dict().items()
            }

            expected_optimizer = copy.deepcopy(
                self.optimizer.state_dict()
            )

            original_restore = checkpoint_module._restore_rng_state
            calls = 0

            def fail_once(state):
                nonlocal calls
                calls += 1

                if calls == 1:
                    raise RuntimeError("Injected RNG restore failure")

                original_restore(state)

            # Первый вызов имитирует сбой загрузки RNG.
            # Второй должен успешно восстановить прежнее RNG-состояние.
            with patch.object(
                checkpoint_module,
                "_restore_rng_state",
                side_effect=fail_once,
            ):
                with self.assertRaisesRegex(
                    RuntimeError,
                    "Injected RNG restore failure",
                ):
                    load_checkpoint(
                        path=path,
                        model=self.model,
                        optimizer=self.optimizer,
                        device=self.device,
                        restore_rng=True,
                    )

            # Проверяем, что модель вернулась к состоянию до загрузки.
            for key, expected in expected_model.items():
                self.assertTrue(
                    torch.equal(
                        self.model.state_dict()[key],
                        expected,
                    ),
                    f"Model rollback failed: {key}",
                )

            # Проверяем восстановление оптимизатора.
            actual_optimizer = self.optimizer.state_dict()

            self.assertEqual(
                expected_optimizer["param_groups"],
                actual_optimizer["param_groups"],
            )

            self.assertEqual(
                expected_optimizer["state"].keys(),
                actual_optimizer["state"].keys(),
            )

            for parameter_id, expected_state in (
                expected_optimizer["state"].items()
            ):
                actual_state = actual_optimizer["state"][parameter_id]

                for key, expected_value in expected_state.items():
                    actual_value = actual_state[key]

                    if isinstance(expected_value, torch.Tensor):
                        self.assertTrue(
                            torch.equal(actual_value, expected_value),
                            f"Optimizer rollback failed: {key}",
                        )
                    else:
                        self.assertEqual(actual_value, expected_value)

            self.assertEqual(calls, 2)

    def test_rollback_continues_after_model_restore_failure(self):
        self.train_one_step()

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rollback-failure.pt"

            save_checkpoint(
                path=path,
                model=self.model,
                optimizer=self.optimizer,
                epoch=1,
                step=10,
                training_config=self.training_config,
                model_config=self.model_config,
            )

            self.train_one_step()

            expected_optimizer = copy.deepcopy(
                self.optimizer.state_dict()
            )

            original_restore_rng = checkpoint_module._restore_rng_state
            original_load_state_dict = torch.nn.Module.load_state_dict

            rng_calls = 0
            model_calls = 0

            def fail_rng_once(state):
                nonlocal rng_calls
                rng_calls += 1

                if rng_calls == 1:
                    raise RuntimeError("Injected RNG failure")

                original_restore_rng(state)

            def fail_model_rollback(
                model,
                state_dict,
                *args,
                **kwargs,
            ):
                nonlocal model_calls

                if model is self.model:
                    model_calls += 1

                    if model_calls == 2:
                        raise RuntimeError(
                            "Injected model rollback failure"
                        )

                return original_load_state_dict(
                    model,
                    state_dict,
                    *args,
                    **kwargs,
                )

            with (
                patch.object(
                    checkpoint_module,
                    "_restore_rng_state",
                    side_effect=fail_rng_once,
                ),
                patch.object(
                    torch.nn.Module,
                    "load_state_dict",
                    new=fail_model_rollback,
                ),
            ):
                with self.assertRaises(ExceptionGroup) as context:
                    load_checkpoint(
                        path=path,
                        model=self.model,
                        optimizer=self.optimizer,
                        device=self.device,
                        restore_rng=True,
                    )

            errors = context.exception.exceptions

            self.assertEqual(len(errors), 2)
            self.assertRegex(str(errors[0]), "Injected RNG failure")
            self.assertRegex(
                str(errors[1]),
                "Injected model rollback failure",
            )

            actual_optimizer = self.optimizer.state_dict()

            self.assertEqual(
                expected_optimizer["param_groups"],
                actual_optimizer["param_groups"],
            )
            self.assertEqual(
                expected_optimizer["state"].keys(),
                actual_optimizer["state"].keys(),
            )

            for parameter_id, expected_state in (
                expected_optimizer["state"].items()
            ):
                actual_state = actual_optimizer["state"][parameter_id]

                for key, expected_value in expected_state.items():
                    actual_value = actual_state[key]

                    if isinstance(expected_value, torch.Tensor):
                        self.assertTrue(
                            torch.equal(actual_value, expected_value),
                            f"Optimizer rollback failed: {key}",
                        )
                    else:
                        self.assertEqual(actual_value, expected_value)

            self.assertEqual(model_calls, 2)
            self.assertEqual(rng_calls, 2)
    def test_missing_checkpoint_raises_error(self):

        with self.assertRaises(FileNotFoundError):
            load_checkpoint(
                Path("missing-checkpoint.pt"),
                self.model,
                self.optimizer,
                device=self.device,
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
