import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[2]
MODEL_SRC = ROOT / "training" / "transformer" / "src"

sys.path.insert(0, str(MODEL_SRC))

from config import TransformerConfig
from model import EtherionTransformer


def main():
    print("ETHERION TRANSFORMER TEST v0.1")
    print("=" * 48)

    device = torch.device(
        "cuda" if torch.cuda.is_available() else "cpu"
    )

    print(f"Device: {device}")

    config = TransformerConfig(
        vocab_size=391,
        block_size=128,
        n_layer=2,
        n_head=4,
        n_embd=128,
        dropout=0.1,
    )

    model = EtherionTransformer(config).to(device)

    print(f"Parameters: {model.count_parameters():,}")

    batch_size = 2
    sequence_length = 64

    input_ids = torch.randint(
        0,
        config.vocab_size,
        (batch_size, sequence_length),
        device=device,
    )

    targets = input_ids.clone()

    model.train()

    logits, loss = model(input_ids, targets)

    assert logits.shape == (
        batch_size,
        sequence_length,
        config.vocab_size,
    )

    assert loss is not None
    assert torch.isfinite(loss)

    print(f"Logits shape: {tuple(logits.shape)}")
    print(f"Initial loss: {loss.item():.4f}")

    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=1e-4,
    )

    optimizer.zero_grad(set_to_none=True)
    loss.backward()

    gradients_present = any(
        parameter.grad is not None
        for parameter in model.parameters()
        if parameter.requires_grad
    )

    assert gradients_present

    optimizer.step()

    print("Forward pass:       PASS")
    print("Loss calculation:   PASS")
    print("Backward pass:      PASS")
    print("Optimizer step:     PASS")

    model.eval()

    with torch.no_grad():
        eval_logits, eval_loss = model(input_ids, targets)

    assert torch.isfinite(eval_logits).all()
    assert eval_loss is not None
    assert torch.isfinite(eval_loss)

    print("Evaluation mode:    PASS")
    print()
    print("ALL TRANSFORMER TESTS PASSED")


if __name__ == "__main__":
    main()
