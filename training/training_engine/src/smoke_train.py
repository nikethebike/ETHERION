import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[3]

sys.path.insert(
    0,
    str(ROOT / "training" / "transformer" / "src"),
)

sys.path.insert(
    0,
    str(ROOT / "training" / "training_engine" / "src"),
)

from config import TransformerConfig
from model import EtherionTransformer
from training_config import TrainingConfig
from data import BatchProvider


def main():
    torch.manual_seed(42)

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

    model = EtherionTransformer(model_config)
    model = model.to(data.device)

    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=training_config.learning_rate,
        weight_decay=training_config.weight_decay,
    )

    print("ETHERION TRAINING ENGINE SMOKE TEST")
    print("=" * 48)
    print(f"Device: {data.device}")
    print(f"Parameters: {model.count_parameters():,}")
    print(f"Dataset: {data.get_dataset_stats()}")
    print()

    initial_parameter = next(model.parameters()).detach().clone()

    model.train()

    for step in range(1, 3):
        input_ids, targets = data.get_batch("train")

        optimizer.zero_grad(set_to_none=True)

        logits, loss = model(input_ids, targets)

        if loss is None or not torch.isfinite(loss):
            raise RuntimeError("Invalid training loss")

        loss.backward()

        torch.nn.utils.clip_grad_norm_(
            model.parameters(),
            training_config.gradient_clip,
        )

        optimizer.step()

        print(
            f"Step {step}/2 | "
            f"Loss: {loss.item():.4f} | "
            f"Batch: {tuple(input_ids.shape)}"
        )

    updated_parameter = next(model.parameters()).detach()

    if torch.equal(initial_parameter, updated_parameter):
        raise RuntimeError("Model parameters were not updated")

    model.eval()

    with torch.no_grad():
        input_ids, targets = data.get_batch("validation")

        _, validation_loss = model(input_ids, targets)

    if validation_loss is None or not torch.isfinite(validation_loss):
        raise RuntimeError("Invalid validation loss")

    print()
    print(f"Validation loss: {validation_loss.item():.4f}")
    print("Weights updated: YES")
    print("Backward pass: PASS")
    print("Optimizer step: PASS")
    print("Validation: PASS")

    if data.device.type == "cuda":
        print(
            f"GPU memory allocated: "
            f"{torch.cuda.memory_allocated() / 1024**2:.2f} MB"
        )

    print()
    print("TRAINING ENGINE SMOKE TEST PASSED")


if __name__ == "__main__":
    main()
