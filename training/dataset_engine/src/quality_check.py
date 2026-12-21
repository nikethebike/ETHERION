
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]

DEFAULT_INPUT = (
    PROJECT_ROOT
    / "training"
    / "datasets"
    / "base-corpus-v0.1"
    / "curated"
    / "python-docs-3.13.jsonl"
)

DEFAULT_OUTPUT = (
    PROJECT_ROOT
    / "training"
    / "datasets"
    / "base-corpus-v0.1"
    / "curated"
    / "python-docs-quality-report.json"
)


def fingerprint(text: str) -> str:
    normalized = re.sub(r"\s+", " ", text).strip().casefold()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def inspect_document(document: dict) -> list[str]:
    issues = []

    text = document.get("text", "")
    blocks = document.get("blocks", [])
    source = document.get("source", {})
    metadata = document.get("metadata", {})

    if not text.strip():
        issues.append("empty_document")

    if len(text) < 100:
        issues.append("short_document")

    if not document.get("title"):
        issues.append("missing_title")

    if not source.get("source_id"):
        issues.append("missing_source_id")

    if not source.get("original_path"):
        issues.append("missing_original_path")

    if source.get("training_approved") is not False:
        issues.append("unexpected_training_approval")

    if metadata.get("code_blocks") != sum(
        block.get("type") == "code" for block in blocks
    ):
        issues.append("code_block_count_mismatch")

    if metadata.get("content_length") != len(text):
        issues.append("content_length_mismatch")

    if not blocks:
        issues.append("missing_blocks")

    for index, block in enumerate(blocks):
        if not isinstance(block, dict):
            issues.append(f"invalid_block_{index}")
            continue

        if not block.get("type"):
            issues.append(f"block_{index}_missing_type")

        if block.get("type") in {
            "paragraph", "code", "list",
            "definitions", "table", "blockquote"
        } and not block.get("text", "").strip():
            issues.append(f"block_{index}_empty")

    return issues


def main() -> int:
    parser = argparse.ArgumentParser(
        description="ETHERION Dataset Quality Engine v0.1"
    )

    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)

    args = parser.parse_args()

    print("ETHERION DATASET QUALITY ENGINE v0.1")
    print("=" * 48)

    if not args.input.is_file():
        print(f"ERROR: Dataset not found: {args.input}")
        return 1

    total = 0
    valid = 0
    invalid = 0
    duplicates = 0

    issues_counter = Counter()
    fingerprints = {}

    code_blocks = 0
    total_characters = 0
    total_tokens_estimate = 0
    block_types = Counter()
    documents_by_section = Counter()

    invalid_documents = []

    with args.input.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            total += 1

            try:
                document = json.loads(line)
            except json.JSONDecodeError:
                invalid += 1
                issues_counter["invalid_json"] += 1
                invalid_documents.append({
                    "line": line_number,
                    "issues": ["invalid_json"]
                })
                continue

            issues = inspect_document(document)

            text = document.get("text", "")

            total_characters += len(text)
            total_tokens_estimate += len(text.split())

            source_path = document.get(
                "source", {}
            ).get("original_path", "unknown")

            section = source_path.split("/")[0].split("\\")[0]
            documents_by_section[section] += 1

            blocks = document.get("blocks", [])

            for block in blocks:
                block_types[block.get("type", "unknown")] += 1

                if block.get("type") == "code":
                    code_blocks += 1

            document_hash = fingerprint(text)

            if document_hash in fingerprints:
                duplicates += 1
                issues.append("duplicate_document")
            else:
                fingerprints[document_hash] = line_number

            for issue in issues:
                issues_counter[issue] += 1

            if issues:
                invalid += 1
                invalid_documents.append({
                    "line": line_number,
                    "title": document.get("title"),
                    "source_path": source_path,
                    "issues": issues,
                })
            else:
                valid += 1

    report = {
        "engine": "ETHERION Dataset Quality Engine",
        "version": "0.1",
        "dataset": str(args.input),
        "training_approved": False,
        "statistics": {
            "documents_total": total,
            "documents_valid": valid,
            "documents_invalid": invalid,
            "duplicate_documents": duplicates,
            "total_characters": total_characters,
            "estimated_whitespace_tokens": total_tokens_estimate,
            "code_blocks": code_blocks,
            "block_types": dict(sorted(block_types.items())),
            "documents_by_section": dict(
                sorted(documents_by_section.items())
            ),
        },
        "issues": dict(sorted(issues_counter.items())),
        "invalid_documents": invalid_documents,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)

    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"Documents total:   {total}")
    print(f"Documents valid:   {valid}")
    print(f"Documents invalid: {invalid}")
    print(f"Duplicates:        {duplicates}")
    print(f"Characters:        {total_characters:,}")
    print(f"Code blocks:       {code_blocks:,}")
    print(f"Est. words:        {total_tokens_estimate:,}")

    print("\nIssues:")
    for name, count in sorted(issues_counter.items()):
        print(f"  {name}: {count}")

    print(f"\nReport: {args.output}")
    print("Training approval: NOT GRANTED")

    return 0 if invalid == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
