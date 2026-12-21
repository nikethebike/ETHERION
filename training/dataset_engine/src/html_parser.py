from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys

from collections import Counter
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup, Tag


PROJECT_ROOT = Path(__file__).resolve().parents[3]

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

DEFAULT_METADATA = (
    PROJECT_ROOT
    / "training"
    / "datasets"
    / "base-corpus-v0.1"
    / "raw"
    / "programming"
    / "python"
    / "source-metadata.json"
)

DEFAULT_OUTPUT = (
    PROJECT_ROOT
    / "training"
    / "datasets"
    / "base-corpus-v0.1"
    / "curated"
    / "python-docs-3.13.jsonl"
)

SOURCE_ID = "python-docs-001"
DOCS_VERSION = "3.13"
DOCS_BASE_URL = "https://docs.python.org/3.13/"

EXCLUDED_DIRECTORIES = {
    "_static",
    "_images",
    "_sources",
    "_downloads",
}

EXCLUDED_FILES = {
    "search.html",
    "genindex.html",
    "py-modindex.html",
}


def normalize_text(value: str) -> str:
    """Normalize ordinary documentation text."""

    value = value.replace("\xa0", " ")
    value = value.replace("\r\n", "\n")
    value = value.replace("\r", "\n")

    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in value.split("\n")]

    result = "\n".join(lines)
    result = re.sub(r"\n{3,}", "\n\n", result)

    return result.strip()


def normalize_code(value: str) -> str:
    """Preserve indentation and line structure in code."""

    value = value.replace("\r\n", "\n")
    value = value.replace("\r", "\n")
    return value.strip("\n")


def get_text(node: Tag) -> str:
    return normalize_text(node.get_text(" ", strip=True))


def extract_list(node: Tag) -> str:
    items = []

    for item in node.find_all("li", recursive=False):
        text = get_text(item)

        if text:
            items.append(f"- {text}")

    return "\n".join(items)


def extract_definition_list(node: Tag) -> str:
    entries = []

    terms = node.find_all("dt", recursive=False)
    descriptions = node.find_all("dd", recursive=False)

    for index, term in enumerate(terms):
        term_text = get_text(term)

        description = get_text(descriptions[index]) if index < len(descriptions) else ""

        if term_text or description:
            entries.append(f"{term_text}\n{description}".strip())

    return "\n\n".join(entries)


def extract_table(node: Tag) -> str:
    rows = []

    for row in node.find_all("tr"):
        cells = []

        for cell in row.find_all(["th", "td"], recursive=False):
            cells.append(get_text(cell))

        if cells:
            rows.append(" | ".join(cells))

    return "\n".join(rows)


def extract_blocks(container: Tag) -> list[dict[str, Any]]:
    """Extract documentation blocks in their original order."""

    blocks: list[dict[str, Any]] = []

    def walk(node: Tag) -> None:
        for child in node.children:
            if not isinstance(child, Tag):
                continue

            name = child.name.lower()

            classes = set(child.get("class", []))

            if name in {"script", "style", "noscript"}:
                continue

            if "toctree-wrapper" in classes:
                continue

            if name in {"h1", "h2", "h3", "h4", "h5", "h6"}:
                value = get_text(child)

                if value:
                    blocks.append(
                        {
                            "type": "heading",
                            "level": int(name[1]),
                            "text": value,
                        }
                    )

                continue

            if name == "pre":
                value = normalize_code(child.get_text())

                if value:
                    blocks.append(
                        {
                            "type": "code",
                            "text": value,
                        }
                    )

                continue

            if name == "p":
                value = get_text(child)

                if value:
                    blocks.append(
                        {
                            "type": "paragraph",
                            "text": value,
                        }
                    )

                continue

            if name in {"ul", "ol"}:
                value = extract_list(child)

                if value:
                    blocks.append(
                        {
                            "type": "list",
                            "text": value,
                        }
                    )

                continue

            if name == "dl":
                value = extract_definition_list(child)

                if value:
                    blocks.append(
                        {
                            "type": "definitions",
                            "text": value,
                        }
                    )

                continue

            if name == "table":
                value = extract_table(child)

                if value:
                    blocks.append(
                        {
                            "type": "table",
                            "text": value,
                        }
                    )

                continue

            if name == "blockquote":
                value = get_text(child)

                if value:
                    blocks.append(
                        {
                            "type": "blockquote",
                            "text": value,
                        }
                    )

                continue

            if "admonition" in classes:
                title = child.find(class_="admonition-title")

                value = get_text(child)

                if value:
                    blocks.append(
                        {
                            "type": "admonition",
                            "title": get_text(title) if title else "",
                            "text": value,
                        }
                    )

                continue

            # Sphinx wraps highlighted code in div.highlight-*.
            # Process its <pre> once, without traversing it twice.
            if any(class_name.startswith("highlight") for class_name in classes):
                pre = child.find("pre")

                if pre:
                    value = normalize_code(pre.get_text())

                    if value:
                        blocks.append(
                            {
                                "type": "code",
                                "text": value,
                            }
                        )

                continue

            # Generic containers, including section and document divs.
            walk(child)

    walk(container)

    return blocks


def blocks_to_text(
    title: str,
    blocks: list[dict[str, Any]],
) -> str:
    """Build a training-friendly text representation."""

    parts = [f"# {title}"]

    for block in blocks:
        block_type = block["type"]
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


def should_skip(path: Path, root: Path) -> bool:
    relative = path.relative_to(root)
    filename = path.name.lower()

    if filename in EXCLUDED_FILES:
        return True

    if filename.startswith("genindex-"):
        return True

    if any(
        part.lower() in EXCLUDED_DIRECTORIES
        for part in relative.parts
    ):
        return True

    return False



def parse_html(
    path: Path,
    root: Path,
    archive_sha256: str,
) -> dict[str, Any] | None:

    relative_path = path.relative_to(root).as_posix()

    try:
        html = path.read_text(
            encoding="utf-8",
            errors="replace",
        )

        soup = BeautifulSoup(html, "html.parser")

        title_tag = soup.find("title")

        if title_tag:
            title = normalize_text(title_tag.get_text())
            title = re.sub(
                r"\s*[-—]\s*Python 3\.13(?:\.\d+)? documentation$",
                "",
                title,
            )
        else:
            title = path.stem

        # The actual Sphinx content container found in the
        # downloaded Python 3.13 documentation.
        main = soup.find(
            "div",
            attrs={"role": "main"},
        )

        if main is None:
            return None

        # Remove non-content elements before extraction.
        for element in main.select(".toctree-wrapper, .headerlink, .viewcode-link"):
            element.decompose()

        blocks = extract_blocks(main)

        if not blocks:
            return None

        content = blocks_to_text(title, blocks)

        if len(content) < 100:
            return None

        original_url = DOCS_BASE_URL + relative_path

        return {
            "document_id": hashlib.sha256(relative_path.encode("utf-8")).hexdigest(),
            "text": content,
            "title": title,
            "source": {
                "source_id": SOURCE_ID,
                "source_name": "Python Official Documentation",
                "docs_version": DOCS_VERSION,
                "original_path": relative_path,
                "original_url": original_url,
                "archive_sha256": archive_sha256,
                "license_status": "candidate",
                "training_approved": False,
            },
            "metadata": {
                "language": "en",
                "category": "programming",
                "format": "html",
                "block_count": len(blocks),
                "code_blocks": sum(block["type"] == "code" for block in blocks),
                "content_length": len(content),
            },
            "blocks": blocks,
        }

    except Exception as error:
        raise RuntimeError(f"Failed to parse {relative_path}: {error}") from error


def load_source_metadata(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Source metadata not found: {path}")

    data = json.loads(path.read_text(encoding="utf-8"))

    if data.get("source_id") != SOURCE_ID:
        raise ValueError(f"Source metadata source_id does not match {SOURCE_ID}")

    if data.get("training_approved") is True:
        raise ValueError("Unexpected training approval in source metadata.")

    archive_sha256 = (
    data.get("sha256")
    or data.get("archive_sha256")
)

    if not archive_sha256:
        raise ValueError("Archive SHA-256 is missing from source metadata.")

    return data


def main() -> int:
    parser = argparse.ArgumentParser(
        description="ETHERION Python Documentation HTML Parser"
    )

    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_HTML_ROOT,
    )

    parser.add_argument(
        "--metadata",
        type=Path,
        default=DEFAULT_METADATA,
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
    )

    args = parser.parse_args()

    print("ETHERION PYTHON HTML PARSER v0.1")
    print("=" * 48)

    if not args.input.is_dir():
        print(f"ERROR: HTML directory not found: {args.input}")
        return 1

    source_metadata = load_source_metadata(args.metadata)
    archive_sha256 = (
    source_metadata.get("sha256")
    or source_metadata.get("archive_sha256")
)

    html_files = sorted(
        path for path in args.input.rglob("*.html") if not should_skip(path, args.input)
    )

    print(f"HTML files found: {len(html_files)}")
    print(f"Source:           {SOURCE_ID}")
    print(f"Docs version:     {DOCS_VERSION}")
    print(f"Archive SHA-256:  {archive_sha256[:16]}...")
    print()

    args.output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    report = {
        "parser": "ETHERION Python HTML Parser",
        "parser_version": "0.1",
        "source_id": SOURCE_ID,
        "docs_version": DOCS_VERSION,
        "archive_sha256": archive_sha256,
        "input_directory": str(args.input),
        "output_file": str(args.output),
        "training_approved": False,
        "files_found": len(html_files),
        "documents_created": 0,
        "files_skipped": 0,
        "errors": 0,
        "total_characters": 0,
        "total_code_blocks": 0,
        "block_types": {},
    }

    block_counter: Counter[str] = Counter()

    with args.output.open(
        "w",
        encoding="utf-8",
        newline="\n",
    ) as output_file:
        for index, path in enumerate(html_files, start=1):
            try:
                document = parse_html(
                    path,
                    args.input,
                    archive_sha256,
                )

                if document is None:
                    report["files_skipped"] += 1
                    continue

                output_file.write(
                    json.dumps(
                        document,
                        ensure_ascii=False,
                    )
                    + "\n"
                )

                report["documents_created"] += 1
                report["total_characters"] += len(document["text"])

                report["total_code_blocks"] += document["metadata"]["code_blocks"]

                for block in document["blocks"]:
                    block_counter[block["type"]] += 1

                if index % 50 == 0:
                    print(f"Processed: {index}/{len(html_files)}")

            except Exception as error:
                report["errors"] += 1
                print(f"ERROR: {error}", file=sys.stderr)

    report["block_types"] = dict(sorted(block_counter.items()))

    report_path = args.output.with_name("python-docs-parser-report.json")

    report_path.write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print()
    print("PARSER COMPLETE")
    print("=" * 48)
    print(f"Files found:       {report['files_found']}")
    print(f"Documents created: {report['documents_created']}")
    print(f"Files skipped:     {report['files_skipped']}")
    print(f"Errors:            {report['errors']}")
    print(f"Characters:        {report['total_characters']:,}")
    print(f"Code blocks:       {report['total_code_blocks']:,}")
    print()
    print(f"Dataset: {args.output}")
    print(f"Report:  {report_path}")
    print()
    print("Training approval: NOT GRANTED")

    return 1 if report["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
