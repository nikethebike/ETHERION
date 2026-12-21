
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any


VERSION_PATTERN = re.compile(
    r"^Python (?P<version>\d+\.\d+(?:\.\d+)?) "
    r"(?P<stage>final|release candidate|beta|alpha)"
    r"(?: (?P<number>\d+))?$",
    re.IGNORECASE,
)

DEVELOPMENT_PATTERN = re.compile(
    r"^Python next$",
    re.IGNORECASE,
)


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    documents = []

    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            try:
                document = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSON at line {line_number}: {exc}"
                ) from exc

            if not isinstance(document, dict):
                raise ValueError(
                    f"Expected an object at line {line_number}"
                )

            documents.append(document)

    return documents


def write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8", newline="\n") as file:
        for record in records:
            file.write(
                json.dumps(record, ensure_ascii=False) + "\n"
            )


def make_document_id(source_id: str, label: str) -> str:
    payload = f"{source_id}:{label}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def parse_release_heading(label: str) -> dict[str, Any]:
    label = label.strip()

    if DEVELOPMENT_PATTERN.fullmatch(label):
        return {
            "version": None,
            "stage": "development",
            "number": None,
            "status": "development",
            "slug": "next",
        }

    match = VERSION_PATTERN.fullmatch(label)

    if not match:
        raise ValueError(
            f"Unsupported release heading: {label!r}"
        )

    version = match.group("version")
    stage = match.group("stage").lower()
    number = match.group("number")

    if stage == "final":
        if number is not None:
            raise ValueError(
                f"Final release cannot have a stage number: {label}"
            )

        status = "final_release"
        slug = f"{version}-final"

    else:
        if number is None:
            raise ValueError(
                f"Pre-release number is missing: {label}"
            )

        number = int(number)

        if stage == "release candidate":
            status = "release_candidate"
            slug = f"{version}-rc{number}"
        elif stage == "beta":
            status = "beta"
            slug = f"{version}-beta{number}"
        elif stage == "alpha":
            status = "alpha"
            slug = f"{version}-alpha{number}"
        else:
            raise ValueError(
                f"Unsupported release stage: {stage}"
            )

    return {
        "version": version,
        "stage": stage,
        "number": number,
        "status": status,
        "slug": slug,
    }


def render_block(block: dict[str, Any]) -> str:
    block_type = block.get("type", "")
    block_text = str(block.get("text", "")).strip()

    if not block_text:
        return ""

    if block_type == "heading":
        level = max(1, min(int(block.get("level", 1)), 6))
        return f'{"#" * level} {block_text}'

    return block_text


def build_document(
    original: dict[str, Any],
    label: str,
    release: dict[str, Any],
    blocks: list[dict[str, Any]],
    start_index: int,
    end_index: int,
) -> dict[str, Any]:

    source = dict(original.get("source", {}))
    metadata = dict(original.get("metadata", {}))

    text = "\n\n".join(
        rendered
        for block in blocks
        if (rendered := render_block(block))
    )

    metadata.update({
        "document_type": "changelog_release",
        "release_label": label,
        "release_version": release["version"],
        "release_stage": release["stage"],
        "release_number": release["number"],
        "release_status": release["status"],
        "parent_document_id": original.get("document_id"),
        "source_block_start": start_index,
        "source_block_end": end_index,
        "block_count": len(blocks),
        "code_blocks": 0,
        "content_length": len(text),
        "training_approved": False,
    })

    return {
        "document_id": make_document_id(
            str(original.get("document_id", "unknown")),
            label,
        ),
        "title": label,
        "text": text,
        "source": source,
        "metadata": metadata,
        "blocks": blocks,
    }


def make_filename(release: dict[str, Any]) -> str:
    return f"changelog-python-{release['slug']}.jsonl"


def split_document(
    document: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:

    blocks = document.get("blocks")

    if not isinstance(blocks, list):
        raise ValueError("Changelog document has no valid blocks list")

    sections = []
    unassigned = []

    current_label = None
    current_release = None
    current_blocks = []
    current_start = None

    for index, block in enumerate(blocks):
        if not isinstance(block, dict):
            raise ValueError(f"Invalid block at index {index}")

        is_level_two = (
            block.get("type") == "heading"
            and block.get("level") == 2
        )

        if is_level_two:
            label = str(block.get("text", "")).strip()

            # Every level-2 heading in this Changelog must
            # describe a recognized Python release.
            release = parse_release_heading(label)

            if current_label is not None:
                sections.append(
                    build_document(
                        document,
                        current_label,
                        current_release,
                        current_blocks,
                        current_start,
                        index - 1,
                    )
                )
            elif current_blocks:
                unassigned.extend(current_blocks)

            current_label = label
            current_release = release
            current_blocks = [block]
            current_start = index

        elif current_label is None:
            unassigned.append(block)

        else:
            current_blocks.append(block)

    if current_label is not None:
        sections.append(
            build_document(
                document,
                current_label,
                current_release,
                current_blocks,
                current_start,
                len(blocks) - 1,
            )
        )

    labels = [section["title"] for section in sections]
    filenames = [
        make_filename(parse_release_heading(label))
        for label in labels
    ]

    if len(labels) != len(set(labels)):
        raise ValueError("Duplicate release headings detected")

    if len(filenames) != len(set(filenames)):
        raise ValueError("Duplicate output filenames detected")

    assigned_count = sum(
        len(section["blocks"]) for section in sections
    )

    coverage = {
        "source_blocks": len(blocks),
        "assigned_blocks": assigned_count,
        "unassigned_blocks": len(unassigned),
        "coverage_valid": (
            assigned_count + len(unassigned) == len(blocks)
        ),
    }

    return sections, unassigned, coverage


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Split Python Changelog into release documents"
    )

    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)

    args = parser.parse_args()

    print("=" * 60)
    print("ETHERION CHANGELOG SPLITTER v0.2")
    print("=" * 60)

    documents = load_jsonl(args.input)

    changelogs = [
        document
        for document in documents
        if document.get("title") == "Changelog"
    ]

    if len(changelogs) != 1:
        raise ValueError(
            f"Expected exactly one Changelog document, "
            f"found {len(changelogs)}"
        )

    original = changelogs[0]

    sections, unassigned, coverage = split_document(original)

    if not sections:
        raise ValueError("No release sections found")

    output_dir = args.output

    # Refuse to overwrite existing output.
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(
            f"Output directory is not empty: {output_dir}\n"
            "Choose a new output directory."
        )

    output_dir.mkdir(parents=True, exist_ok=True)

    stage_counts = Counter(
        section["metadata"]["release_stage"]
        for section in sections
    )

    for section in sections:
        release = parse_release_heading(section["title"])
        filename = make_filename(release)

        write_jsonl(
            output_dir / filename,
            [section],
        )

    if unassigned:
        unassigned_text = "\n\n".join(
            filter(None, (render_block(b) for b in unassigned))
        )

        write_jsonl(
            output_dir / "changelog-unassigned.jsonl",
            [{
                "document_id": make_document_id(
                    str(original.get("document_id", "unknown")),
                    "unassigned",
                ),
                "title": "Changelog unassigned content",
                "text": unassigned_text,
                "source": original.get("source", {}),
                "metadata": {
                    "document_type": "changelog_unassigned",
                    "parent_document_id": original.get("document_id"),
                    "training_approved": False,
                    "block_count": len(unassigned),
                },
                "blocks": unassigned,
            }],
        )

    report = {
        "engine": "ETHERION CHANGELOG SPLITTER",
        "version": "0.2",
        "source_document_id": original.get("document_id"),
        "source_title": original.get("title"),
        "source_path": original.get("source", {}).get("original_path"),
        "training_approved": False,
        "sections_created": len(sections),
        "stage_counts": dict(stage_counts),
        "unassigned_documents_created": bool(unassigned),
        "coverage": coverage,
        "sections": [
            {
                "title": section["title"],
                "document_id": section["document_id"],
                "blocks": len(section["blocks"]),
                "filename": make_filename(
                    parse_release_heading(section["title"])
                ),
                "release_version": section["metadata"]["release_version"],
                "release_stage": section["metadata"]["release_stage"],
                "release_number": section["metadata"]["release_number"],
                "release_status": section["metadata"]["release_status"],
            }
            for section in sections
        ],
    }

    report_path = output_dir / "changelog-split-report.json"

    with report_path.open("w", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)

    print(f"Source blocks:       {coverage['source_blocks']}")
    print(f"Release sections:    {len(sections)}")

    for stage, count in sorted(stage_counts.items()):
        print(f"{stage:22} {count}")

    print(f"Unassigned blocks:   {coverage['unassigned_blocks']}")
    print(f"Coverage valid:      {coverage['coverage_valid']}")
    print(f"Output:              {output_dir}")
    print(f"Report:              {report_path}")

    if not coverage["coverage_valid"]:
        raise RuntimeError("Block coverage validation failed")

    print("\nSPLITTING COMPLETE")
    print("Training approval: NOT GRANTED")


if __name__ == "__main__":
    main()
