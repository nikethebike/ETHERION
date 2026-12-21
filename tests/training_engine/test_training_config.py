
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "training" / "training_engine" / "src"))

from training_config import TrainingConfig


class TrainingConfigTests(unittest.TestCase):

    def test_default_config_is_valid(self):
        TrainingConfig().validate()

    def test_rejects_boolean_integer_fields(self):
        for field in (
            "batch_size",
            "block_size",
            "vocab_size",
            "seed",
        ):
            with self.subTest(field=field):
                config = TrainingConfig()
                setattr(config, field, True)

                with self.assertRaises(ValueError):
                    config.validate()

    def test_rejects_non_positive_dimensions(self):
        for field in ("batch_size", "block_size", "vocab_size"):
            with self.subTest(field=field):
                config = TrainingConfig()
                setattr(config, field, 0)

                with self.assertRaises(ValueError):
                    config.validate()

    def test_rejects_negative_seed(self):
        config = TrainingConfig(seed=-1)

        with self.assertRaises(ValueError):
            config.validate()

    def test_rejects_non_finite_numeric_values(self):
        invalid_values = (float("nan"), float("inf"), float("-inf"))

        for value in invalid_values:
            for field in (
                "learning_rate",
                "weight_decay",
                "gradient_clip",
            ):
                with self.subTest(field=field, value=value):
                    config = TrainingConfig()
                    setattr(config, field, value)

                    with self.assertRaises(ValueError):
                        config.validate()

    def test_rejects_invalid_learning_rate(self):
        for value in (0, -0.1):
            with self.subTest(value=value):
                config = TrainingConfig(learning_rate=value)

                with self.assertRaises(ValueError):
                    config.validate()

    def test_rejects_invalid_weight_decay(self):
        config = TrainingConfig(weight_decay=-0.1)

        with self.assertRaises(ValueError):
            config.validate()

    def test_rejects_invalid_gradient_clip(self):
        config = TrainingConfig(gradient_clip=0)

        with self.assertRaises(ValueError):
            config.validate()

    def test_rejects_invalid_device(self):
        config = TrainingConfig(device="tpu")

        with self.assertRaises(ValueError):
            config.validate()


if __name__ == "__main__":
    unittest.main()
