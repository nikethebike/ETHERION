
from __future__ import annotations

import hashlib
import json
import random

from pathlib import Path

import torch

from training_config import TrainingConfig


DATA_PROVIDER_STATE_VERSION = 2


def _load_token_dataset_with_hash(
    path: Path,
    vocab_size: int,
) -> tuple[list[list[int]], str]:

    if not path.is_file():
        raise FileNotFoundError(f"Dataset not found: {path}")

    documents = []
    dataset_hash = hashlib.sha256()

    with path.open("rb") as file:
        for line_number, raw_line in enumerate(file, start=1):
            dataset_hash.update(raw_line)

            try:
                line = raw_line.decode("utf-8")
            except UnicodeDecodeError as error:
                raise ValueError(
                    f"{path.name}:{line_number}: Invalid UTF-8"
                ) from error

            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"{path.name}:{line_number}: Invalid JSON"
                ) from error

            if not isinstance(record, dict):
                raise ValueError(
                    f"{path.name}:{line_number}: Expected JSON object"
                )

            input_ids = record.get("input_ids")
            token_count = record.get("token_count")

            if not isinstance(input_ids, list) or len(input_ids) < 2:
                raise ValueError(
                    f"{path.name}:{line_number}: Invalid input_ids"
                )

            if (
                not isinstance(token_count, int)
                or isinstance(token_count, bool)
                or token_count != len(input_ids)
            ):
                raise ValueError(
                    f"{path.name}:{line_number}: token_count mismatch"
                )

            for token_id in input_ids:
                if (
                    not isinstance(token_id, int)
                    or isinstance(token_id, bool)
                    or not 0 <= token_id < vocab_size
                ):
                    raise ValueError(
                        f"{path.name}:{line_number}: Invalid token ID"
                    )

            if input_ids[0] != 2 or input_ids[-1] != 3:
                raise ValueError(
                    f"{path.name}:{line_number}: "
                    "Document must start with BOS and end with EOS"
                )

            documents.append(input_ids)

    if not documents:
        raise ValueError(f"Dataset is empty: {path}")

    return documents, dataset_hash.hexdigest()


def load_token_dataset(
    path: Path,
    vocab_size: int,
) -> list[list[int]]:
    documents, _ = _load_token_dataset_with_hash(path, vocab_size)
    return documents


class BatchProvider:

    def __init__(self, config: TrainingConfig):
        config.validate()
        self.config = config

        (
            self.train_documents,
            self.train_dataset_sha256,
        ) = _load_token_dataset_with_hash(
            config.train_path,
            config.vocab_size,
        )

        (
            self.validation_documents,
            self.validation_dataset_sha256,
        ) = _load_token_dataset_with_hash(
            config.validation_path,
            config.vocab_size,
        )

        self.train_rng = random.Random(config.seed)
        self.validation_rng = random.Random(config.seed + 1)

        if config.device == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("CUDA requested but unavailable")

        self.device = torch.device(config.device)

    def get_batch(
        self,
        split: str = "train",
    ) -> tuple[torch.Tensor, torch.Tensor]:

        if split == "train":
            documents = self.train_documents
            rng = self.train_rng
        elif split == "validation":
            documents = self.validation_documents
            rng = self.validation_rng
        else:
            raise ValueError(
                "split must be 'train' or 'validation'"
            )

        batch_size = min(self.config.batch_size, len(documents))
        selected = rng.sample(documents, batch_size)

        sequence_length = min(
            self.config.block_size,
            min(len(document) for document in selected),
        )

        sequences = []

        for document in selected:
            max_start = len(document) - sequence_length
            start = rng.randint(0, max_start)

            sequence = document[
                start:start + sequence_length
            ]

            sequences.append(sequence)

        input_ids = torch.tensor(
            sequences,
            dtype=torch.long,
            device=self.device,
        )

        targets = input_ids.clone()

        return input_ids, targets

    def state_dict(self) -> dict:
        return {
            "version": DATA_PROVIDER_STATE_VERSION,
            "seed": self.config.seed,
            "train_documents": len(self.train_documents),
            "validation_documents": len(self.validation_documents),
            "train_dataset_sha256": self.train_dataset_sha256,
            "validation_dataset_sha256": self.validation_dataset_sha256,
            "train_rng_state": self.train_rng.getstate(),
            "validation_rng_state": self.validation_rng.getstate(),
        }

    def validate_state_dict(self, state: dict) -> None:
        if not isinstance(state, dict):
            raise TypeError("DataLoader state must be a dictionary")

        version = state.get("version")
        if (
            not isinstance(version, int)
            or isinstance(version, bool)
            or version != DATA_PROVIDER_STATE_VERSION
        ):
            raise ValueError("Unsupported DataLoader state version")

        seed = state.get("seed")
        if (
            not isinstance(seed, int)
            or isinstance(seed, bool)
            or seed != self.config.seed
        ):
            raise ValueError("DataLoader seed mismatch")

        for key, expected in (
            ("train_documents", len(self.train_documents)),
            ("validation_documents", len(self.validation_documents)),
        ):
            value = state.get(key)

            if (
                not isinstance(value, int)
                or isinstance(value, bool)
                or value != expected
            ):
                raise ValueError(f"{key} mismatch")

        if state.get("train_dataset_sha256") != self.train_dataset_sha256:
            raise ValueError("Training dataset fingerprint mismatch")

        if (
            state.get("validation_dataset_sha256")
            != self.validation_dataset_sha256
        ):
            raise ValueError("Validation dataset fingerprint mismatch")

        if "train_rng_state" not in state:
            raise ValueError("Missing train RNG state")

        if "validation_rng_state" not in state:
            raise ValueError("Missing validation RNG state")

        # Validate both RNG states without modifying the live generators.
        train_probe = random.Random()
        validation_probe = random.Random()

        try:
            train_probe.setstate(state["train_rng_state"])
        except (TypeError, ValueError) as error:
            raise ValueError("Invalid train RNG state") from error

        try:
            validation_probe.setstate(state["validation_rng_state"])
        except (TypeError, ValueError) as error:
            raise ValueError("Invalid validation RNG state") from error

    def load_state_dict(self, state: dict) -> None:
        self.validate_state_dict(state)

        self.train_rng.setstate(state["train_rng_state"])
        self.validation_rng.setstate(state["validation_rng_state"])

    def get_dataset_stats(self) -> dict:
        return {
            "train_documents": len(self.train_documents),
            "validation_documents": len(self.validation_documents),
            "train_tokens": sum(
                len(document) for document in self.train_documents
            ),
            "validation_tokens": sum(
                len(document) for document in self.validation_documents
            ),
        }
