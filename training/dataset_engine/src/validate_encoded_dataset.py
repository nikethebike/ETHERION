from __future__ import annotations

import argparse
import hashlib
import json
import sys

from pathlib import Path
from tokenizers import Tokenizer


def validate_split(path: Path, vocab_size: int, bos_id: int, eos_id: int):
    errors = []
    sequences = set()
    document_hashes = set()
    total_tokens = 0

    if not path.is_file():
        return errors, sequences, document_hashes, total_tokens

    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                errors.append(f"{path.name}:{line_number}: Invalid JSON: {error}")
                continue

            if not isinstance(record, dict):
                errors.append(f"{path.name}:{line_number}: Expected JSON object")
                continue

            ids = record.get("input_ids")
            token_count = record.get("token_count")

            if not isinstance(ids, list) or not ids:
                errors.append(f"{path.name}:{line_number}: Empty or invalid input_ids")
                continue

            if not all(type(token_id) is int for token_id in ids):
                errors.append(f"{path.name}:{line_number}: Token IDs must be integers")
                continue

            if not isinstance(token_count, int) or isinstance(token_count, bool):
                errors.append(f"{path.name}:{line_number}: Invalid token_count")
                continue

            if token_count != len(ids):
                errors.append(
                    f"{path.name}:{line_number}: token_count mismatch "
                    f"({token_count} != {len(ids)})"
                )

            if ids[0] != bos_id:
                errors.append(f"{path.name}:{line_number}: Missing BOS at beginning")

            if ids[-1] != eos_id:
                errors.append(f"{path.name}:{line_number}: Missing EOS at end")

            invalid_ids = [
                token_id for token_id in ids
                if token_id < 0 or token_id >= vocab_size
            ]

            if invalid_ids:
                errors.append(
                    f"{path.name}:{line_number}: Token ID outside vocabulary"
                )
                continue

            sequence_hash = hashlib.sha256(
                json.dumps(ids, separators=(",", ":")).encode("utf-8")
            ).hexdigest()

            if sequence_hash in sequences:
                errors.append(f"{path.name}:{line_number}: Duplicate sequence")
            else:
                sequences.add(sequence_hash)

            document_hash = hashlib.sha256(
                json.dumps(ids[1:-1], separators=(",", ":")).encode("utf-8")
            ).hexdigest()

            if document_hash in document_hashes:
                errors.append(f"{path.name}:{line_number}: Duplicate document")
            else:
                document_hashes.add(document_hash)

            total_tokens += len(ids)

    return errors, sequences, document_hashes, total_tokens


def main() -> int:
    parser = argparse.ArgumentParser(
        description="ETHERION Encoded Dataset Validator v0.1"
    )

    parser.add_argument(
        "--input",
        type=Path,
        default=Path("training/processed/encoded-smoke"),
    )
    parser.add_argument(
        "--tokenizer",
        type=Path,
        default=Path("models/tokenizer/etherion-tokenizer-smoke.json"),
    )

    args = parser.parse_args()

    print("ETHERION ENCODED DATASET VALIDATOR v0.1")
    print("=" * 48)

    if not args.tokenizer.is_file():
        print(f"ERROR: Tokenizer not found: {args.tokenizer}")
        return 1

    try:
        tokenizer = Tokenizer.from_file(str(args.tokenizer))
    except Exception as error:
        print(f"ERROR: Cannot load tokenizer: {error}")
        return 1

    vocab_size = tokenizer.get_vocab_size()
    bos_id = tokenizer.token_to_id("[BOS]")
    eos_id = tokenizer.token_to_id("[EOS]")

    if bos_id is None or eos_id is None:
        print("ERROR: Tokenizer does not contain BOS or EOS.")
        return 1

    print(f"Vocabulary: {vocab_size}")
    print(f"BOS ID:     {bos_id}")
    print(f"EOS ID:     {eos_id}")
    print()

    train_path = args.input / "train.tokens.jsonl"
    validation_path = args.input / "validation.tokens.jsonl"

    train_errors, train_sequences, train_documents, train_tokens = (
        validate_split(train_path, vocab_size, bos_id, eos_id)
    )

    val_errors, val_sequences, val_documents, val_tokens = (
        validate_split(validation_path, vocab_size, bos_id, eos_id)
    )

    errors = train_errors + val_errors

    overlap = train_documents & val_documents

    if overlap:
        errors.append(
            f"Data leakage: {len(overlap)} documents exist in both splits"
        )

    if not train_sequences:
        errors.append("Training set is empty")

    if not val_sequences:
        errors.append("Validation set is empty")

    print("TRAIN")
    print(f"  Documents: {len(train_sequences)}")
    print(f"  Tokens:    {train_tokens}")
    print()
    print("VALIDATION")
    print(f"  Documents: {len(val_sequences)}")
    print(f"  Tokens:    {val_tokens}")
    print()
    print(f"Overlapping documents: {len(overlap)}")
    print()

    if errors:
        print("VALIDATION FAILED")
        for error in errors:
            print(f"[ERROR] {error}")
        return 1

    print("VALIDATION PASSED")
    print("All encoded dataset integrity checks passed.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
