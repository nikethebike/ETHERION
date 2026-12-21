
from dataclasses import dataclass
from math import isfinite
from pathlib import Path


@dataclass
class TrainingConfig:
    train_path: Path = Path(
        "training/processed/encoded-smoke/train.tokens.jsonl"
    )

    validation_path: Path = Path(
        "training/processed/encoded-smoke/validation.tokens.jsonl"
    )

    batch_size: int = 2
    block_size: int = 128
    vocab_size: int = 391

    learning_rate: float = 3e-4
    weight_decay: float = 0.01
    gradient_clip: float = 1.0

    seed: int = 42
    device: str = "cuda"

    def validate(self) -> None:
        integer_fields = {
            "batch_size": self.batch_size,
            "block_size": self.block_size,
            "vocab_size": self.vocab_size,
            "seed": self.seed,
        }

        for name, value in integer_fields.items():
            if not isinstance(value, int) or isinstance(value, bool):
                raise ValueError(f"{name} must be an integer")

        for name in ("batch_size", "block_size", "vocab_size"):
            if integer_fields[name] <= 0:
                raise ValueError(f"{name} must be positive")

        if self.seed < 0:
            raise ValueError("seed cannot be negative")

        numeric_fields = {
            "learning_rate": self.learning_rate,
            "weight_decay": self.weight_decay,
            "gradient_clip": self.gradient_clip,
        }

        for name, value in numeric_fields.items():
            if (
                not isinstance(value, (int, float))
                or isinstance(value, bool)
                or not isfinite(value)
            ):
                raise ValueError(f"{name} must be a finite number")

        if self.learning_rate <= 0:
            raise ValueError("learning_rate must be positive")

        if self.weight_decay < 0:
            raise ValueError("weight_decay cannot be negative")

        if self.gradient_clip <= 0:
            raise ValueError("gradient_clip must be positive")

        if self.device not in ("cuda", "cpu"):
            raise ValueError("device must be cuda or cpu")

        if not isinstance(self.train_path, Path):
            raise ValueError("train_path must be a Path")

        if not isinstance(self.validation_path, Path):
            raise ValueError("validation_path must be a Path")
