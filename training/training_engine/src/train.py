from __future__ import annotations

import argparse
import json
import signal
import sys
import time

from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[3]

sys.path.insert(0, str(ROOT / "training" / "transformer" / "src"))
sys.path.insert(0, str(ROOT / "training" / "training_engine" / "src"))

from config import TransformerConfig
from model import EtherionTransformer
from training_config import TrainingConfig
from data import BatchProvider
from checkpoint import save_checkpoint, load_checkpoint


STOP_REQUESTED = False


def request_stop(signum, frame):
    global STOP_REQUESTED
    STOP_REQUESTED = True
    print("\nStop requested. Saving after the current training step...")


def load_run_config(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"Run config not found: {path}")

    with path.open("r", encoding="utf-8-sig") as file:
        config = json.load(file)

    required = (
        "epochs",
        "steps_per_epoch",
        "validation_steps",
        "checkpoint_interval",
        "checkpoint_path",
        "log_interval",
        "max_steps",
    )

    for key in required:
        if key not in config:
            raise ValueError(f"Missing run config field: {key}")

    for key in (
        "epochs",
        "steps_per_epoch",
        "validation_steps",
        "checkpoint_interval",
        "log_interval",
    ):
        value = config[key]
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise ValueError(f"{key} must be a positive integer")

    max_steps = config["max_steps"]
    if max_steps is not None:
        if not isinstance(max_steps, int) or isinstance(max_steps, bool) or max_steps <= 0:
            raise ValueError("max_steps must be null or a positive integer")

    if not isinstance(config["checkpoint_path"], str) or not config["checkpoint_path"].strip():
        raise ValueError("checkpoint_path must be a non-empty string")

    return config

def validate_resume_run_config(
    saved_config: dict,
    current_config: dict,
    global_step: int,
) -> None:
    if not isinstance(saved_config, dict):
        raise ValueError("Invalid run_config in checkpoint")

    required = (
        "epochs",
        "steps_per_epoch",
        "validation_steps",
        "max_steps",
    )

    for key in required:
        if key not in saved_config:
            raise ValueError(
                f"Missing {key} in checkpoint run_config"
            )

    immutable_fields = (
        "epochs",
        "steps_per_epoch",
        "validation_steps",
    )

    for key in immutable_fields:
        if saved_config[key] != current_config[key]:
            raise ValueError(
                f"Cannot change {key} when resuming training: "
                f"checkpoint={saved_config[key]}, "
                f"current={current_config[key]}"
            )

    saved_max_steps = saved_config["max_steps"]
    current_max_steps = current_config["max_steps"]

    if (
        saved_max_steps is not None
        and current_max_steps is not None
        and current_max_steps < saved_max_steps
    ):
        raise ValueError(
            "max_steps cannot be reduced when resuming training"
        )

    if current_max_steps is not None and global_step >= current_max_steps:
        raise ValueError(
            "Current max_steps must exceed the checkpoint global_step"
        )


def evaluate(model, data, steps: int) -> float:
    model.eval()
    losses = []

    with torch.no_grad():
        for _ in range(steps):
            input_ids, targets = data.get_batch("validation")
            _, loss = model(input_ids, targets)

            if loss is None or not torch.isfinite(loss):
                raise RuntimeError("Invalid validation loss")

            losses.append(loss.item())

    model.train()
    return sum(losses) / len(losses)


def main():
    global STOP_REQUESTED

    parser = argparse.ArgumentParser(
        description="ETHERION Training Engine"
    )
    parser.add_argument(
        "--config",
        type=Path,
        required=True,
        help="Path to training run JSON config",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from the configured checkpoint",
    )
    args = parser.parse_args()

    run_config = load_run_config(args.config)
    checkpoint_path = Path(run_config["checkpoint_path"])

    training_config = TrainingConfig()
    training_config.validate()

    data = BatchProvider(training_config)

    model_config = TransformerConfig(
        vocab_size=training_config.vocab_size,
        block_size=training_config.block_size,
        n_layer=2,
        n_head=4,
        n_embd=128,
        dropout=0.1,
    )

    torch.manual_seed(training_config.seed)

    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(training_config.seed)

    model = EtherionTransformer(model_config).to(data.device)

    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=training_config.learning_rate,
        weight_decay=training_config.weight_decay,
    )

    start_epoch = 0
    epoch_step = 0
    global_step = 0

    if args.resume:
        metadata = load_checkpoint(
            path=checkpoint_path,
            model=model,
            optimizer=optimizer,
            device=data.device,
            restore_rng=True,
            data_provider=data,
            training_config=training_config,
            model_config=model_config,
        )

        start_epoch = metadata["epoch"]
        global_step = metadata["step"]

        saved_run_config = metadata.get("extra", {}).get("run_config")

        validate_resume_run_config(
            saved_config=saved_run_config,
            current_config=run_config,
            global_step=global_step,
        )

        epoch_step = metadata.get("extra", {}).get("epoch_step", 0)

        if (
            not isinstance(epoch_step, int)
            or isinstance(epoch_step, bool)
            or not 0 <= epoch_step <= run_config["steps_per_epoch"]
        ):
            raise ValueError("Invalid epoch_step in checkpoint")
        print(f"Resuming from epoch {start_epoch + 1}")
        print(f"Position in epoch: {epoch_step}/{run_config['steps_per_epoch']}")
        print(f"Global step: {global_step}")

    elif checkpoint_path.exists():
        print(
            "Existing checkpoint found. "
            "It will not be overwritten unless training starts explicitly."
        )
        raise FileExistsError(
            f"Checkpoint already exists: {checkpoint_path}. "
            "Use --resume or choose another checkpoint path."
        )

    if (
        run_config["max_steps"] is not None
        and global_step >= run_config["max_steps"]
    ):
        print("Configured max_steps already reached.")
        return

    if start_epoch > run_config["epochs"]:
        raise ValueError("Checkpoint epoch exceeds configured epochs")

    if start_epoch == run_config["epochs"]:
        print("Training is already complete.")
        return

    signal.signal(signal.SIGINT, request_stop)

    print()
    print("ETHERION TRAINING ENGINE v0.2")
    print("=" * 56)
    print(f"Device: {data.device}")
    print(f"Parameters: {model.count_parameters():,}")
    print(f"Dataset: {data.get_dataset_stats()}")
    print(f"Epochs: {run_config['epochs']}")
    print(f"Steps per epoch: {run_config['steps_per_epoch']}")
    print()

    model.train()
    training_started = time.perf_counter()
    last_log_time = training_started
    recent_tokens = 0

    for epoch in range(start_epoch, run_config["epochs"]):
        first_step = epoch_step if epoch == start_epoch else 0

        print(f"\nEpoch {epoch + 1}/{run_config['epochs']}")

        for step_in_epoch in range(first_step, run_config["steps_per_epoch"]):
            step_started = time.perf_counter()

            input_ids, targets = data.get_batch("train")

            optimizer.zero_grad(set_to_none=True)

            _, loss = model(input_ids, targets)

            if loss is None or not torch.isfinite(loss):
                raise RuntimeError("Invalid training loss")

            loss.backward()

            gradient_norm = torch.nn.utils.clip_grad_norm_(
                model.parameters(),
                training_config.gradient_clip,
            )

            if not torch.isfinite(gradient_norm):
                raise RuntimeError("Invalid gradient norm")

            optimizer.step()

            global_step += 1
            epoch_step = step_in_epoch + 1
            recent_tokens += input_ids.numel()

            step_duration = time.perf_counter() - step_started

            if global_step % run_config["log_interval"] == 0:
                elapsed = max(time.perf_counter() - last_log_time, 1e-9)
                tokens_per_second = recent_tokens / elapsed

                print(
                    f"Step {global_step:05d} | "
                    f"Epoch step {epoch_step:03d}/"
                    f"{run_config['steps_per_epoch']} | "
                    f"Loss {loss.item():.4f} | "
                    f"Grad {float(gradient_norm):.3f} | "
                    f"Tokens/s {tokens_per_second:.1f} | "
                    f"Step time {step_duration:.3f}s"
                )

                recent_tokens = 0
                last_log_time = time.perf_counter()

            epoch_finished = epoch_step >= run_config["steps_per_epoch"]

            if (
                global_step % run_config["checkpoint_interval"] == 0
                and not epoch_finished
            ):
                save_checkpoint(
                    path=checkpoint_path,
                    model=model,
                    optimizer=optimizer,
                    epoch=epoch,
                    step=global_step,
                    training_config=training_config,
                    model_config=model_config,
                    data_provider=data,
                    extra={
                        "epoch_step": epoch_step,
                        "run_config": run_config,
                    },
                )
                print(f"Checkpoint saved at step {global_step}")

            if STOP_REQUESTED or (
                run_config["max_steps"] is not None
                and global_step >= run_config["max_steps"]
            ):
                save_checkpoint(
                    path=checkpoint_path,
                    model=model,
                    optimizer=optimizer,
                    epoch=epoch,
                    step=global_step,
                    training_config=training_config,
                    model_config=model_config,
                    data_provider=data,
                    extra={
                        "epoch_step": epoch_step,
                        "run_config": run_config,
                    },
                )
                print(f"Progress saved: epoch {epoch + 1}, step {global_step}")
                print("Training paused.")
                return

        validation_loss = evaluate(
            model,
            data,
            run_config["validation_steps"],
        )

        print(f"Validation loss: {validation_loss:.4f}")

        next_epoch = epoch + 1
        epoch_step = 0

        save_checkpoint(
            path=checkpoint_path,
            model=model,
            optimizer=optimizer,
            epoch=next_epoch,
            step=global_step,
            training_config=training_config,
            model_config=model_config,
            data_provider=data,
            extra={
                "epoch_step": 0,
                "validation_loss": validation_loss,
                "run_config": run_config,
            },
        )

        print(f"Epoch checkpoint saved: {checkpoint_path}")

    total_duration = time.perf_counter() - training_started

    print()
    print("=" * 56)
    print("TRAINING COMPLETED")
    print(f"Total steps: {global_step}")
    print(f"Duration: {total_duration:.2f}s")
    print(f"Checkpoint: {checkpoint_path}")


if __name__ == "__main__":
    main()
