
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any


VERSION = "0.1"

EXPECTED_DOCUMENT_TYPES = {
    "python_documentation",
    "python_changelog_release",
}

EXPECTED_QUALITY_STATUSES = {
    "not_evaluated",
    "valid",
    "minimal",
    "review_required",
}


def load_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid JSON in {path}: {error}") from error

    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {path}")

    return data


def validate_sha256(value: Any) -> bool:
    if not isinstance(value, str):
        return False

    return bool(re.fullmatch(r"[a-fA-F0-9]{64}", value))


def validate_record(
    record: dict[str, Any],
    line_number: int,
    seen_ids: set[str],
    document_types: Counter,
    quality_counts: Counter,
    source_counts: Counter,
) -> list[str]:
    issues: list[str] = []

    document_id = record.get("document_id")

    if not isinstance(document_id, str) or not document_id.strip():
        issues.append("missing_document_id")
    elif document_id in seen_ids:
        issues.append("duplicate_document_id")
    else:
        seen_ids.add(document_id)

    title = record.get("title")

    if not isinstance(title, str) or not title.strip():
        issues.append("missing_title")

    text = record.get("text")

    if not isinstance(text, str) or not text.strip():
        issues.append("missing_or_empty_text")

    blocks = record.get("blocks")

    if not isinstance(blocks, list) or not blocks:
        issues.append("missing_or_empty_blocks")
    else:
        for index, block in enumerate(blocks):
            if not isinstance(block, dict):
                issues.append(f"invalid_block_{index}")
                continue

            if not isinstance(block.get("type"), str):
                issues.append(f"missing_block_type_{index}")

            if not isinstance(block.get("text"), str):
                issues.append(f"missing_block_text_{index}")

    source = record.get("source")

    if not isinstance(source, dict):
        issues.append("missing_source_metadata")
        source = {}

    for field in ("source_id", "original_path", "original_url"):
        if not isinstance(source.get(field), str) or not source[field].strip():
            issues.append(f"missing_source_{field}")

    archive_hash = (
        source.get("archive_sha256")
        or source.get("sha256")
    )

    if not validate_sha256(archive_hash):
        issues.append("invalid_source_archive_sha256")

    if source.get("training_approved") is not False:
        issues.append("source_training_approval_not_false")

    corpus_metadata = record.get("corpus_metadata")

    if not isinstance(corpus_metadata, dict):
        issues.append("missing_corpus_metadata")
        corpus_metadata = {}

    if corpus_metadata.get("training_approved") is not False:
        issues.append("corpus_training_approval_not_false")

    document_type = corpus_metadata.get("document_type")

    if document_type not in EXPECTED_DOCUMENT_TYPES:
        issues.append("invalid_document_type")
    else:
        document_types[document_type] += 1

    quality = corpus_metadata.get("quality")

    if quality not in EXPECTED_QUALITY_STATUSES:
        issues.append("invalid_quality_status")
    else:
        quality_counts[quality] += 1

    provenance = corpus_metadata.get("provenance")

    if not isinstance(provenance, dict):
        issues.append("missing_provenance")
        provenance = {}

    for field in ("source_id", "original_path", "original_url"):
        if provenance.get(field) != source.get(field):
            issues.append(f"provenance_mismatch_{field}")

    if provenance.get("archive_sha256") != archive_hash:
        issues.append("provenance_mismatch_archive_sha256")

    if provenance.get("training_approved") is not False:
        issues.append("provenance_training_approval_not_false")

    if provenance.get("license_status") != source.get("license_status"):
        issues.append("provenance_mismatch_license_status")

    if source.get("source_id"):
        source_counts[source["source_id"]] += 1


    if document_type == "python_changelog_release":
        metadata = record.get("metadata")

        if not isinstance(metadata, dict):
            issues.append("missing_release_metadata")
        else:
            release_stage = metadata.get("release_stage")

            required_fields = (
                "release_stage",
                "release_status",
            )

            for field in required_fields:
                if not metadata.get(field):
                    issues.append(f"missing_{field}")

            # Numbered releases must have a version.
            # Python next is a development document.
            if (
                release_stage != "development"
                and not metadata.get("release_version")
            ):
                issues.append("missing_release_version")

            if (
                release_stage == "development"
                and metadata.get("release_version") is not None
            ):
                issues.append("unexpected_development_version")

            for field in (
                "release_version",
                "release_stage",
                "release_status",
            ):
                if (
                    corpus_metadata.get(field)
                    != metadata.get(field)
                ):
                    issues.append(
                        f"release_metadata_mismatch_{field}"
                    )


    return [
        f"line_{line_number}:{issue}"
        for issue in issues
    ]


def validate_corpus(
    corpus_path: Path,
    manifest_path: Path,
    build_report_path: Path,
    output_path: Path,
) -> dict[str, Any]:
    for path in (corpus_path, manifest_path, build_report_path):
        if not path.is_file():
            raise FileNotFoundError(f"Required file not found: {path}")

    manifest = load_json(manifest_path)
    build_report = load_json(build_report_path)

    actual_hash = hashlib.sha256(
        corpus_path.read_bytes()
    ).hexdigest()

    manifest_hash = manifest.get("corpus_sha256")

    issues: list[str] = []

    if not validate_sha256(manifest_hash):
        issues.append("manifest_invalid_sha256")
    elif actual_hash != manifest_hash:
        issues.append("corpus_sha256_mismatch")

    if manifest.get("training_approved") is not False:
        issues.append("manifest_training_approval_not_false")

    if build_report.get("training_approved") is not False:
        issues.append("build_report_training_approval_not_false")

    if manifest.get("corpus_file") != corpus_path.name:
        issues.append("manifest_corpus_filename_mismatch")

    seen_ids: set[str] = set()
    document_types = Counter()
    quality_counts = Counter()
    source_counts = Counter()

    records_total = 0
    invalid_records = 0
    record_issues: list[dict[str, Any]] = []

    with corpus_path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                issues.append(f"empty_line_{line_number}")
                continue

            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                invalid_records += 1
                record_issues.append({
                    "line": line_number,
                    "issues": ["invalid_json"],
                })
                continue

            records_total += 1

            if not isinstance(record, dict):
                invalid_records += 1
                record_issues.append({
                    "line": line_number,
                    "issues": ["record_is_not_object"],
                })
                continue

            current_issues = validate_record(
                record=record,
                line_number=line_number,
                seen_ids=seen_ids,
                document_types=document_types,
                quality_counts=quality_counts,
                source_counts=source_counts,
            )

            if current_issues:
                invalid_records += 1
                record_issues.append({
                    "line": line_number,
                    "document_id": record.get("document_id"),
                    "issues": current_issues,
                })

    unique_ids = len(seen_ids)

    expected_total = manifest.get("documents_total")

    if expected_total != records_total:
        issues.append("manifest_document_count_mismatch")

    if build_report.get("documents_written") != records_total:
        issues.append("build_report_document_count_mismatch")

    if manifest.get("document_types") != dict(document_types):
        issues.append("manifest_document_types_mismatch")

    if manifest.get("quality_counts") != dict(quality_counts):
        issues.append("manifest_quality_counts_mismatch")

    if manifest.get("source_counts") != dict(source_counts):
        issues.append("manifest_source_counts_mismatch")

    if build_report.get("document_types") != dict(document_types):
        issues.append("build_report_document_types_mismatch")

    if build_report.get("quality_counts") != dict(quality_counts):
        issues.append("build_report_quality_counts_mismatch")

    if unique_ids != records_total - invalid_records:
        # Duplicate IDs are also reported at record level.
        pass

    if invalid_records:
        issues.append("invalid_records_present")

    status = "passed" if not issues else "failed"

    report = {
        "validator": "ETHERION Curated Corpus Integrity Validator",
        "version": VERSION,
        "status": status,
        "corpus_file": str(corpus_path),
        "records_total": records_total,
        "unique_document_ids": unique_ids,
        "invalid_records": invalid_records,
        "document_types": dict(document_types),
        "quality_counts": dict(quality_counts),
        "source_counts": dict(source_counts),
        "manifest_sha256": manifest_hash,
        "actual_sha256": actual_hash,
        "sha256_match": actual_hash == manifest_hash,
        "training_approved": False,
        "issues": issues,
        "record_issues": record_issues,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)

    output_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate an ETHERION curated corpus."
    )

    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--build-report", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)

    args = parser.parse_args()

    print("=" * 64)
    print("ETHERION CURATED CORPUS INTEGRITY VALIDATOR")
    print(f"Version: {VERSION}")
    print("=" * 64)

    try:
        report = validate_corpus(
            corpus_path=args.corpus,
            manifest_path=args.manifest,
            build_report_path=args.build_report,
            output_path=args.output,
        )
    except Exception as error:
        print()
        print(f"VALIDATION ERROR: {error}")
        return 1

    print()
    print(f"Records:             {report['records_total']}")
    print(f"Unique document IDs: {report['unique_document_ids']}")
    print(f"Invalid records:     {report['invalid_records']}")
    print(f"SHA-256 match:       {report['sha256_match']}")
    print()

    print("DOCUMENT TYPES")

    for name, count in report["document_types"].items():
        print(f"{name:32} {count}")

    print()
    print("QUALITY DISTRIBUTION")

    for name, count in report["quality_counts"].items():
        print(f"{name:20} {count}")

    print()
    print(f"Status: {report['status'].upper()}")
    print(f"Report: {args.output}")
    print("Training approval: NOT GRANTED")

    if report["issues"]:
        print()
        print("ISSUES:")

        for issue in report["issues"]:
            print(f"- {issue}")

        for item in report["record_issues"][:20]:
            print(f"Record: {item}")

        return 1

    print()
    print("CURATED CORPUS INTEGRITY VALIDATION PASSED")

    return 0


if __name__ == "__main__":
    sys.exit(main())
