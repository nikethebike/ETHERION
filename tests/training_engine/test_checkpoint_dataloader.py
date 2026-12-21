import copy
import sys
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

import torch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(ROOT / "training" / "transformer" / "src"))
sys.path.insert(0, str(ROOT / "training" / "training_engine" / "src"))
import checkpoint as checkpoint_module

from config import TransformerConfig
from model import EtherionTransformer
from training_config import TrainingConfig
from data import BatchProvider
from checkpoint import save_checkpoint, load_checkpoint


class CheckpointDataLoaderIntegrationTests(unittest.TestCase):

    def test_checkpoint_restores_next_batch(self):
        training_config = TrainingConfig()

        model_config = TransformerConfig(
            vocab_size=training_config.vocab_size,
            block_size=training_config.block_size,
            n_layer=2,
            n_head=4,
            n_embd=128,
        )

        device = training_config.device

        model = EtherionTransformer(model_config).to(device)
        optimizer = __import__("torch").optim.AdamW(
            model.parameters(),
            lr=training_config.learning_rate,
        )

        provider = BatchProvider(training_config)

        provider.get_batch("train")
        provider.get_batch("validation")

        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "resume-test.pt"

            save_checkpoint(
                path=path,
                model=model,
                optimizer=optimizer,
                epoch=1,
                step=10,
                training_config=training_config,
                model_config=model_config,
                data_provider=provider,
            )

            expected_train = provider.get_batch("train")
            expected_validation = provider.get_batch("validation")

            restored_model = EtherionTransformer(model_config).to(device)

            restored_optimizer = __import__("torch").optim.AdamW(
                restored_model.parameters(),
                lr=training_config.learning_rate,
            )

            restored_provider = BatchProvider(training_config)

            metadata = load_checkpoint(
                path=path,
                model=restored_model,
                optimizer=restored_optimizer,
                device=device,
                data_provider=restored_provider,
            )

            actual_train = restored_provider.get_batch("train")
            actual_validation = restored_provider.get_batch("validation")

            self.assertTrue(
                (expected_train[0] == actual_train[0]).all().item()
            )

            self.assertTrue(
                (expected_validation[0] == actual_validation[0]).all().item()
            )

            self.assertEqual(metadata["epoch"], 1)
            self.assertEqual(metadata["step"], 10)

    def test_failed_restore_rolls_back_data_provider(self):
        training_config = TrainingConfig()

        model_config = TransformerConfig(
            vocab_size=training_config.vocab_size,
            block_size=training_config.block_size,
            n_layer=2,
            n_head=4,
            n_embd=128,
        )

        device = training_config.device

        model = EtherionTransformer(model_config).to(device)
        optimizer = torch.optim.AdamW(
            model.parameters(),
            lr=training_config.learning_rate,
        )
        provider = BatchProvider(training_config)

        def train_one_step():
            model.train()

            input_ids, targets = provider.get_batch("train")

            optimizer.zero_grad(set_to_none=True)

            _, loss = model(input_ids, targets)

            loss.backward()
            optimizer.step()

        # Создаём checkpoint с полноценным состоянием оптимизатора.
        train_one_step()

        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "rollback-test.pt"

            save_checkpoint(
                path=path,
                model=model,
                optimizer=optimizer,
                epoch=1,
                step=10,
                training_config=training_config,
                model_config=model_config,
                data_provider=provider,
            )

            # Изменяем все состояния после сохранения.
            train_one_step()
            provider.get_batch("validation")

            expected_model = {
                key: value.detach().clone()
                for key, value in model.state_dict().items()
            }

            expected_optimizer = copy.deepcopy(
                optimizer.state_dict()
            )

            expected_provider = copy.deepcopy(
                provider.state_dict()
            )

            original_restore = checkpoint_module._restore_rng_state
            calls = 0

            def fail_once(state):
                nonlocal calls
                calls += 1

                if calls == 1:
                    raise RuntimeError("Injected RNG restore failure")

                original_restore(state)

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
                        model=model,
                        optimizer=optimizer,
                        device=device,
                        restore_rng=True,
                        data_provider=provider,
                        training_config=training_config,
                        model_config=model_config,
                    )

            # Проверяем модель.
            for key, expected in expected_model.items():
                self.assertTrue(
                    torch.equal(model.state_dict()[key], expected),
                    f"Model rollback failed: {key}",
                )

            # Проверяем оптимизатор.
            actual_optimizer = optimizer.state_dict()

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

            # Проверяем оба RNG DataProvider.
            self.assertEqual(
                expected_provider,
                provider.state_dict(),
                "DataProvider rollback failed",
            )

            self.assertEqual(calls, 2)


if __name__ == "__main__":
    unittest.main()
