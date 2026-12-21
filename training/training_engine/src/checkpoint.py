
from __future__ import annotations

import copy
import os
import random
import tempfile

from pathlib import Path
from typing import Any

import numpy as np
import torch


CHECKPOINT_VERSION = 1


def _normalize_config_value(value: Any) -> Any:
    if isinstance(value, Path):
        return str(value)

    if isinstance(value, dict):
        return {
            key: _normalize_config_value(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [_normalize_config_value(item) for item in value]

    return value


def _config_to_dict(config: Any) -> dict | None:
    if config is None:
        return None

    if hasattr(config, "__dataclass_fields__"):
        from dataclasses import asdict
        result = asdict(config)
    elif isinstance(config, dict):
        result = dict(config)
    else:
        raise TypeError("Config must be a dataclass or dictionary")

    return _normalize_config_value(result)


def _validate_progress_value(value: Any, name: str) -> None:
    if (
        not isinstance(value, int)
        or isinstance(value, bool)
        or value < 0
    ):
        raise ValueError(f"Invalid checkpoint {name}")


def _capture_rng_state() -> dict:
    return {
        "python": random.getstate(),
        "numpy": np.random.get_state(),
        "torch": torch.get_rng_state(),
        "cuda": (
            torch.cuda.get_rng_state_all()
            if torch.cuda.is_available()
            else None
        ),
    }


def _validate_rng_state(state: Any) -> None:
    if not isinstance(state, dict):
        raise ValueError("Invalid RNG state structure")

    required = {"python", "numpy", "torch", "cuda"}

    if set(state) != required:
        raise ValueError("Invalid RNG state keys")

    try:
        python_rng = random.Random()
        python_rng.setstate(state["python"])
    except Exception as exc:
        raise ValueError("Invalid Python RNG state") from exc

    try:
        numpy_rng = np.random.RandomState()
        numpy_rng.set_state(state["numpy"])
    except Exception as exc:
        raise ValueError("Invalid NumPy RNG state") from exc

    torch_state = state["torch"]

    if (
        not isinstance(torch_state, torch.Tensor)
        or torch_state.dtype != torch.uint8
        or torch_state.ndim != 1
    ):
        raise ValueError("Invalid PyTorch CPU RNG state")

    try:
        generator = torch.Generator(device="cpu")
        generator.set_state(torch_state.cpu())
    except Exception as exc:
        raise ValueError("Invalid PyTorch CPU RNG state") from exc

    cuda_state = state["cuda"]

    if cuda_state is None:
        return

    if not isinstance(cuda_state, (list, tuple)):
        raise ValueError("Invalid CUDA RNG state structure")

    if not torch.cuda.is_available():
        raise ValueError(
            "Checkpoint contains CUDA RNG state, but CUDA is unavailable"
        )

    if len(cuda_state) != torch.cuda.device_count():
        raise ValueError(
            "CUDA device count mismatch in checkpoint RNG state"
        )

    for index, item in enumerate(cuda_state):
        if (
            not isinstance(item, torch.Tensor)
            or item.dtype != torch.uint8
            or item.ndim != 1
        ):
            raise ValueError(
                f"Invalid CUDA RNG state for device {index}"
            )

        try:
            generator = torch.Generator(device=f"cuda:{index}")
            generator.set_state(item.cpu())
        except Exception as exc:
            raise ValueError(
                f"Invalid CUDA RNG state for device {index}"
            ) from exc


def _restore_rng_state(state: dict) -> None:
    random.setstate(state["python"])
    np.random.set_state(state["numpy"])
    torch.set_rng_state(state["torch"].cpu())

    cuda_state = state["cuda"]

    if cuda_state is not None:
        torch.cuda.set_rng_state_all(
            [item.cpu() for item in cuda_state]
        )


def _validate_checkpoint_structure(checkpoint: Any) -> None:
    if not isinstance(checkpoint, dict):
        raise ValueError("Invalid checkpoint structure")

    if checkpoint.get("checkpoint_version") != CHECKPOINT_VERSION:
        raise ValueError(
            "Unsupported checkpoint version: "
            f"{checkpoint.get('checkpoint_version')}"
        )

    required = {
        "checkpoint_version",
        "model_state_dict",
        "optimizer_state_dict",
        "epoch",
        "step",
        "training_config",
        "model_config",
        "rng_state",
        "extra",
        "data_provider_state",
    }

    missing = required.difference(checkpoint)

    if missing:
        raise ValueError(
            f"Checkpoint is missing: {sorted(missing)}"
        )

    _validate_progress_value(checkpoint["epoch"], "epoch")
    _validate_progress_value(checkpoint["step"], "step")

    if not isinstance(checkpoint["model_state_dict"], dict):
        raise ValueError("Invalid model state structure")

    if not isinstance(checkpoint["optimizer_state_dict"], dict):
        raise ValueError("Invalid optimizer state structure")

    if not isinstance(checkpoint["extra"], dict):
        raise ValueError("Invalid checkpoint extra metadata")

    for key in ("training_config", "model_config"):
        value = checkpoint[key]

        if value is not None and not isinstance(value, dict):
            raise ValueError(f"Invalid {key} structure")

    _validate_rng_state(checkpoint["rng_state"])


def _validate_config_match(
    saved_config: dict | None,
    current_config: Any,
    name: str,
) -> None:
    if current_config is None:
        return

    expected = _config_to_dict(current_config)

    if saved_config != expected:
        raise ValueError(
            f"{name} mismatch between checkpoint and current run"
        )


def _validate_model_state(
    model: torch.nn.Module,
    state: dict,
) -> None:
    try:
        candidate = copy.deepcopy(model)
        candidate.load_state_dict(state, strict=True)
    except Exception as exc:
        raise ValueError("Invalid model state in checkpoint") from exc


def _validate_optimizer_state(
    optimizer: torch.optim.Optimizer | None,
    state: dict,
) -> None:
    if optimizer is None:
        return

    try:
        candidate = copy.deepcopy(optimizer)
        candidate.load_state_dict(state)
    except Exception as exc:
        raise ValueError("Invalid optimizer state in checkpoint") from exc


def save_checkpoint(
    path: Path,
    model: torch.nn.Module,
    optimizer: torch.optim.Optimizer,
    epoch: int,
    step: int,
    training_config: Any = None,
    model_config: Any = None,
    extra: dict | None = None,
    data_provider: Any = None,
) -> None:

    _validate_progress_value(epoch, "epoch")
    _validate_progress_value(step, "step")

    if extra is not None and not isinstance(extra, dict):
        raise TypeError("extra must be a dictionary")

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    checkpoint = {
        "checkpoint_version": CHECKPOINT_VERSION,
        "model_state_dict": model.state_dict(),
        "optimizer_state_dict": optimizer.state_dict(),
        "epoch": epoch,
        "step": step,
        "training_config": _config_to_dict(training_config),
        "model_config": _config_to_dict(model_config),
        "rng_state": _capture_rng_state(),
        "extra": extra if extra is not None else {},
        "data_provider_state": (
            data_provider.state_dict()
            if data_provider is not None
            else None
        ),
    }

    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:

            temporary_path = Path(temporary_file.name)

            torch.save(checkpoint, temporary_file)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())

        os.replace(temporary_path, path)

    except Exception:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
        raise


def load_checkpoint(
    path: Path,
    model: torch.nn.Module,
    optimizer: torch.optim.Optimizer | None = None,
    device: torch.device | str = "cpu",
    restore_rng: bool = True,
    data_provider: Any = None,
    training_config: Any = None,
    model_config: Any = None,
) -> dict:

    path = Path(path)

    if not path.is_file():
        raise FileNotFoundError(f"Checkpoint not found: {path}")

    # Only load checkpoints created and trusted by this application.
    checkpoint = torch.load(
        path,
        map_location="cpu",
        weights_only=False,
    )

    _validate_checkpoint_structure(checkpoint)

    _validate_config_match(
        checkpoint["training_config"],
        training_config,
        "TrainingConfig",
    )

    _validate_config_match(
        checkpoint["model_config"],
        model_config,
        "TransformerConfig",
    )

    _validate_model_state(
        model,
        checkpoint["model_state_dict"],
    )

    _validate_optimizer_state(
        optimizer,
        checkpoint["optimizer_state_dict"],
    )

    provider_state = checkpoint["data_provider_state"]

    if data_provider is not None:
        if provider_state is None:
            raise ValueError(
                "Checkpoint does not contain DataLoader state"
            )

        data_provider.validate_state_dict(provider_state)

    if not isinstance(restore_rng, bool):
        raise TypeError("restore_rng must be a boolean")

    # Capture rollback snapshots before changing any live component.
    previous_model = copy.deepcopy(model.state_dict())

    previous_optimizer = (
        copy.deepcopy(optimizer.state_dict())
        if optimizer is not None
        else None
    )

    previous_provider = (
        copy.deepcopy(data_provider.state_dict())
        if data_provider is not None
        else None
    )

    previous_rng = _capture_rng_state() if restore_rng else None

    try:
        model.load_state_dict(
            checkpoint["model_state_dict"],
            strict=True,
        )

        if optimizer is not None:
            optimizer.load_state_dict(
                checkpoint["optimizer_state_dict"]
            )

        if data_provider is not None:
            data_provider.load_state_dict(provider_state)

        if restore_rng:
            _restore_rng_state(checkpoint["rng_state"])

    except Exception as original_error:
        rollback_errors = []

        try:
            model.load_state_dict(
                previous_model,
                strict=True,
            )
        except Exception as exc:
            rollback_errors.append(exc)

        if optimizer is not None:
            try:
                optimizer.load_state_dict(previous_optimizer)
            except Exception as exc:
                rollback_errors.append(exc)

        if data_provider is not None:
            try:
                data_provider.load_state_dict(previous_provider)
            except Exception as exc:
                rollback_errors.append(exc)

        if restore_rng:
            try:
                _restore_rng_state(previous_rng)
            except Exception as exc:
                rollback_errors.append(exc)

        if rollback_errors:
            raise ExceptionGroup(
                "Checkpoint restoration failed and rollback was incomplete",
                [
                    original_error,
                    *rollback_errors,
                ],
            ) from original_error

        raise

    return {
        "epoch": checkpoint["epoch"],
        "step": checkpoint["step"],
        "training_config": checkpoint["training_config"],
        "model_config": checkpoint["model_config"],
        "extra": checkpoint["extra"],
    }