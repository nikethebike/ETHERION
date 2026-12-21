
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

CLASSIFIER_PATH = (
    PROJECT_ROOT
    / "training"
    / "dataset_engine"
    / "src"
    / "classify_changelog_quality.py"
)

spec = importlib.util.spec_from_file_location(
    "classify_changelog_quality",
    CLASSIFIER_PATH,
)

if spec is None or spec.loader is None:
    raise ImportError(
        f"Cannot load classifier: {CLASSIFIER_PATH}"
    )

classifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(classifier)


def make_document(
    blocks: list[dict[str, str]],
    title: str = "Test release",
) -> dict:
    return {
        "document_id": "test-document-001",
        "title": title,
        "blocks": blocks,
        "metadata": {
            "release_version": "3.13.0",
            "release_stage": "beta",
            "release_status": "prerelease",
        },
    }


class TestChangelogClassifier(unittest.TestCase):

    def test_valid_release(self):
        """A release with substantive changes must be valid."""

        document = make_document([
            {
                "type": "paragraph",
                "text": (
                    "The standard library received several "
                    "improvements and bug fixes."
                ),
            },
            {
                "type": "paragraph",
                "text": (
                    "The interpreter also received performance "
                    "improvements and new functionality."
                ),
            },
        ])

        result = classifier.classify_document(document)

        self.assertEqual(result["quality"], "valid")

    def test_minimal_release(self):
        """A release containing only a no-change statement is minimal."""

        document = make_document([
            {
                "type": "paragraph",
                "text": (
                    "There were no new changes in version 3.13.6."
                ),
            },
        ])

        result = classifier.classify_document(document)

        self.assertEqual(result["quality"], "minimal")

    def test_beta_with_no_change_phrase_and_real_content(self):
        """
        A no-change phrase must not hide other substantive content.
        This protects against the v0.1 false-positive regression.
        """

        document = make_document(
            blocks=[
                {
                    "type": "paragraph",
                    "text": "No changes since release candidate 1.",
                },
                {
                    "type": "paragraph",
                    "text": (
                        "The beta release introduces improvements "
                        "to the interpreter, standard library, "
                        "asyncio, typing and the public C API."
                    ),
                },
            ],
            title="Python 3.13.0 beta 1",
        )

        result = classifier.classify_document(document)

        self.assertEqual(result["quality"], "valid")

    def test_empty_document(self):
        """A document without substantive blocks must be empty."""

        document = make_document([
            {
                "type": "heading",
                "text": "Python 3.13.0",
            },
            {
                "type": "paragraph",
                "text": "",
            },
        ])

        result = classifier.classify_document(document)

        self.assertEqual(result["quality"], "empty")

    def test_short_content_requires_review(self):
        """Short content without a no-change statement needs review."""

        document = make_document([
            {
                "type": "paragraph",
                "text": "Small update.",
            },
        ])

        result = classifier.classify_document(document)

        self.assertEqual(result["quality"], "review_required")


if __name__ == "__main__":
    unittest.main(verbosity=2)
