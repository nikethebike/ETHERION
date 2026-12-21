
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any


VERSION = "0.2"

EXCLUDED_BLOCK_TYPES = {
    "heading",
    "title",
}

RELEASE_DATE_PATTERNS = [
    re.compile(
        r"^release date:\s*.+$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^released:\s*.+$",
        re.IGNORECASE,
    ),
]

NO_CHANGE_PATTERN = re.compile(
    r"(?:there (?:were|are) )?"
    r"no (?:new )?changes"
    r"(?: since release candidate \d+)?"
    r"(?: in version \d+(?:\.\d+){1,2})?"
    r"\.?",
    re.IGNORECASE,
)


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    records = []

    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            line = line.strip()

            if not line:
                continue

            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"Invalid JSON in {path}, line {line_number}: {error}"
                ) from error

            if not isinstance(record, dict):
                raise ValueError(
                    f"Expected JSON object in {path}, line {line_number}"
                )

            records.append(record)

    return records


def normalize_text(value: str) -> str:
    return " ".join(value.split())


def is_release_date(text: str) -> bool:
    normalized = normalize_text(text)

    return any(
        pattern.fullmatch(normalized)
        for pattern in RELEASE_DATE_PATTERNS
    )


def get_substantive_blocks(
    blocks: list[dict[str, Any]],
) -> list[dict[str, str]]:
    substantive = []

    for block in blocks:
        if not isinstance(block, dict):
            continue

        block_type = str(block.get("type", "")).lower()
        block_text = str(block.get("text", "")).strip()

        if not block_text:
            continue

        if block_type in EXCLUDED_BLOCK_TYPES:
            continue

        if is_release_date(block_text):
            continue

        substantive.append({
            "type": block_type,
            "text": block_text,
        })

    return substantive


def is_minimal_release(
    substantive_blocks: list[dict[str, str]],
) -> bool:
    # A minimal release must contain exactly one substantive paragraph.
    if len(substantive_blocks) != 1:
        return False

    block = substantive_blocks[0]

    if block["type"] != "paragraph":
        return False

    text = normalize_text(block["text"])

    return bool(NO_CHANGE_PATTERN.fullmatch(text))


def classify_document(
    record: dict[str, Any],
) -> dict[str, Any]:
    title = str(record.get("title", "Untitled"))
    blocks = record.get("blocks", [])

    if not isinstance(blocks, list):
        return {
            "document_id": record.get("document_id"),
            "title": title,
            "quality": "review_required",
            "reason": "Invalid blocks structure.",
            "content_length": 0,
            "substantive_blocks": 0,
        }

    substantive_blocks = get_substantive_blocks(blocks)

    combined_text = "\n".join(
        block["text"]
        for block in substantive_blocks
    )

    content_length = len(combined_text)

    if not substantive_blocks:
        quality = "empty"
        reason = "No substantive content found."

    elif is_minimal_release(substantive_blocks):
        quality = "minimal"
        reason = (
            "Release contains only an explicit "
            "no-change statement."
        )

    elif content_length < 40:
        quality = "review_required"
        reason = (
            "Very short release content requires "
            "manual inspection."
        )

    else:
        quality = "valid"
        reason = "Substantive release content found."

    metadata = record.get("metadata", {})

    return {
        "document_id": record.get("document_id"),
        "title": title,
        "quality": quality,
        "reason": reason,
        "content_length": content_length,
        "substantive_blocks": len(substantive_blocks),
        "release_version": metadata.get("release_version"),
        "release_stage": metadata.get("release_stage"),
        "release_status": metadata.get("release_status"),
        "training_approved": False,
    }


def classify_directory(
    input_dir: Path,
    output_path: Path,
) -> dict[str, Any]:
    files = sorted(
        input_dir.glob("changelog-python-*.jsonl")
    )

    if not files:
        raise FileNotFoundError(
            f"No changelog release files found in: {input_dir}"
        )

    results = []
    errors = []

    for path in files:
        try:
            records = load_jsonl(path)

            if len(records) != 1:
                errors.append({
                    "file": path.name,
                    "error": (
                        f"Expected one document, found {len(records)}"
                    ),
                })
                continue

            result = classify_document(records[0])
            result["file"] = path.name
            results.append(result)

        except Exception as error:
            errors.append({
                "file": path.name,
                "error": str(error),
            })

    counts = Counter(
        result["quality"]
        for result in results
    )

    report = {
        "engine": "ETHERION Changelog Quality Classifier",
        "version": VERSION,
        "input_directory": str(input_dir),
        "release_files": len(files),
        "classified_files": len(results),
        "errors_count": len(errors),
        "quality_counts": {
            "valid": counts.get("valid", 0),
            "minimal": counts.get("minimal", 0),
            "review_required": counts.get("review_required", 0),
            "empty": counts.get("empty", 0),
        },
        "training_approved": False,
        "results": results,
        "errors": errors,
    }

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path.write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Classify Python Changelog release documents "
            "by content quality."
        )
    )

    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Directory containing split changelog JSONL files.",
    )

    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Path to JSON quality report.",
    )

    args = parser.parse_args()

    if not args.input.exists():
        print(f"ERROR: Input directory does not exist: {args.input}")
        return 1

    if not args.input.is_dir():
        print(f"ERROR: Input path is not a directory: {args.input}")
        return 1

    print("=" * 64)
    print("ETHERION CHANGELOG QUALITY CLASSIFIER")
    print(f"Version: {VERSION}")
    print("=" * 64)

    try:
        report = classify_directory(
            args.input,
            args.output,
        )
    except Exception as error:
        print(f"ERROR: {error}")
        return 1

    print()
    print(f"Release files:     {report['release_files']}")
    print(f"Classified files:  {report['classified_files']}")
    print(f"Errors:            {report['errors_count']}")
    print()

    print("QUALITY DISTRIBUTION")

    for quality, count in report["quality_counts"].items():
        print(f"{quality:20} {count}")

    print()
    print(f"Report saved: {args.output}")
    print("Training approval: NOT GRANTED")

    if report["errors"]:
        print()
        print("ERROR DETAILS:")

        for error in report["errors"]:
            print(f"- {error['file']}: {error['error']}")

        return 1

    print()
    print("CLASSIFICATION COMPLETED")

    return 0


if __name__ == "__main__":
    sys.exit(main())
