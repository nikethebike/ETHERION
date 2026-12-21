
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


VERSION = "0.1"
CORPUS_NAME = "ETHERION Python Curated Corpus"
CORPUS_VERSION = "0.1"

PARENT_CHANGELOG_PATH = "whatsnew/changelog.html"


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []

    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            line = line.strip()

            if not line:
                continue

            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"Invalid JSON: {path}, line {line_number}: {error}"
                ) from error

            if not isinstance(record, dict):
                raise ValueError(
                    f"Expected JSON object: {path}, line {line_number}"
                )

            records.append(record)

    return records


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def normalize_path(value: str) -> str:
    return value.replace("\\", "/").strip().lower()


def is_parent_changelog(record: dict[str, Any]) -> bool:
    source = record.get("source", {})

    if not isinstance(source, dict):
        return False

    original_path = normalize_path(
        str(source.get("original_path", ""))
    )

    original_url = normalize_path(
        str(source.get("original_url", ""))
    )

    return (
        original_path.endswith(PARENT_CHANGELOG_PATH)
        or original_url.endswith(PARENT_CHANGELOG_PATH)
    )


def get_provenance(
    record: dict[str, Any],
    input_path: Path,
) -> dict[str, Any]:
    source = record.get("source")

    if not isinstance(source, dict):
        raise ValueError(
            f"Missing or invalid source metadata in {input_path.name}"
        )

    required_fields = (
        "source_id",
        "original_path",
        "original_url",
    )

    missing = [
        field
        for field in required_fields
        if not source.get(field)
    ]

    archive_sha256 = (
        source.get("archive_sha256")
        or source.get("sha256")
    )

    if not archive_sha256:
        missing.append("archive_sha256 or sha256")

    if missing:
        raise ValueError(
            f"Missing provenance fields in {input_path.name}: "
            + ", ".join(missing)
        )

    return {
        "source_id": source["source_id"],
        "source_name": source.get("source_name"),
        "original_path": source["original_path"],
        "original_url": source["original_url"],
        "archive_sha256": archive_sha256,
        "license_status": source.get("license_status"),
        "training_approved": False,
    }


def load_quality_report(path: Path) -> dict[str, dict[str, Any]]:
    report = json.loads(path.read_text(encoding="utf-8"))

    results = report.get("results")

    if not isinstance(results, list):
        raise ValueError(
            "Quality report does not contain a valid results list."
        )

    quality_by_file: dict[str, dict[str, Any]] = {}

    for result in results:
        if not isinstance(result, dict):
            raise ValueError(
                "Invalid result entry in quality report."
            )

        filename = result.get("file")

        if not filename:
            raise ValueError(
                "Quality report entry has no filename."
            )

        if filename in quality_by_file:
            raise ValueError(
                f"Duplicate quality report entry: {filename}"
            )

        quality_by_file[filename] = result

    return quality_by_file


def add_document(
    record: dict[str, Any],
    input_path: Path,
    document_type: str,
    quality: dict[str, Any],
    seen_ids: dict[str, str],
) -> dict[str, Any]:
    document_id = record.get("document_id")

    if not isinstance(document_id, str) or not document_id.strip():
        raise ValueError(
            f"Missing document_id in {input_path.name}"
        )

    if document_id in seen_ids:
        raise ValueError(
            f"Duplicate document_id {document_id}: "
            f"{seen_ids[document_id]} and {input_path.name}"
        )

    provenance = get_provenance(record, input_path)

    seen_ids[document_id] = input_path.name

    metadata = record.get("metadata", {})

    if not isinstance(metadata, dict):
        raise ValueError(
            f"Invalid metadata in {input_path.name}"
        )

    result = dict(record)

    result["corpus_metadata"] = {
        "corpus_name": CORPUS_NAME,
        "corpus_version": CORPUS_VERSION,
        "document_type": document_type,
        "quality": quality.get("quality", "not_evaluated"),
        "quality_reason": quality.get("reason"),
        "quality_content_length": quality.get("content_length"),
        "release_version": metadata.get("release_version"),
        "release_stage": metadata.get("release_stage"),
        "release_status": metadata.get("release_status"),
        "provenance": provenance,
        "training_approved": False,
    }

    return result


def build_corpus(
    docs_path: Path,
    changelog_dir: Path,
    quality_report_path: Path,
    output_dir: Path,
) -> dict[str, Any]:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(
            f"Output directory is not empty: {output_dir}. "
            "Choose a new output directory."
        )

    if not docs_path.is_file():
        raise FileNotFoundError(
            f"Documentation JSONL not found: {docs_path}"
        )

    if not changelog_dir.is_dir():
        raise FileNotFoundError(
            f"Changelog directory not found: {changelog_dir}"
        )

    if not quality_report_path.is_file():
        raise FileNotFoundError(
            f"Quality report not found: {quality_report_path}"
        )

    output_dir.mkdir(parents=True, exist_ok=True)

    quality_by_file = load_quality_report(quality_report_path)

    changelog_files = sorted(
        changelog_dir.glob("changelog-python-*.jsonl")
    )

    if not changelog_files:
        raise FileNotFoundError(
            f"No release JSONL files found in {changelog_dir}"
        )

    missing_quality = [
        path.name
        for path in changelog_files
        if path.name not in quality_by_file
    ]

    if missing_quality:
        raise ValueError(
            "Quality report is missing entries for: "
            + ", ".join(missing_quality[:10])
        )

    documents: list[dict[str, Any]] = []
    seen_ids: dict[str, str] = {}

    document_type_counts = Counter()
    quality_counts = Counter()
    source_counts = Counter()

    excluded_parent_changelog = 0
    excluded_empty = 0
    input_docs_count = 0
    input_changelog_count = 0

    # Process the main Python documentation corpus.
    base_records = load_jsonl(docs_path)
    input_docs_count = len(base_records)

    for record in base_records:
        if is_parent_changelog(record):
            excluded_parent_changelog += 1
            continue

        result = add_document(
            record=record,
            input_path=docs_path,
            document_type="python_documentation",
            quality={
                "quality": "not_evaluated",
                "reason": (
                    "General documentation quality checks "
                    "were performed separately."
                ),
            },
            seen_ids=seen_ids,
        )

        documents.append(result)

        document_type_counts["python_documentation"] += 1
        quality_counts["not_evaluated"] += 1

        source_id = result["corpus_metadata"]["provenance"]["source_id"]
        source_counts[source_id] += 1

    # Process individual Changelog releases.
    for path in changelog_files:
        records = load_jsonl(path)

        if len(records) != 1:
            raise ValueError(
                f"Expected exactly one document in {path.name}, "
                f"found {len(records)}"
            )

        input_changelog_count += 1

        quality = quality_by_file[path.name]
        quality_status = quality.get("quality")

        if quality_status not in {
            "valid",
            "minimal",
            "review_required",
            "empty",
        }:
            raise ValueError(
                f"Unknown quality status in {path.name}: "
                f"{quality_status}"
            )

        if quality_status == "empty":
            excluded_empty += 1
            continue

        result = add_document(
            record=records[0],
            input_path=path,
            document_type="python_changelog_release",
            quality=quality,
            seen_ids=seen_ids,
        )

        documents.append(result)

        document_type_counts["python_changelog_release"] += 1
        quality_counts[quality_status] += 1

        source_id = result["corpus_metadata"]["provenance"]["source_id"]
        source_counts[source_id] += 1

    # Write the final corpus.
    corpus_path = output_dir / "corpus.jsonl"

    with corpus_path.open("w", encoding="utf-8", newline="\n") as file:
        for document in documents:
            file.write(
                json.dumps(document, ensure_ascii=False) + "\n"
            )

    corpus_sha256 = hashlib.sha256(
        corpus_path.read_bytes()
    ).hexdigest()

    manifest = {
        "corpus_name": CORPUS_NAME,
        "corpus_version": CORPUS_VERSION,
        "builder_version": VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "corpus_file": "corpus.jsonl",
        "corpus_sha256": corpus_sha256,
        "documents_total": len(documents),
        "document_types": dict(document_type_counts),
        "quality_counts": dict(quality_counts),
        "source_counts": dict(source_counts),
        "training_approved": False,
        "source_files": {
            "documentation": str(docs_path),
            "changelog_directory": str(changelog_dir),
            "quality_report": str(quality_report_path),
        },
        "exclusions": {
            "parent_changelog_document": excluded_parent_changelog,
            "empty_changelog_documents": excluded_empty,
        },
    }

    write_json(
        output_dir / "corpus-manifest.json",
        manifest,
    )

    report = {
        "builder": "ETHERION Curated Corpus Builder",
        "version": VERSION,
        "input_documentation_records": input_docs_count,
        "input_changelog_files": input_changelog_count,
        "excluded_parent_changelog": excluded_parent_changelog,
        "excluded_empty_documents": excluded_empty,
        "documents_written": len(documents),
        "document_types": dict(document_type_counts),
        "quality_counts": dict(quality_counts),
        "unique_document_ids": len(seen_ids),
        "corpus_sha256": corpus_sha256,
        "training_approved": False,
        "status": "success",
    }

    write_json(
        output_dir / "build-report.json",
        report,
    )

    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Build a provenance-preserving ETHERION "
            "Python curated corpus."
        )
    )

    parser.add_argument(
        "--docs",
        type=Path,
        required=True,
        help="Main Python documentation JSONL file.",
    )

    parser.add_argument(
        "--changelog",
        type=Path,
        required=True,
        help="Directory containing split Changelog releases.",
    )

    parser.add_argument(
        "--quality-report",
        type=Path,
        required=True,
        help="Changelog quality classification report.",
    )

    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="New output directory for the curated corpus.",
    )

    args = parser.parse_args()

    print("=" * 64)
    print("ETHERION CURATED CORPUS BUILDER")
    print(f"Version: {VERSION}")
    print("=" * 64)

    try:
        report = build_corpus(
            docs_path=args.docs,
            changelog_dir=args.changelog,
            quality_report_path=args.quality_report,
            output_dir=args.output,
        )

    except Exception as error:
        print()
        print(f"BUILD FAILED: {error}")
        return 1

    print()
    print(f"Documentation records: {report['input_documentation_records']}")
    print(f"Changelog files:       {report['input_changelog_files']}")
    print(f"Parent Changelog skipped: {report['excluded_parent_changelog']}")
    print(f"Empty documents skipped: {report['excluded_empty_documents']}")
    print(f"Documents written:    {report['documents_written']}")
    print()

    print("DOCUMENT TYPES")

    for name, count in report["document_types"].items():
        print(f"{name:32} {count}")

    print()
    print("QUALITY DISTRIBUTION")

    for name, count in report["quality_counts"].items():
        print(f"{name:20} {count}")

    print()
    print(f"SHA-256: {report['corpus_sha256']}")
    print(f"Output:  {args.output}")
    print("Training approval: NOT GRANTED")
    print()
    print("CORPUS BUILD COMPLETED")

    return 0


if __name__ == "__main__":
    sys.exit(main())
