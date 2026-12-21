from pathlib import Path
import argparse

from tokenizers import Tokenizer, decoders, models, normalizers
from tokenizers.pre_tokenizers import ByteLevel
from tokenizers.trainers import BpeTrainer


SPECIAL_TOKENS = [
    "[PAD]",
    "[UNK]",
    "[BOS]",
    "[EOS]",
    "[SYSTEM]",
    "[USER]",
    "[ASSISTANT]",
    "[TOOL]",
    "[THINKING]",
    "[/THINKING]",
]


def train_tokenizer(
    input_dir: Path,
    output_path: Path,
    vocab_size: int = 16000,
):
    files = sorted(input_dir.rglob("*.txt"))

    if not files:
        raise RuntimeError(f"No .txt training files found in {input_dir}")

    print(f"Found {len(files)} training files")

    tokenizer = Tokenizer(models.BPE(unk_token="[UNK]"))

    tokenizer.normalizer = normalizers.NFC()
    tokenizer.pre_tokenizer = ByteLevel(add_prefix_space=False)
    tokenizer.decoder = decoders.ByteLevel()

    trainer = BpeTrainer(
        vocab_size=vocab_size,
        min_frequency=2,
        special_tokens=SPECIAL_TOKENS,
        initial_alphabet=ByteLevel.alphabet(),
        show_progress=True,
    )

    tokenizer.train(
        files=[str(path) for path in files],
        trainer=trainer,
    )

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    tokenizer.save(str(output_path))

    print("\nETHERION tokenizer trained")
    print(f"Vocabulary: {tokenizer.get_vocab_size()}")
    print(f"Saved: {output_path}")

    return tokenizer


def test_tokenizer(tokenizer: Tokenizer):
    samples = [
        "Привет! Я ETHERION.",
        "Создай приложение на Python.",
        "Laravel, Rust, Vue.js, TypeScript.",
        "SELECT * FROM users WHERE id = 1;",
        'fn main() { println!("Hello, world!"); }',
        "E = mc^2; x = 10 / 2",
        '{"status": "success", "enabled": true}',
    ]

    print("\nTOKENIZER TESTS")
    print("=" * 60)

    for sample in samples:
        encoded = tokenizer.encode(sample)
        decoded = tokenizer.decode(encoded.ids)

        print(f"\nInput:  {sample}")
        print(f"Tokens: {encoded.tokens}")
        print(f"IDs:    {encoded.ids}")
        print(f"Output: {decoded}")

        if decoded != sample:
            raise AssertionError(f"Round-trip mismatch: {sample!r}")

    print("\nAll round-trip tests passed.")


def main():
    parser = argparse.ArgumentParser(description="ETHERION BPE Tokenizer Trainer")

    parser.add_argument(
        "--input",
        type=Path,
        default=Path("training/datasets"),
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=Path("models/tokenizer/etherion-tokenizer.json"),
    )

    parser.add_argument(
        "--vocab-size",
        type=int,
        default=16000,
    )

    args = parser.parse_args()

    tokenizer = train_tokenizer(
        args.input,
        args.output,
        args.vocab_size,
    )

    test_tokenizer(tokenizer)


if __name__ == "__main__":
    main()
