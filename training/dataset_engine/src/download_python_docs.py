import argparse
import hashlib
import json
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath


BASE_URL = "https://docs.python.org"
VERSION = "3.13"
ARCHIVE_NAME = f"python-{VERSION}-docs-html.zip"
DOWNLOAD_URL = f"{BASE_URL}/{VERSION}/archives/{ARCHIVE_NAME}"
MAX_SIZE = 100 * 1024 * 1024


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_extract(archive, destination):
    destination_resolved = destination.resolve()
    count = 0

    with zipfile.ZipFile(archive) as zf:
        bad_file = zf.testzip()
        if bad_file:
            raise RuntimeError(f"Corrupted archive member: {bad_file}")

        for item in zf.infolist():
            member = PurePosixPath(item.filename)

            if member.is_absolute() or ".." in member.parts:
                raise RuntimeError(f"Unsafe archive path: {item.filename}")

            if not member.parts:
                continue

            target = (destination / Path(*member.parts)).resolve()

            if not target.is_relative_to(destination_resolved):
                raise RuntimeError(f"Path traversal detected: {item.filename}")

            if item.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue

            target.parent.mkdir(parents=True, exist_ok=True)

            with zf.open(item) as source, target.open("wb") as output:
                while chunk := source.read(1024 * 1024):
                    output.write(chunk)

            count += 1

    return count


def main():
    parser = argparse.ArgumentParser(
        description="ETHERION Python Documentation Downloader"
    )
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    destination = (
        root / "datasets" / "base-corpus-v0.1" /
        "raw" / "programming" / "python"
    )

    archive = destination / ARCHIVE_NAME
    extracted = destination / "html"
    metadata = destination / "source-metadata.json"

    print("ETHERION PYTHON DOCS DOWNLOADER v0.1")
    print("=" * 48)
    print(f"Version: {VERSION}")
    print(f"Source:  {DOWNLOAD_URL}")

    if (archive.exists() or extracted.exists()) and not args.force:
        raise SystemExit(
            "Destination already exists. Use --force only after "
            "reviewing the existing files."
        )

    destination.mkdir(parents=True, exist_ok=True)

    request = urllib.request.Request(
        DOWNLOAD_URL,
        headers={"User-Agent": "ETHERION-Corpus-Downloader/0.1"}
    )

    print("Downloading official archive...")

    with urllib.request.urlopen(request, timeout=60) as response:
        if response.geturl().split("/")[2] != "docs.python.org":
            raise RuntimeError("Unexpected download host")

        length = response.headers.get("Content-Length")
        if length and int(length) > MAX_SIZE:
            raise RuntimeError("Archive exceeds size limit")

        total = 0
        with archive.open("wb") as output:
            while chunk := response.read(1024 * 1024):
                total += len(chunk)
                if total > MAX_SIZE:
                    raise RuntimeError("Archive exceeds size limit")
                output.write(chunk)

    if not zipfile.is_zipfile(archive):
        archive.unlink(missing_ok=True)
        raise RuntimeError("Downloaded file is not a valid ZIP archive")

    digest = sha256_file(archive)

    print(f"Archive size: {total:,} bytes")
    print(f"SHA-256: {digest}")
    print("Checking and extracting archive...")

    extracted.mkdir(parents=True, exist_ok=True)
    file_count = safe_extract(archive, extracted)

    record = {
        "source_id": "python-docs-001",
        "source_url": DOWNLOAD_URL,
        "documentation_version": VERSION,
        "archive": ARCHIVE_NAME,
        "archive_sha256": digest,
        "archive_size_bytes": total,
        "downloaded_at": datetime.now(timezone.utc).isoformat(),
        "extracted_files": file_count,
        "status": "downloaded_unreviewed",
        "training_approved": False
    }

    metadata.write_text(
        json.dumps(record, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print(f"Extracted files: {file_count}")
    print(f"Metadata: {metadata}")
    print()
    print("DOWNLOAD COMPLETE")
    print("Training approval: NOT GRANTED")


if __name__ == "__main__":
    main()
