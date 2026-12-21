from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
import unicodedata

from pathlib import Path


def normalize_text(text: str) -> str:
    """Normalize Unicode and line endings without changing the meaning."""
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def collect_documents(
    input_dir: Path,
    min_chars: int,
) -> tuple[list[dict], dict]:

    stats = {
        "files_found": 0,
        "documents_loaded": 0,
        "empty_documents": 0,
        "short_documents": 0,
        "duplicates": 0,
        "unreadable_files": 0,
    }

    documents = []
    seen_hashes = set()

    files = sorted(input_dir.rglob("*.txt"))
    stats["files_found"] = len(files)

    for path in files:
        try:
            raw_text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            stats["unreadable_files"] += 1
            print(f"[SKIP] {path}: {error}")
            continue

        text = normalize_text(raw_text)

        if not text:
            stats["empty_documents"] += 1
            continue

        if len(text) < min_chars:
            stats["short_documents"] += 1
            continue

        digest = sha256_text(text)

        if digest in seen_hashes:
            stats["duplicates"] += 1
            continue

        seen_hashes.add(digest)

        documents.append({
            "text": text,
            "source": str(path.relative_to(input_dir)),
            "characters": len(text),
            "sha256": digest,
        })

    stats["documents_loaded"] = len(documents)

    return documents, stats


def split_documents(
    documents: list[dict],
    validation_ratio: float,
    seed: int,
) -> tuple[list[dict], list[dict]]:

    shuffled = documents.copy()
    random.Random(seed).shuffle(shuffled)

    if len(shuffled) < 2:
        return shuffled, []

    validation_count = round(len(shuffled) * validation_ratio)
    validation_count = max(1, validation_count)
    validation_count = min(validation_count, len(shuffled) - 1)

    validation = shuffled[:validation_count]
    train = shuffled[validation_count:]

    return train, validation


def write_jsonl(path: Path, documents: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as file:
        for document in documents:
            record = {"text": document["text"]}
            file.write(
                json.dumps(record, ensure_ascii=False) + "\n"
            )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="ETHERION Dataset Engine v0.1"
    )

    parser.add_argument(
        "--input",
        type=Path,
        default=Path("training/datasets"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("training/processed"),
    )
    parser.add_argument(
        "--min-chars",
        type=int,
        default=20,
    )
    parser.add_argument(
        "--validation-ratio",
        type=float,
        default=0.1,
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
    )

    args = parser.parse_args()

    input_dir = args.input.resolve()
    output_dir = args.output.resolve()

    if not input_dir.is_dir():
        print(f"ERROR: Input directory not found: {input_dir}")
        return 1

    if args.min_chars < 1:
        print("ERROR: --min-chars must be greater than zero.")
        return 1

    if not 0 < args.validation_ratio < 1:
        print("ERROR: --validation-ratio must be between 0 and 1.")
        return 1

    if input_dir == output_dir or input_dir in output_dir.parents:
        print("ERROR: Output directory must be outside the input directory.")
        return 1

    print("ETHERION DATASET ENGINE v0.1")
    print("=" * 48)
    print(f"Input:  {input_dir}")
    print(f"Output: {output_dir}")
    print()

    documents, stats = collect_documents(
        input_dir=input_dir,
        min_chars=args.min_chars,
    )

    if not documents:
        print("ERROR: No valid documents found.")
        print(json.dumps(stats, indent=2))
        return 1

    train, validation = split_documents(
        documents=documents,
        validation_ratio=args.validation_ratio,
        seed=args.seed,
    )

    output_dir.mkdir(parents=True, exist_ok=True)

    write_jsonl(output_dir / "train.jsonl", train)
    write_jsonl(output_dir / "validation.jsonl", validation)

    report = {
        "engine": "ETHERION Dataset Engine",
        "version": "0.1.0",
        "input_directory": str(input_dir),
        "settings": {
            "min_chars": args.min_chars,
            "validation_ratio": args.validation_ratio,
            "seed": args.seed,
        },
        "statistics": stats,
        "split": {
            "train_documents": len(train),
            "validation_documents": len(validation),
            "train_characters": sum(d["characters"] for d in train),
            "validation_characters": sum(
                d["characters"] for d in validation
            ),
        },
    }

    report_path = output_dir / "report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print("PROCESSING COMPLETE")
    print("-" * 48)
    print(f"Files found:        {stats['files_found']}")
    print(f"Documents loaded:   {stats['documents_loaded']}")
    print(f"Empty documents:    {stats['empty_documents']}")
    print(f"Short documents:    {stats['short_documents']}")
    print(f"Duplicates:         {stats['duplicates']}")
    print(f"Unreadable files:   {stats['unreadable_files']}")
    print()
    print(f"Training set:       {len(train)}")
    print(f"Validation set:     {len(validation)}")
    print()
    print(f"Saved: {output_dir / 'train.jsonl'}")
    print(f"Saved: {output_dir / 'validation.jsonl'}")
    print(f"Saved: {report_path}")

    if not validation:
        print()
        print("WARNING: Validation set is empty. Add more documents.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
