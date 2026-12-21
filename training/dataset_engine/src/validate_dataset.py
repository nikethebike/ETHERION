from __future__ import annotations

import argparse
import hashlib
import json
import sys

from pathlib import Path


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def validate_file(path: Path) -> tuple[list[str], list[str]]:
    errors = []
    hashes = []
    seen = set()

    if not path.is_file():
        return [], [f"File not found: {path}"]

    try:
        with path.open("r", encoding="utf-8") as file:
            for line_number, line in enumerate(file, start=1):
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as error:
                    errors.append(
                        f"{path.name}:{line_number}: Invalid JSON: {error}"
                    )
                    continue

                if not isinstance(record, dict):
                    errors.append(
                        f"{path.name}:{line_number}: Expected JSON object"
                    )
                    continue

                text = record.get("text")

                if not isinstance(text, str) or not text.strip():
                    errors.append(
                        f"{path.name}:{line_number}: Missing or empty text"
                    )
                    continue

                item_hash = digest(text)

                if item_hash in seen:
                    errors.append(
                        f"{path.name}:{line_number}: Duplicate document"
                    )
                    continue

                seen.add(item_hash)
                hashes.append(item_hash)

    except (OSError, UnicodeError) as error:
        errors.append(f"{path.name}: Cannot read file: {error}")

    return hashes, errors


def main() -> int:
    parser = argparse.ArgumentParser(
        description="ETHERION Dataset Validator v0.1"
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("training/processed/dataset-engine-smoke"),
    )
    args = parser.parse_args()

    train_path = args.input / "train.jsonl"
    validation_path = args.input / "validation.jsonl"

    print("ETHERION DATASET VALIDATOR v0.1")
    print("=" * 48)

    train_hashes, train_errors = validate_file(train_path)
    validation_hashes, validation_errors = validate_file(validation_path)

    errors = train_errors + validation_errors

    overlap = set(train_hashes) & set(validation_hashes)

    if overlap:
        errors.append(
            f"Data leakage: {len(overlap)} documents exist in both splits"
        )

    if not train_hashes:
        errors.append("Training set is empty")

    if not validation_hashes:
        errors.append("Validation set is empty")

    print(f"Training documents:   {len(train_hashes)}")
    print(f"Validation documents: {len(validation_hashes)}")
    print(f"Overlapping records:  {len(overlap)}")
    print()

    if errors:
        print("VALIDATION FAILED")
        for error in errors:
            print(f"[ERROR] {error}")
        return 1

    print("VALIDATION PASSED")
    print("All dataset integrity checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
