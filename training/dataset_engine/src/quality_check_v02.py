
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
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

DEFAULT_HTML_ROOT = (
    PROJECT_ROOT
    / "training"
    / "datasets"
    / "base-corpus-v0.1"
    / "raw"
    / "programming"
    / "python"
    / "html"
    / "python-3.13-docs-html"
)

DEFAULT_OUTPUT = (
    PROJECT_ROOT
    / "training"
    / "datasets"
    / "base-corpus-v0.1"
    / "curated"
    / "python-docs-integrity-report.json"
)


def normalize(value: str) -> str:
    return " ".join(value.split()).casefold()


def fingerprint(value: str) -> str:
    return hashlib.sha256(
        normalize(value).encode("utf-8")
    ).hexdigest()


def reconstruct_text(title: str, blocks: list[dict]) -> str:
    """Reproduce the HTML parser's text assembly logic."""

    parts = [f"# {title}"]

    for block in blocks:
        block_type = block.get("type")
        value = block.get("text", "")

        if not value:
            continue

        if block_type == "heading":
            level = block.get("level", 2)
            parts.append(f"{'#' * level} {value}")

        elif block_type == "code":
            parts.append(f"```python\n{value}\n```")

        else:
            parts.append(value)

    return "\n\n".join(parts).strip()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="ETHERION Dataset Integrity Engine v0.2"
    )

    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--html-root", type=Path, default=DEFAULT_HTML_ROOT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)

    args = parser.parse_args()

    print("ETHERION DATASET INTEGRITY ENGINE v0.2")
    print("=" * 52)

    if not args.input.is_file():
        print(f"ERROR: Dataset not found: {args.input}")
        return 1

    total = 0
    invalid_json = 0
    reconstruction_mismatches = 0
    missing_source_files = 0
    missing_metadata = 0
    duplicate_titles = 0
    empty_blocks = 0
    short_code_blocks = 0
    large_code_blocks = 0
    documents_with_indentation = 0

    issue_counts = Counter()
    block_types = Counter()
    section_counts = Counter()
    repeated_blocks = defaultdict(set)
    repeated_code = defaultdict(set)
    document_issues = []

    with args.input.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            total += 1

            try:
                document = json.loads(line)
            except json.JSONDecodeError:
                invalid_json += 1
                issue_counts["invalid_json"] += 1
                document_issues.append({
                    "line": line_number,
                    "issues": ["invalid_json"],
                })
                continue

            issues = []

            title = document.get("title", "")
            text = document.get("text", "")
            blocks = document.get("blocks", [])
            source = document.get("source", {})
            metadata = document.get("metadata", {})

            source_path = source.get("original_path", "")
            relative_path = Path(source_path)

            if not title or not text or not blocks:
                issues.append("missing_document_content")

            if not source_path:
                issues.append("missing_source_path")

            if not source.get("archive_sha256"):
                issues.append("missing_archive_hash")

            if not source.get("original_url"):
                issues.append("missing_original_url")

            if not metadata:
                issues.append("missing_metadata")

            if args.html_root.is_dir() and source_path:
                raw_path = args.html_root.joinpath(*relative_path.parts)

                if not raw_path.is_file():
                    missing_source_files += 1
                    issues.append("missing_raw_source")

            # Check whether stored text can be reconstructed
            # from the document's structured blocks.
            reconstructed = reconstruct_text(title, blocks)

            if reconstructed != text:
                reconstruction_mismatches += 1
                issues.append("text_reconstruction_mismatch")

            # Check title duplication.
            lines = text.splitlines()

            if len(lines) > 1 and lines[0] == lines[1]:
                duplicate_titles += 1
                issues.append("duplicate_title")

            # Analyze blocks and repeated fragments.
            for index, block in enumerate(blocks):
                if not isinstance(block, dict):
                    issues.append(f"invalid_block_{index}")
                    continue

                block_type = block.get("type", "unknown")
                value = block.get("text", "")

                block_types[block_type] += 1

                if block_type != "heading" and not value.strip():
                    empty_blocks += 1
                    issues.append("empty_block")

                if len(value.strip()) >= 40:
                    block_hash = fingerprint(value)
                    repeated_blocks[block_hash].add(source_path)

                if block_type == "code":
                    if len(value.strip()) < 10:
                        short_code_blocks += 1

                    if len(value) > 10000:
                        large_code_blocks += 1

                    if "\n    " in value or "\n\t" in value:
                        documents_with_indentation += 1

                    if len(value.strip()) >= 40:
                        code_hash = fingerprint(value)
                        repeated_code[code_hash].add(source_path)

            section = source_path.replace("\\", "/").split("/")[0]
            section_counts[section or "unknown"] += 1

            if not metadata or not source_path:
                missing_metadata += 1

            for issue in set(issues):
                issue_counts[issue] += 1

            if issues:
                document_issues.append({
                    "line": line_number,
                    "title": title,
                    "source_path": source_path,
                    "issues": sorted(set(issues)),
                })

    repeated_fragments = [
        {
            "hash": digest,
            "document_count": len(paths),
            "source_paths": sorted(paths),
        }
        for digest, paths in repeated_blocks.items()
        if len(paths) > 1
    ]

    repeated_code_fragments = [
        {
            "hash": digest,
            "document_count": len(paths),
            "source_paths": sorted(paths),
        }
        for digest, paths in repeated_code.items()
        if len(paths) > 1
    ]

    report = {
        "engine": "ETHERION Dataset Integrity Engine",
        "version": "0.2",
        "dataset": str(args.input),
        "training_approved": False,
        "statistics": {
            "documents_total": total,
            "invalid_json": invalid_json,
            "reconstruction_mismatches": reconstruction_mismatches,
            "missing_source_files": missing_source_files,
            "missing_metadata": missing_metadata,
            "duplicate_titles": duplicate_titles,
            "empty_blocks": empty_blocks,
            "short_code_blocks": short_code_blocks,
            "large_code_blocks": large_code_blocks,
            "documents_with_indentation": documents_with_indentation,
            "block_types": dict(sorted(block_types.items())),
            "sections": dict(sorted(section_counts.items())),
        },
        "repeated_fragments": {
            "count": len(repeated_fragments),
            "items": repeated_fragments,
        },
        "repeated_code_fragments": {
            "count": len(repeated_code_fragments),
            "items": repeated_code_fragments,
        },
        "issues": dict(sorted(issue_counts.items())),
        "documents_with_issues": document_issues,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)

    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"Documents:                 {total}")
    print(f"Invalid JSON:              {invalid_json}")
    print(f"Reconstruction mismatches: {reconstruction_mismatches}")
    print(f"Missing raw sources:       {missing_source_files}")
    print(f"Missing metadata:          {missing_metadata}")
    print(f"Duplicate titles:          {duplicate_titles}")
    print(f"Empty blocks:              {empty_blocks}")
    print(f"Short code blocks:         {short_code_blocks}")
    print(f"Large code blocks:         {large_code_blocks}")
    print(f"Documents with indentation: {documents_with_indentation}")
    print(f"Repeated fragments:        {len(repeated_fragments)}")
    print(f"Repeated code fragments:   {len(repeated_code_fragments)}")

    print(f"\nReport: {args.output}")
    print("Training approval: NOT GRANTED")

    return 2 if (
        invalid_json
        or reconstruction_mismatches
        or missing_source_files
        or missing_metadata
        or duplicate_titles
        or empty_blocks
    ) else 0


if __name__ == "__main__":
    raise SystemExit(main())
