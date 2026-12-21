import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlparse


ALLOWED_LANGUAGES = {"ru", "en", "other"}
ALLOWED_CATEGORIES = {
    "general",
    "programming",
    "mathematics",
    "science",
}
ALLOWED_STATUSES = {"candidate", "approved", "rejected"}


def is_valid_url(value):
    try:
        parsed = urlparse(value)
        return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
    except Exception:
        return False


def validate_source(source, index):
    errors = []
    prefix = f"Source #{index}"

    if not isinstance(source, dict):
        return [f"{prefix}: record must be an object"]

    required = [
        "id",
        "title",
        "category",
        "language",
        "source_url",
        "license",
        "status",
    ]

    for field in required:
        if not source.get(field):
            errors.append(f"{prefix}: missing field '{field}'")

    if source.get("category") not in ALLOWED_CATEGORIES:
        errors.append(f"{prefix}: invalid category")

    if source.get("language") not in ALLOWED_LANGUAGES:
        errors.append(f"{prefix}: invalid language")

    if source.get("status") not in ALLOWED_STATUSES:
        errors.append(f"{prefix}: invalid status")

    if source.get("source_url") and not is_valid_url(source["source_url"]):
        errors.append(f"{prefix}: invalid source_url")

    license_url = source.get("license_url")
    license_evidence = source.get("license_evidence")

    if license_url and not is_valid_url(license_url):
        errors.append(f"{prefix}: invalid license_url")

    if source.get("status") == "approved":
        if not source.get("usage_allowed"):
            errors.append(f"{prefix}: approved source must have usage_allowed=true")

        if not license_url and not license_evidence:
            errors.append(f"{prefix}: approved source requires license evidence")

    if source.get("usage_allowed") not in (True, False, None):
        errors.append(f"{prefix}: usage_allowed must be boolean")

    return errors


def main():
    parser = argparse.ArgumentParser(
        description="ETHERION Corpus Source Registry Validator"
    )
    parser.add_argument("--input", required=True, help="Path to sources.json")
    args = parser.parse_args()

    path = Path(args.input)

    print("ETHERION SOURCE REGISTRY VALIDATOR v0.1")
    print("=" * 48)

    if not path.is_file():
        print(f"ERROR: File not found: {path}")
        return 1

    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: Cannot read registry: {exc}")
        return 1

    if not isinstance(data, dict):
        print("ERROR: Registry root must be an object")
        return 1

    if not isinstance(data.get("sources"), list):
        print("ERROR: 'sources' must be an array")
        return 1

    errors = []
    seen_ids = set()

    for index, source in enumerate(data["sources"], start=1):
        errors.extend(validate_source(source, index))

        if isinstance(source, dict):
            source_id = source.get("id")
            if source_id:
                if source_id in seen_ids:
                    errors.append(f"Duplicate source ID: {source_id}")
                seen_ids.add(source_id)

    print(f"Corpus:  {data.get('corpus', 'UNKNOWN')}")
    print(f"Version: {data.get('version', 'UNKNOWN')}")
    print(f"Sources: {len(data['sources'])}")

    if errors:
        print()
        for error in errors:
            print(f"[ERROR] {error}")

        print()
        print("VALIDATION FAILED")
        return 1

    print()
    print("Registry structure: PASS")

    if not data["sources"]:
        print("NOTICE: Registry is empty. No training sources registered yet.")

    print("VALIDATION PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
