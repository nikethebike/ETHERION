
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    records = []

    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"{path.name}, line {line_number}: {exc}"
                ) from exc

            if not isinstance(record, dict):
                raise ValueError(
                    f"{path.name}, line {line_number}: expected object"
                )

            records.append(record)

    return records


def canonical(block: dict[str, Any]) -> str:
    return json.dumps(
        block,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def fingerprint(block: dict[str, Any]) -> str:
    return hashlib.sha256(
        canonical(block).encode("utf-8")
    ).hexdigest()


def check(condition: bool, message: str, errors: list[str]) -> None:
    if not condition:
        errors.append(message)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate ETHERION Changelog split integrity"
    )

    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)

    args = parser.parse_args()

    print("=" * 60)
    print("ETHERION CHANGELOG INTEGRITY VALIDATOR v0.1")
    print("=" * 60)

    errors: list[str] = []

    # 1. Load original Changelog.
    source_documents = load_jsonl(args.source)

    changelogs = [
        doc for doc in source_documents
        if doc.get("title") == "Changelog"
    ]

    check(
        len(changelogs) == 1,
        f"Expected one source Changelog, found {len(changelogs)}",
        errors,
    )

    if len(changelogs) != 1:
        raise RuntimeError("\n".join(errors))

    source = changelogs[0]
    source_blocks = source.get("blocks")

    if not isinstance(source_blocks, list):
        raise ValueError("Source blocks are missing or invalid")

    source_id = source.get("document_id")
    source_count = len(source_blocks)

    print(f"Source blocks: {source_count}")

    # 2. Load split report.
    report_path = args.output / "changelog-split-report.json"

    with report_path.open("r", encoding="utf-8") as file:
        report = json.load(file)

    check(
        report.get("source_document_id") == source_id,
        "Report source_document_id mismatch",
        errors,
    )

    check(
        report.get("coverage", {}).get("source_blocks") == source_count,
        "Report source block count mismatch",
        errors,
    )

    sections = report.get("sections", [])

    check(
        report.get("sections_created") == len(sections),
        "Report sections_created mismatch",
        errors,
    )

    # 3. Validate every release document and its source range.
    assigned_indices: list[int] = []
    section_blocks_total = 0
    filenames_seen: set[str] = set()

    for item in sections:
        filename = item.get("filename")

        if not isinstance(filename, str) or Path(filename).name != filename:
            errors.append(f"Invalid filename in report: {filename!r}")
            continue

        if filename in filenames_seen:
            errors.append(f"Duplicate filename: {filename}")
            continue

        filenames_seen.add(filename)

        path = args.output / filename

        if not path.is_file():
            errors.append(f"Missing release file: {filename}")
            continue

        try:
            records = load_jsonl(path)
        except Exception as exc:
            errors.append(f"Cannot read {filename}: {exc}")
            continue

        if len(records) != 1:
            errors.append(
                f"{filename}: expected one document, found {len(records)}"
            )
            continue

        document = records[0]
        metadata = document.get("metadata", {})
        blocks = document.get("blocks", [])

        check(
            document.get("title") == item.get("title"),
            f"{filename}: title mismatch",
            errors,
        )

        check(
            document.get("document_id") == item.get("document_id"),
            f"{filename}: document_id mismatch",
            errors,
        )

        check(
            metadata.get("parent_document_id") == source_id,
            f"{filename}: parent_document_id mismatch",
            errors,
        )

        check(
            metadata.get("training_approved") is False,
            f"{filename}: training_approved must be false",
            errors,
        )

        check(
            metadata.get("release_version") == item.get("release_version"),
            f"{filename}: release_version mismatch",
            errors,
        )

        check(
            metadata.get("release_stage") == item.get("release_stage"),
            f"{filename}: release_stage mismatch",
            errors,
        )

        check(
            metadata.get("release_number") == item.get("release_number"),
            f"{filename}: release_number mismatch",
            errors,
        )

        check(
            metadata.get("release_status") == item.get("release_status"),
            f"{filename}: release_status mismatch",
            errors,
        )

        check(
            metadata.get("block_count") == len(blocks),
            f"{filename}: block_count mismatch",
            errors,
        )

        check(
            item.get("blocks") == len(blocks),
            f"{filename}: report block count mismatch",
            errors,
        )

        start = metadata.get("source_block_start")
        end = metadata.get("source_block_end")

        if (
            not isinstance(start, int)
            or not isinstance(end, int)
            or start < 0
            or end < start
            or end >= source_count
        ):
            errors.append(f"{filename}: invalid source block range")
            continue

        expected_indices = list(range(start, end + 1))

        if len(blocks) != len(expected_indices):
            errors.append(f"{filename}: source range length mismatch")
            continue

        expected_blocks = source_blocks[start:end + 1]

        if [canonical(b) for b in blocks] != [
            canonical(b) for b in expected_blocks
        ]:
            errors.append(
                f"{filename}: content differs from original source range"
            )

        if not blocks or blocks[0].get("type") != "heading":
            errors.append(f"{filename}: missing first release heading")
        elif blocks[0].get("text") != document.get("title"):
            errors.append(f"{filename}: first heading does not match title")

        assigned_indices.extend(expected_indices)
        section_blocks_total += len(blocks)

    # 4. Check for overlaps and missing source positions.
    index_counts = Counter(assigned_indices)

    duplicates = [
        index for index, count in index_counts.items()
        if count > 1
    ]

    missing_indices = [
        index for index in range(source_count)
        if index not in index_counts
    ]

    check(
        not duplicates,
        f"Overlapping source indices: {duplicates[:20]}",
        errors,
    )

    # 5. Validate unassigned content against remaining source blocks.
    unassigned_path = args.output / "changelog-unassigned.jsonl"
    unassigned_blocks: list[dict[str, Any]] = []

    if unassigned_path.is_file():
        try:
            records = load_jsonl(unassigned_path)

            if len(records) != 1:
                errors.append(
                    "Unassigned file must contain exactly one document"
                )
            else:
                unassigned = records[0]
                unassigned_blocks = unassigned.get("blocks", [])

                check(
                    unassigned.get("metadata", {}).get(
                        "parent_document_id"
                    ) == source_id,
                    "Unassigned parent_document_id mismatch",
                    errors,
                )

                check(
                    unassigned.get("metadata", {}).get(
                        "training_approved"
                    ) is False,
                    "Unassigned training_approved must be false",
                    errors,
                )

        except Exception as exc:
            errors.append(f"Cannot read unassigned file: {exc}")

    remaining_source_blocks = [
        source_blocks[index] for index in missing_indices
    ]

    check(
        [canonical(b) for b in unassigned_blocks]
        == [canonical(b) for b in remaining_source_blocks],
        "Unassigned content does not match remaining source blocks",
        errors,
    )

    check(
        len(missing_indices) == len(unassigned_blocks),
        "Unassigned block count mismatch",
        errors,
    )

    # 6. Compare complete block fingerprints.
    source_fingerprints = Counter(
        fingerprint(block) for block in source_blocks
    )

    output_fingerprints = Counter(
        fingerprint(block)
        for block in (
            [
                block
                for item in sections
                for block in load_jsonl(args.output / item["filename"])[0].get(
                    "blocks", []
                )
            ]
            if all(
                (args.output / item["filename"]).is_file()
                for item in sections
            )
            else []
        ) + unassigned_blocks
    )

    check(
        source_fingerprints == output_fingerprints,
        "Global block fingerprint comparison failed",
        errors,
    )

    # 7. Verify coverage and report consistency.
    output_block_count = section_blocks_total + len(unassigned_blocks)

    check(
        output_block_count == source_count,
        "Total output block count differs from source",
        errors,
    )

    check(
        report.get("coverage", {}).get("assigned_blocks")
        == section_blocks_total,
        "Report assigned_blocks mismatch",
        errors,
    )

    check(
        report.get("coverage", {}).get("unassigned_blocks")
        == len(unassigned_blocks),
        "Report unassigned_blocks mismatch",
        errors,
    )

    # 8. Summary.
    print(f"Release sections:       {len(sections)}")
    print(f"Release blocks:         {section_blocks_total}")
    print(f"Unassigned blocks:      {len(unassigned_blocks)}")
    print(f"Total output blocks:    {output_block_count}")
    print(f"Overlapping indices:   {len(duplicates)}")
    print(f"Missing source indices: {len(missing_indices)}")

    print("\nVALIDATION RESULTS")

    if errors:
        print(f"FAILED: {len(errors)} issue(s)")

        for error in errors:
            print(f"  [ERROR] {error}")

        raise SystemExit(1)

    print("[PASS] Source document")
    print("[PASS] Release files and metadata")
    print("[PASS] Original source ranges")
    print("[PASS] Block order and content")
    print("[PASS] No overlapping source indices")
    print("[PASS] No missing source blocks")
    print("[PASS] Global block fingerprints")
    print("[PASS] Report consistency")

    print("\nCHANGELOG INTEGRITY VALIDATION PASSED")
    print("Training approval: NOT GRANTED")


if __name__ == "__main__":
    main()
