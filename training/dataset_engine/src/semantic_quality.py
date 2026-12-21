
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import asdict, dataclass
from typing import Any


ENGINE_VERSION = "0.1.3"

QUALITY_THRESHOLDS = {
    "excellent": 90,
    "good": 75,
    "review_required": 50,
    "poor": 1,
}

HTML_ARTIFACT_PATTERN = re.compile(
    r"<\s*/?\s*(?:html|body|div|span|script|style|nav|"
    r"iframe|meta|link)\b[^>]*>",
    re.IGNORECASE,
)

HTML_DOCUMENT_PATTERN = re.compile(
    r"<!doctype\s+html\b|"
    r"<html(?:\s[^>]*)?>\s*<head(?:\s[^>]*)?>|"
    r"<body(?:\s[^>]*)?>\s*<(?:div|main|header|nav)\b",
    re.IGNORECASE | re.DOTALL,
)

REPLACEMENT_CHARACTER_EXPLANATION_PATTERN = re.compile(
    r"(?:"
    r"U\+FFFD|"
    r"replacement character|"
    r"replace(?:ment)? character|"
    r"official unicode replacement|"
    r"unicode replacement character"
    r")",
    re.IGNORECASE,
)

NAVIGATION_PATTERN = re.compile(
    r"^(?:skip to (?:main )?content|"
    r"previous|next|table of contents|"
    r"index|search this documentation)$",
    re.IGNORECASE,
)

WHITESPACE_PATTERN = re.compile(r"\s+")

DOCUMENT_ID_PATTERN = re.compile(r"^[a-f0-9]{64}$")
SHA256_PATTERN = re.compile(r"^[a-f0-9]{64}$")

ALLOWED_DOCUMENT_TYPES = {
    "python_documentation",
    "python_changelog_release",
}

ALLOWED_QUALITY_VALUES = {
    "not_evaluated",
    "valid",
    "minimal",
    "review_required",
    "empty",
}


@dataclass
class QualityIssue:
    code: str
    severity: str
    message: str


@dataclass
class DocumentQuality:
    document_id: str
    score: int
    classification: str
    issues: list[dict[str, str]]
    metrics: dict[str, Any]


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFC", value)
    value = value.replace("\x00", "")
    return WHITESPACE_PATTERN.sub(" ", value).strip()


def extract_paragraphs(blocks: list[dict]) -> list[str]:
    paragraphs = []

    for block in blocks:
        if not isinstance(block, dict):
            continue

        block_type = block.get("type")

        if block_type in ("paragraph", "list", "blockquote"):
            value = block.get("text", "")

            if isinstance(value, str) and value.strip():
                paragraphs.append(value.strip())

    return paragraphs


def analyze_repeated_paragraphs(
    blocks: list[dict],
) -> dict[str, int]:
    """
    Classify repeated paragraphs using section and example context.

    Repetitions across sections are informational.
    Repetitions within a section are informational only when
    every occurrence is associated with a distinct example block.
    """

    from collections import defaultdict

    section_stack = []
    occurrences = defaultdict(list)
    paragraph_sections = defaultdict(set)

    ignored_patterns = (
        re.compile(r"^notes\s*:?$", re.IGNORECASE),
        re.compile(
            r"^(?:added|changed|deprecated|new|"
            r"removed|renamed) in version .+\.?$",
            re.IGNORECASE,
        ),
    )

    example_types = {"code", "list", "table"}
    example_window = 2

    for index, block in enumerate(blocks):
        if not isinstance(block, dict):
            continue

        block_type = block.get("type")
        value = block.get("text", "")

        if block_type == "heading":
            level = block.get("level")

            if not isinstance(level, int) or level < 1:
                level = 1

            section_stack = [
                item
                for item in section_stack
                if item[0] < level
            ]

            title = normalize_text(str(value)).strip().casefold()
            section_stack.append((level, title))
            continue

        if block_type not in ("paragraph", "list", "blockquote"):
            continue

        if not isinstance(value, str) or not value.strip():
            continue

        normalized = normalize_text(value).casefold().strip()

        if any(
            pattern.fullmatch(normalized)
            for pattern in ignored_patterns
        ):
            continue

        section = tuple(section_stack)

        occurrences[(section, normalized)].append(index)
        paragraph_sections[normalized].add(section)

    def has_distinct_example_context(
        paragraph_indices: list[int],
    ) -> bool:
        """
        Require a different nearby example for each occurrence.
        Example content must also be distinct.
        """

        candidates = []

        for paragraph_index in paragraph_indices:
            nearby = []

            start = max(0, paragraph_index - example_window)
            end = min(
                len(blocks),
                paragraph_index + example_window + 1,
            )

            for example_index in range(start, end):
                if example_index == paragraph_index:
                    continue

                example = blocks[example_index]

                if not isinstance(example, dict):
                    continue

                if example.get("type") not in example_types:
                    continue

                example_text = example.get("text", "")

                if not isinstance(example_text, str):
                    continue

                fingerprint = (
                    normalize_text(example_text).strip().casefold()
                )

                if not fingerprint:
                    continue

                distance = abs(example_index - paragraph_index)

                nearby.append(
                    (distance, example_index, fingerprint)
                )

            nearby.sort(key=lambda item: item[0])
            candidates.append(nearby)

        # Match occurrences with distinct examples.
        candidates.sort(key=len)

        used_indices = set()
        used_fingerprints = set()

        for nearby in candidates:
            matched = False

            for _, example_index, fingerprint in nearby:
                if example_index in used_indices:
                    continue

                if fingerprint in used_fingerprints:
                    continue

                used_indices.add(example_index)
                used_fingerprints.add(fingerprint)
                matched = True
                break

            if not matched:
                return False

        return True

    duplicate_paragraphs = 0
    contextual_repetitions = 0

    for (_, _), indices in occurrences.items():
        if len(indices) < 2:
            continue

        repetitions = len(indices) - 1

        if has_distinct_example_context(indices):
            contextual_repetitions += repetitions
        else:
            duplicate_paragraphs += repetitions

    informational_repetitions = sum(
        len(sections) - 1
        for sections in paragraph_sections.values()
        if len(sections) > 1
    )

    informational_repetitions += contextual_repetitions

    return {
        "duplicate_paragraphs": duplicate_paragraphs,
        "informational_repetitions": informational_repetitions,
    }



def extract_code_blocks(blocks: list[dict]) -> list[str]:
    result = []

    for block in blocks:
        if not isinstance(block, dict):
            continue

        if block.get("type") == "code":
            value = block.get("text", "")

            if isinstance(value, str):
                result.append(value)

    return result

def detect_html_artifacts(
    text: str,
    blocks: list[dict],
) -> bool:
    """
    Detect probable HTML extraction artifacts.

    Ignore HTML examples in code blocks and isolated
    technical examples in prose.
    """

    if not isinstance(text, str) or not text:
        return False

    if not isinstance(blocks, list):
        blocks = []

    analysis_text = text

    # Remove code examples before checking document structure.
    for code in extract_code_blocks(blocks):
        if code:
            analysis_text = analysis_text.replace(code, " ")

    # A complete HTML document skeleton is a strong signal.
    document_pattern = re.compile(
        r"<html\b[^>]*>"
        r"\s*<head\b[^>]*>.*?</head\s*>"
        r"\s*<body\b[^>]*>.*?</body\s*>"
        r"\s*</html\s*>",
        re.IGNORECASE | re.DOTALL,
    )

    if document_pattern.search(analysis_text):
        return True

    # A single DOCTYPE or isolated HTML tag is not sufficient.
    # Require substantial repeated structural markup.
    structural_pattern = re.compile(
        r"</?(?:div|nav|main|header|footer|section|article)\b[^>]*>",
        re.IGNORECASE,
    )

    structural_tags = list(
        structural_pattern.finditer(analysis_text)
    )

    container_pattern = re.compile(
        r"<(div|nav|main|header|footer|section|article)\b[^>]*>"
        r"(.{40,}?)"
        r"</\1\s*>",
        re.IGNORECASE | re.DOTALL,
    )

    containers = list(
        container_pattern.finditer(analysis_text)
    )

    if len(structural_tags) >= 12 and len(containers) >= 3:
        markup_length = sum(
            len(match.group(0))
            for match in structural_tags
        )

        markup_density = markup_length / max(
            len(analysis_text),
            1,
        )

        if markup_density >= 0.02:
            return True

    return False

def detect_suspicious_replacement_characters(text: str) -> bool:
    """
    Detect unexplained Unicode replacement characters.

    Each occurrence is evaluated using its nearest sentence.
    """

    if not isinstance(text, str) or "\ufffd" not in text:
        return False

    for match in re.finditer("\ufffd", text):
        start = max(
            text.rfind(".", 0, match.start()),
            text.rfind("!", 0, match.start()),
            text.rfind("?", 0, match.start()),
            text.rfind("\n", 0, match.start()),
        ) + 1

        endings = [
            position
            for position in (
                text.find(".", match.end()),
                text.find("!", match.end()),
                text.find("?", match.end()),
                text.find("\n", match.end()),
            )
            if position != -1
        ]

        end = min(endings) + 1 if endings else len(text)

        context = text[start:end]

        if not REPLACEMENT_CHARACTER_EXPLANATION_PATTERN.search(context):
            return True

    return False


def detect_language(text: str) -> str:
    latin = len(re.findall(r"[A-Za-z]", text))
    cyrillic = len(re.findall(r"[А-Яа-яЁё]", text))

    total = latin + cyrillic

    if total == 0:
        return "unknown"

    if cyrillic / total >= 0.65:
        return "ru"

    if latin / total >= 0.65:
        return "en"

    return "mixed"


def classify_score(score: int, invalid: bool) -> str:
    if invalid:
        return "invalid"

    if score >= QUALITY_THRESHOLDS["excellent"]:
        return "excellent"

    if score >= QUALITY_THRESHOLDS["good"]:
        return "good"

    if score >= QUALITY_THRESHOLDS["review_required"]:
        return "review_required"

    return "poor"


def validate_document_integrity(
    record: dict,
) -> list[QualityIssue]:
    """Validate document identity, metadata and provenance."""

    issues: list[QualityIssue] = []

    def report(code: str, message: str) -> None:
        issues.append(
            QualityIssue(
                code=code,
                severity="error",
                message=message,
            )
        )

    if not isinstance(record, dict):
        return [
            QualityIssue(
                code="invalid_record",
                severity="error",
                message="Document must be a JSON object.",
            )
        ]

    # Document identity
    document_id = record.get("document_id")

    if (
        not isinstance(document_id, str)
        or not DOCUMENT_ID_PATTERN.fullmatch(document_id)
    ):
        report(
            "invalid_document_id",
            "Invalid document ID.",
        )

    # Title
    title = record.get("title")

    if not isinstance(title, str) or not title.strip():
        report(
            "invalid_title",
            "Document title is missing or empty.",
        )

    # Source metadata
    source = record.get("source")

    if not isinstance(source, dict):
        report(
            "invalid_source",
            "Source metadata must be an object.",
        )
        source = {}

    required_source_fields = (
        "source_id",
        "source_name",
        "original_path",
        "original_url",
        "archive_sha256",
        "license_status",
    )

    for field in required_source_fields:
        value = source.get(field)

        if not isinstance(value, str) or not value.strip():
            report(
                f"missing_source_{field}",
                f"Source field '{field}' is missing or invalid.",
            )

    original_url = source.get("original_url", "")

    if isinstance(original_url, str) and original_url:
        if not re.match(
            r"^https?://",
            original_url,
            re.IGNORECASE,
        ):
            report(
                "invalid_source_url",
                "Source URL must use HTTP or HTTPS.",
            )

    archive_hash = source.get("archive_sha256", "")

    if isinstance(archive_hash, str) and archive_hash:
        if not SHA256_PATTERN.fullmatch(archive_hash):
            report(
                "invalid_archive_sha256",
                "Invalid archive SHA-256.",
            )

    if source.get("training_approved") is not False:
        report(
            "source_training_approval_changed",
            "Source training approval must remain false.",
        )

    # Document metadata
    metadata = record.get("metadata")

    if not isinstance(metadata, dict):
        report(
            "invalid_metadata",
            "Document metadata must be an object.",
        )
        metadata = {}
    else:
        required_metadata_fields = (
            "language",
            "category",
            "format",
            "block_count",
            "code_blocks",
            "content_length",
        )

        for field in required_metadata_fields:
            if field not in metadata:
                report(
                    f"missing_metadata_{field}",
                    f"Metadata field '{field}' is missing.",
                )

        for field in ("block_count", "code_blocks", "content_length"):
            value = metadata.get(field)

            if (
                not isinstance(value, int)
                or isinstance(value, bool)
                or value < 0
            ):
                report(
                    f"invalid_metadata_{field}",
                    f"Metadata field '{field}' must be a non-negative integer.",
                )

        if metadata.get("language") not in ("en", "ru"):
            report(
                "invalid_metadata_language",
                "Metadata language must be 'en' or 'ru'.",
            )

    # Blocks
    blocks = record.get("blocks")

    if not isinstance(blocks, list):
        report(
            "invalid_blocks",
            "Document blocks must be a list.",
        )
    else:
        for index, block in enumerate(blocks):
            if not isinstance(block, dict):
                report(
                    "invalid_block_structure",
                    f"Block {index} must be an object.",
                )
                continue

            block_type = block.get("type")
            block_text = block.get("text")

            if not isinstance(block_type, str) or not block_type.strip():
                report(
                    "invalid_block_type",
                    f"Block {index} has an invalid type.",
                )

            if not isinstance(block_text, str):
                report(
                    "invalid_block_text",
                    f"Block {index} has invalid text.",
                )

    # Corpus metadata
    corpus_metadata = record.get("corpus_metadata")

    if not isinstance(corpus_metadata, dict):
        report(
            "invalid_corpus_metadata",
            "Corpus metadata must be an object.",
        )
        corpus_metadata = {}

    required_corpus_fields = (
        "corpus_name",
        "corpus_version",
        "document_type",
        "quality",
        "provenance",
    )

    for field in required_corpus_fields:
        value = corpus_metadata.get(field)

        if value is None or (
            isinstance(value, str) and not value.strip()
        ):
            report(
                f"missing_corpus_{field}",
                f"Corpus metadata field '{field}' is missing.",
            )

    document_type = corpus_metadata.get("document_type")

    if document_type not in ALLOWED_DOCUMENT_TYPES:
        report(
            "invalid_document_type",
            "Unsupported corpus document type.",
        )

    quality = corpus_metadata.get("quality")

    if quality not in ALLOWED_QUALITY_VALUES:
        report(
            "invalid_corpus_quality",
            "Unsupported corpus quality value.",
        )

    if corpus_metadata.get("training_approved") is not False:
        report(
            "corpus_training_approval_changed",
            "Corpus training approval must remain false.",
        )

    # Provenance consistency
    provenance = corpus_metadata.get("provenance")

    if not isinstance(provenance, dict):
        report(
            "invalid_provenance",
            "Corpus provenance must be an object.",
        )
    else:
        provenance_fields = (
            "source_id",
            "source_name",
            "original_path",
            "original_url",
            "archive_sha256",
            "license_status",
            "training_approved",
        )

        for field in provenance_fields:
            if provenance.get(field) != source.get(field):
                report(
                    f"provenance_mismatch_{field}",
                    f"Provenance does not match source field '{field}'.",
                )

    return issues


def evaluate_document(record: dict) -> DocumentQuality:
    issues: list[QualityIssue] = []
    score = 100

    def add_issue(
        code: str,
        severity: str,
        message: str,
        penalty: int = 0,
    ) -> None:
        nonlocal score

        issues.append(
            QualityIssue(
                code=code,
                severity=severity,
                message=message,
            )
        )

        score -= penalty

    if not isinstance(record, dict):
        return DocumentQuality(
            document_id="unknown",
            score=0,
            classification="invalid",
            issues=[
                {
                    "code": "invalid_record",
                    "severity": "error",
                    "message": "Record must be a JSON object.",
                }
            ],
            metrics={},
        )

    document_id = record.get("document_id", "unknown")
    text = record.get("text", "")
    blocks = record.get("blocks", [])
    metadata = record.get("metadata", {})

    invalid = False

    # Integrity validation
    integrity_issues = validate_document_integrity(record)
    issues.extend(integrity_issues)

    if integrity_issues:
        invalid = True

    # Text validation
    if not isinstance(text, str) or not text.strip():
        add_issue(
            "empty_document",
            "error",
            "Document text is empty or invalid.",
        )
        invalid = True
        text = ""

    if "\x00" in text:
        add_issue(
            "null_characters",
            "warning",
            "Null characters detected in document text.",
            penalty=10,
        )

    # Blocks validation
    if not isinstance(blocks, list):
        add_issue(
            "invalid_blocks",
            "error",
            "Blocks must be a list.",
        )
        invalid = True
        blocks = []

    # Metadata validation
    if not isinstance(metadata, dict):
        add_issue(
            "invalid_metadata",
            "error",
            "Metadata must be an object.",
        )
        invalid = True
        metadata = {}

    normalized = normalize_text(text)

    corpus_metadata = record.get("corpus_metadata", {})

    if not isinstance(corpus_metadata, dict):
        corpus_metadata = {}

    document_type = corpus_metadata.get("document_type")
    source_quality = corpus_metadata.get("quality")

    # Minimal Changelog entries are valid historical records.
    is_minimal_changelog = (
        document_type == "python_changelog_release"
        and source_quality == "minimal"
    )

    if (
        len(normalized) < 100
        and not invalid
        and not is_minimal_changelog
    ):
        add_issue(
            "very_short_document",
            "warning",
            "Document contains very little text.",
            penalty=35,
        )

    if detect_html_artifacts(text, blocks):
        add_issue(
            "html_artifacts",
            "warning",
            "Possible HTML extraction artifacts detected.",
            penalty=50,
        )


    # Navigation artifacts
    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    navigation_lines = [
        line
        for line in lines
        if NAVIGATION_PATTERN.fullmatch(line)
    ]

    if navigation_lines:
        add_issue(
            "navigation_artifacts",
            "warning",
            "Navigation text detected.",
            penalty=min(20, len(navigation_lines) * 5),
        )

    # Repeated paragraphs
    paragraphs = extract_paragraphs(blocks)
    repetition_metrics = analyze_repeated_paragraphs(blocks)

    duplicate_paragraphs = repetition_metrics[
        "duplicate_paragraphs"
    ]

    informational_repetitions = repetition_metrics[
        "informational_repetitions"
    ]

    if duplicate_paragraphs:
        add_issue(
            "repeated_paragraphs",
            "warning",
            f"Repeated paragraphs within the same section: "
            f"{duplicate_paragraphs}.",
            penalty=min(20, duplicate_paragraphs * 2),
        )

    # Headings
    headings = [
        block
        for block in blocks
        if isinstance(block, dict)
        and block.get("type") == "heading"
    ]

    empty_headings = sum(
        not str(block.get("text", "")).strip()
        for block in headings
    )

    if empty_headings:
        add_issue(
            "empty_headings",
            "warning",
            f"Empty headings detected: {empty_headings}.",
            penalty=min(15, empty_headings * 3),
        )

    # Code blocks
    code_blocks = extract_code_blocks(blocks)

    empty_code_blocks = sum(
        not code.strip()
        for code in code_blocks
    )

    if empty_code_blocks:
        add_issue(
            "empty_code_blocks",
            "warning",
            f"Empty code blocks detected: {empty_code_blocks}.",
            penalty=min(15, empty_code_blocks * 3),
        )

    # Language detection
    detected_language = detect_language(normalized)
    expected_language = metadata.get("language")

    if (
        expected_language in ("en", "ru")
        and detected_language not in (
            expected_language,
            "unknown",
        )
    ):
        add_issue(
            "language_mismatch",
            "warning",
            f"Expected {expected_language}, detected {detected_language}.",
            penalty=15,
        )

    # Unicode replacement characters
    if detect_suspicious_replacement_characters(text):
        add_issue(
            "replacement_characters",
            "warning",
            "Potentially corrupted Unicode replacement characters detected.",
            penalty=10,
        )

    # Invalid records always receive zero.
    if invalid:
        score = 0

    score = max(0, min(100, score))

    return DocumentQuality(
        document_id=str(document_id),
        score=score,
        classification=classify_score(score, invalid),
        issues=[
            asdict(issue)
            for issue in issues
        ],
        metrics={
            "characters": len(text),
            "normalized_characters": len(normalized),
            "paragraphs": len(paragraphs),
            "headings": len(headings),
            "code_blocks": len(code_blocks),
            "empty_code_blocks": empty_code_blocks,
            "empty_headings": empty_headings,
            "duplicate_paragraphs": duplicate_paragraphs,
            "informational_repetitions": informational_repetitions,
            "detected_language": detected_language,
            "expected_language": expected_language,
        },
    )
