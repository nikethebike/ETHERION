import sys
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(
    0,
    str(PROJECT_ROOT / "training" / "dataset_engine" / "src"),
)

from semantic_quality import (
    classify_score,
    detect_html_artifacts,
    detect_suspicious_replacement_characters,
    detect_language,
    evaluate_document,
    normalize_text,
    validate_document_integrity,
)



def make_document(text=None, blocks=None, language="en"):
    if text is None:
        text = "This is a sufficiently long English technical document. " * 5

    if blocks is None:
        blocks = [{"type": "paragraph", "text": text}]

    source = {
        "source_id": "python-docs-001",
        "source_name": "Python Official Documentation",
        "docs_version": "3.13",
        "original_path": "test-document.html",
        "original_url": "https://docs.python.org/3.13/test-document.html",
        "archive_sha256": "a" * 64,
        "license_status": "candidate",
        "training_approved": False,
    }

    provenance = source.copy()

    return {
        "document_id": "a" * 64,
        "title": "Test Document",
        "text": text,
        "blocks": blocks,
        "source": source,
        "metadata": {
            "language": language,
            "category": "programming",
            "format": "html",
            "block_count": len(blocks),
            "code_blocks": sum(
                1 for block in blocks
                if isinstance(block, dict) and block.get("type") == "code"
            ),
            "content_length": len(text),
        },
        "corpus_metadata": {
            "corpus_name": "ETHERION Python Curated Corpus",
            "corpus_version": "0.1",
            "document_type": "python_documentation",
            "quality": "not_evaluated",
            "quality_reason": "Test document.",
            "quality_content_length": len(text),
            "release_version": None,
            "release_stage": None,
            "release_status": None,
            "provenance": provenance,
            "training_approved": False,
        },
    }



class TestSemanticQuality(unittest.TestCase):

    def test_html_inside_code_block_is_not_artifact(self):
        text = (
            "HTML is used in this technical example. " * 3
            + "<html><body><div>Example</div></body></html>"
        )

        blocks = [
            {
                "type": "paragraph",
                "text": "HTML is used in this technical example. " * 3,
            },
            {
                "type": "code",
                "text": "<html><body><div>Example</div></body></html>",
            },
        ]

        self.assertFalse(detect_html_artifacts(text, blocks))

    def test_html_in_regex_documentation_is_not_artifact(self):
        text = (
            "The pattern matches an HTML tag. "
            "For example, '<html><head><title>Title</title>'. "
            "This illustrates greedy matching."
        )

        self.assertFalse(detect_html_artifacts(text, []))

    def test_html_document_structure_is_detected(self):
        text = (
            "<!DOCTYPE html>"
            "<html><head><title>Page</title></head>"
            "<body><div>Navigation</div></body></html>"
        )

        self.assertTrue(detect_html_artifacts(text, []))

    def test_replacement_character_explanation_is_not_corruption(self):
        text = (
            "The Unicode replacement character � "
            "is identified as U+FFFD."
        )

        self.assertFalse(
            detect_suspicious_replacement_characters(text)
        )

    def test_unexplained_replacement_character_is_suspicious(self):
        text = (
            "Python documentation contains this damaged sequence: "
            "invalid text � followed by more content."
        )

        self.assertTrue(
            detect_suspicious_replacement_characters(text)
        )

    def test_replacement_character_with_explanation_and_corruption(self):
        text = (
            "The replacement character � is U+FFFD. "
            "Later, damaged text appears: �"
        )

        self.assertTrue(
            detect_suspicious_replacement_characters(text)
        )

    def test_normalize_text(self):
        self.assertEqual(
            normalize_text("  Hello   world \n\n test  "),
            "Hello world test",
        )

    def test_detect_english(self):
        self.assertEqual(
            detect_language("Python is a programming language."),
            "en",
        )

    def test_detect_russian(self):
        self.assertEqual(
            detect_language("Python является языком программирования."),
            "ru",
        )

    def test_detect_mixed(self):
        self.assertEqual(
            detect_language("Python программирование API"),
            "mixed",
        )

    def test_classify_score(self):
        self.assertEqual(classify_score(95, False), "excellent")
        self.assertEqual(classify_score(80, False), "good")
        self.assertEqual(classify_score(60, False), "review_required")
        self.assertEqual(classify_score(20, False), "poor")
        self.assertEqual(classify_score(100, True), "invalid")

    def test_valid_document(self):
        result = evaluate_document(make_document())

        self.assertEqual(result.classification, "excellent")
        self.assertGreaterEqual(result.score, 90)
        self.assertEqual(result.issues, [])

    def test_empty_document(self):
        result = evaluate_document(make_document(text=""))

        self.assertEqual(result.classification, "invalid")
        self.assertEqual(result.score, 0)


    def test_html_artifacts(self):
        text = (
            "<!DOCTYPE html>"
            "<html>"
            "<head><title>Python documentation</title></head>"
            "<body>"
            "<div>Navigation content</div>"
            "<div>Main documentation content</div>"
            "<div>Footer content</div>"
            "</body>"
            "</html>"
        )

        document = make_document(text=text)
        result = evaluate_document(document)

        issue_codes = [
            issue["code"]
            for issue in result.issues
        ]

        self.assertIn("html_artifacts", issue_codes)
        self.assertEqual(result.classification, "review_required")

    def test_short_technical_entry_requires_manual_review(self):
        text = (
            "# Pending removal in Python 3.16\n\n"
            "# Pending removal in Python 3.16\n\n"
            "- The bundled copy of libmpdec ."
        )

        blocks = [
            {
                "type": "heading",
                "level": 1,
                "text": "Pending removal in Python 3.16",
            },
            {
                "type": "list",
                "text": "- The bundled copy of libmpdec .",
            },
        ]

        document = make_document(
            text=text,
            blocks=blocks,
        )

        result = evaluate_document(document)

        issue_codes = [
            issue["code"]
            for issue in result.issues
        ]

        self.assertEqual(result.classification, "review_required")
        self.assertIn("very_short_document", issue_codes)
        self.assertNotEqual(result.classification, "invalid")


    def test_short_document_does_not_become_invalid(self):
        document = make_document(
            text="A short technical note.",
            blocks=[
                {
                    "type": "paragraph",
                    "text": "A short technical note.",
                }
            ],
        )

        result = evaluate_document(document)

        self.assertEqual(
            result.classification,
            "review_required",
        )

        self.assertGreater(
            result.score,
            0,
        )

    def test_short_document_keeps_training_approval_disabled(self):
        document = make_document(
            text="A short technical note.",
            blocks=[
                {
                    "type": "paragraph",
                    "text": "A short technical note.",
                }
            ],
        )

        result = evaluate_document(document)

        self.assertFalse(
            document["source"]["training_approved"],
        )

        self.assertFalse(
            document["corpus_metadata"]["training_approved"],
        )

    def test_valid_long_document_has_no_short_warning(self):
        document = make_document()

        result = evaluate_document(document)

        issue_codes = [
            issue["code"]
            for issue in result.issues
        ]

        self.assertNotIn(
            "very_short_document",
            issue_codes,
        )

    def test_repeated_paragraphs(self):
        paragraph = "Repeated technical paragraph."

        document = make_document(
            blocks=[
                {"type": "paragraph", "text": paragraph},
                {"type": "paragraph", "text": paragraph},
            ]
        )
        result = evaluate_document(document)

        self.assertGreater(
            result.metrics["duplicate_paragraphs"],
            0,
        )

    def test_repetition_across_sections_is_informational(self):
        paragraph = (
            "A conversion specifier contains two or more "
            "characters and defines the formatting operation."
        )

        document = make_document(
            blocks=[
                {"type": "heading", "level": 2, "text": "String Formatting"},
                {"type": "paragraph", "text": paragraph},
                {"type": "heading", "level": 2, "text": "Bytes Formatting"},
                {"type": "paragraph", "text": paragraph},
            ]
        )

        result = evaluate_document(document)

        issue_codes = [
            issue["code"]
            for issue in result.issues
        ]

        self.assertEqual(
            result.metrics["duplicate_paragraphs"],
            0,
        )

        self.assertEqual(
            result.metrics["informational_repetitions"],
            1,
        )

        self.assertNotIn(
            "repeated_paragraphs",
            issue_codes,
        )

    def test_repetition_within_same_section_is_warning(self):
        paragraph = (
            "A conversion specifier contains two or more "
            "characters and defines the formatting operation."
        )

        document = make_document(
            blocks=[
                {"type": "heading", "level": 2, "text": "String Formatting"},
                {"type": "paragraph", "text": paragraph},
                {"type": "paragraph", "text": paragraph},
            ]
        )

        result = evaluate_document(document)

        issue_codes = [
            issue["code"]
            for issue in result.issues
        ]

        self.assertEqual(
            result.metrics["duplicate_paragraphs"],
            1,
        )

        self.assertIn(
            "repeated_paragraphs",
            issue_codes,
        )


    def test_repeated_caption_before_distinct_code_examples(self):
        caption = "Here is the output:"

        document = make_document(
            blocks=[
                {"type": "heading", "level": 2, "text": "Examples"},
                {"type": "paragraph", "text": caption},
                {"type": "code", "text": "print(1)\n# output: 1"},
                {"type": "paragraph", "text": caption},
                {"type": "code", "text": "print(2)\n# output: 2"},
            ]
        )

        result = evaluate_document(document)

        issue_codes = [
            issue["code"]
            for issue in result.issues
        ]

        self.assertEqual(
            result.metrics["duplicate_paragraphs"],
            0,
        )

        self.assertEqual(
            result.metrics["informational_repetitions"],
            1,
        )

        self.assertNotIn("repeated_paragraphs", issue_codes)

    def test_repeated_attribution_before_distinct_examples(self):
        attribution = "(Contributed by Example Author.)"

        document = make_document(
            blocks=[
                {"type": "heading", "level": 2, "text": "Changes"},
                {"type": "list", "text": "- New option A"},
                {"type": "paragraph", "text": attribution},
                {"type": "code", "text": "example_a()"},
                {"type": "paragraph", "text": attribution},
                {"type": "code", "text": "example_b()"},
            ]
        )

        result = evaluate_document(document)

        self.assertEqual(
            result.metrics["duplicate_paragraphs"],
            0,
        )

        self.assertEqual(
            result.metrics["informational_repetitions"],
            1,
        )

    def test_repeated_paragraph_without_examples_remains_warning(self):
        paragraph = "This is an important technical explanation."

        document = make_document(
            blocks=[
                {"type": "heading", "level": 2, "text": "Technical Details"},
                {"type": "paragraph", "text": paragraph},
                {"type": "paragraph", "text": paragraph},
            ]
        )

        result = evaluate_document(document)

        issue_codes = [
            issue["code"]
            for issue in result.issues
        ]

        self.assertEqual(
            result.metrics["duplicate_paragraphs"],
            1,
        )

        self.assertIn("repeated_paragraphs", issue_codes)


    def test_empty_code_block(self):
        document = make_document(
        blocks=[
                {"type": "paragraph", "text": "Technical content."},
                {"type": "code", "text": ""},
            ]
        )
        result = evaluate_document(document)

        self.assertEqual(result.metrics["empty_code_blocks"], 1)

    def test_language_mismatch(self):
        document = make_document(
        text="Python является языком программирования. " * 5,
            language="en",
        )
        result = evaluate_document(document)

        self.assertIn(
            "language_mismatch",
            [issue["code"] for issue in result.issues],
        )

    def test_doctype_in_changelog_prose_is_not_artifact(self):
        text = (
            "Fix the XML parser handling of a document type "
            "declaration without an external identifier, "
            "like <!DOCTYPE html>, as in the C implementation."
        )

        self.assertFalse(
            detect_html_artifacts(text, [])
        )

    def test_html_parser_documentation_example_is_not_artifact(self):
        code = (
            "parser.feed('<html><head><title>Test</title></head>'\n"
            "            '<body><h1>Parse me!</h1></body></html>')"
        )

        text = (
            "The HTMLParser receives an HTML document:\n"
            + code
        )

        blocks = [
            {
                "type": "code",
                "text": code,
            }
        ]

        self.assertFalse(
            detect_html_artifacts(text, blocks)
        )


class TestDocumentIntegrity(unittest.TestCase):

    def test_valid_document_integrity(self):
        document = make_document()

        issues = validate_document_integrity(document)

        self.assertEqual(issues, [])

    def test_invalid_document_id(self):
        document = make_document()
        document["document_id"] = "invalid-id"

        issues = validate_document_integrity(document)

        self.assertIn(
            "invalid_document_id",
            [issue.code for issue in issues],
        )

    def test_missing_source(self):
        document = make_document()
        del document["source"]

        issues = validate_document_integrity(document)

        self.assertIn(
            "invalid_source",
            [issue.code for issue in issues],
        )

    def test_invalid_archive_hash(self):
        document = make_document()
        document["source"]["archive_sha256"] = "not-a-sha256"

        issues = validate_document_integrity(document)

        self.assertIn(
            "invalid_archive_sha256",
            [issue.code for issue in issues],
        )

    def test_provenance_mismatch(self):
        document = make_document()
        document["corpus_metadata"]["provenance"]["source_id"] = (
            "different-source"
        )

        issues = validate_document_integrity(document)

        self.assertIn(
            "provenance_mismatch_source_id",
            [issue.code for issue in issues],
        )

    def test_source_training_approval_must_remain_false(self):
        document = make_document()
        document["source"]["training_approved"] = True

        issues = validate_document_integrity(document)

        self.assertIn(
            "source_training_approval_changed",
            [issue.code for issue in issues],
        )

    def test_corpus_training_approval_must_remain_false(self):
        document = make_document()
        document["corpus_metadata"]["training_approved"] = True

        issues = validate_document_integrity(document)

        self.assertIn(
            "corpus_training_approval_changed",
            [issue.code for issue in issues],
        )



if __name__ == "__main__":
    unittest.main()
