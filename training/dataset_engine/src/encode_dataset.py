from __future__ import annotations

import argparse
import json
import sys

from pathlib import Path
from tokenizers import Tokenizer


def load_documents(path: Path) -> list[dict]:
    documents = []

    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"{path.name}:{line_number}: Invalid JSON: {error}"
                ) from error

            if not isinstance(record, dict):
                raise ValueError(
                    f"{path.name}:{line_number}: Expected JSON object"
                )

            text = record.get("text")

            if not isinstance(text, str) or not text.strip():
                raise ValueError(
                    f"{path.name}:{line_number}: Empty or missing text"
                )

            documents.append(record)

    return documents


def encode_documents(
    documents: list[dict],
    tokenizer: Tokenizer,
    bos_id: int,
    eos_id: int,
) -> tuple[list[dict], dict]:

    encoded_documents = []
    total_tokens = 0
    min_tokens = None
    max_tokens = 0

    for index, document in enumerate(documents, start=1):
        text = document["text"]

        encoding = tokenizer.encode(
            text,
            add_special_tokens=False,
        )

        token_ids = [bos_id, *encoding.ids, eos_id]
        token_count = len(token_ids)

        if not token_ids:
            raise ValueError(f"Document {index} produced no tokens")

        encoded_documents.append({
            "input_ids": token_ids,
            "token_count": token_count,
            "source": document.get("source", f"document-{index}"),
        })

        total_tokens += token_count
        min_tokens = (
            token_count if min_tokens is None
            else min(min_tokens, token_count)
        )
        max_tokens = max(max_tokens, token_count)

    stats = {
        "documents": len(encoded_documents),
        "total_tokens": total_tokens,
        "min_tokens": min_tokens or 0,
        "max_tokens": max_tokens,
        "average_tokens": (
            round(total_tokens / len(encoded_documents), 2)
            if encoded_documents else 0
        ),
    }

    return encoded_documents, stats


def save_jsonl(path: Path, documents: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as file:
        for document in documents:
            file.write(
                json.dumps(document, ensure_ascii=False) + "\n"
            )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="ETHERION Dataset Encoder v0.1"
    )

    parser.add_argument(
        "--input",
        type=Path,
        default=Path("training/processed/dataset-engine-smoke"),
    )
    parser.add_argument(
        "--tokenizer",
        type=Path,
        default=Path("models/tokenizer/etherion-tokenizer-smoke.json"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("training/processed/encoded-smoke"),
    )

    args = parser.parse_args()

    input_dir = args.input.resolve()
    tokenizer_path = args.tokenizer.resolve()
    output_dir = args.output.resolve()

    if not tokenizer_path.is_file():
        print(f"ERROR: Tokenizer not found: {tokenizer_path}")
        return 1

    if not input_dir.is_dir():
        print(f"ERROR: Dataset directory not found: {input_dir}")
        return 1

    if input_dir == output_dir or input_dir in output_dir.parents:
        print("ERROR: Output directory must be outside the input directory.")
        return 1

    if tokenizer_path == output_dir or tokenizer_path in output_dir.parents:
        print("ERROR: Output directory cannot contain the tokenizer.")
        return 1

    try:
        tokenizer = Tokenizer.from_file(str(tokenizer_path))
    except Exception as error:
        print(f"ERROR: Cannot load tokenizer: {error}")
        return 1

    bos_id = tokenizer.token_to_id("[BOS]")
    eos_id = tokenizer.token_to_id("[EOS]")

    if bos_id is None or eos_id is None:
        print("ERROR: Tokenizer must contain [BOS] and [EOS].")
        return 1

    print("ETHERION DATASET ENCODER v0.1")
    print("=" * 48)
    print(f"Tokenizer: {tokenizer_path}")
    print(f"Vocabulary: {tokenizer.get_vocab_size()}")
    print(f"BOS ID: {bos_id}")
    print(f"EOS ID: {eos_id}")
    print()

    output_dir.mkdir(parents=True, exist_ok=True)

    total_documents = 0
    total_tokens = 0
    report = {
        "engine": "ETHERION Dataset Encoder",
        "version": "0.1.0",
        "tokenizer": str(tokenizer_path),
        "vocabulary_size": tokenizer.get_vocab_size(),
        "special_tokens": {
            "bos_id": bos_id,
            "eos_id": eos_id,
        },
        "splits": {},
    }

    for split_name in ("train", "validation"):
        input_path = input_dir / f"{split_name}.jsonl"

        if not input_path.is_file():
            print(f"ERROR: Missing dataset split: {input_path}")
            return 1

        try:
            documents = load_documents(input_path)

            if not documents:
                print(f"ERROR: Empty dataset split: {split_name}")
                return 1

            encoded, stats = encode_documents(
                documents,
                tokenizer,
                bos_id,
                eos_id,
            )

            output_path = output_dir / f"{split_name}.tokens.jsonl"
            save_jsonl(output_path, encoded)

        except (OSError, UnicodeError, ValueError) as error:
            print(f"ERROR: {error}")
            return 1

        report["splits"][split_name] = stats
        total_documents += stats["documents"]
        total_tokens += stats["total_tokens"]

        print(f"{split_name.upper()}")
        print(f"  Documents: {stats['documents']}")
        print(f"  Tokens:    {stats['total_tokens']}")
        print(f"  Average:   {stats['average_tokens']}")
        print(f"  Min:       {stats['min_tokens']}")
        print(f"  Max:       {stats['max_tokens']}")
        print(f"  Saved:     {output_path}")
        print()

    report["total_documents"] = total_documents
    report["total_tokens"] = total_tokens

    report_path = output_dir / "encoding-report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print("ENCODING COMPLETE")
    print("-" * 48)
    print(f"Total documents: {total_documents}")
    print(f"Total tokens:    {total_tokens}")
    print(f"Report:          {report_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
