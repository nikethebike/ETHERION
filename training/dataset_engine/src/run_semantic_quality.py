
from __future__ import annotations

import argparse
import json
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from semantic_quality import ENGINE_VERSION, evaluate_document


PROJECT_ROOT = Path(__file__).resolve().parents[3]

DEFAULT_INPUT = (
    PROJECT_ROOT
    / "training"
    / "datasets"
    / "base-corpus-v0.1"
    / "curated"
    / "python-curated-v0.1"
    / "corpus.jsonl"
)

DEFAULT_OUTPUT = (
    PROJECT_ROOT
    / "training"
    / "datasets"
    / "base-corpus-v0.1"
    / "curated"
    / "python-curated-v0.1"
    / "semantic-quality-v0.1"
)


def run(input_path: Path, output_dir: Path) -> None:
    if not input_path.is_file():
        raise FileNotFoundError(f"Corpus not found: {input_path}")

    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(
            f"Output directory is not empty: {output_dir}"
        )

    output_dir.mkdir(parents=True, exist_ok=True)

    results = []
    classification_counts = Counter()
    issue_counts = Counter()

    total = 0
    parse_errors = 0
    evaluation_errors = 0
    score_sum = 0

    with input_path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            total += 1

            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                parse_errors += 1
                results.append({
                    "document_id": None,
                    "line": line_number,
                    "score": 0,
                    "classification": "invalid",
                    "issues": [{
                        "code": "invalid_json",
                        "severity": "error",
                        "message": str(exc),
                    }],
                    "metrics": {},
                })
                classification_counts["invalid"] += 1
                issue_counts["invalid_json"] += 1
                continue

            try:
                quality = evaluate_document(record)
                result = asdict(quality)

                result["line"] = line_number

                results.append(result)

                classification_counts[quality.classification] += 1
                score_sum += quality.score

                for issue in quality.issues:
                    issue_counts[issue["code"]] += 1

            except Exception as exc:
                evaluation_errors += 1

                document_id = (
                    record.get("document_id")
                    if isinstance(record, dict)
                    else None
                )

                results.append({
                    "document_id": document_id,
                    "line": line_number,
                    "score": 0,
                    "classification": "invalid",
                    "issues": [{
                        "code": "evaluation_error",
                        "severity": "error",
                        "message": f"{type(exc).__name__}: {exc}",
                    }],
                    "metrics": {},
                })

                classification_counts["invalid"] += 1
                issue_counts["evaluation_error"] += 1

    evaluated = len(results)

    summary = {
        "engine": "ETHERION Semantic Quality Engine",
        "engine_version": ENGINE_VERSION,
        "corpus": "ETHERION Python Curated Corpus",
        "input": str(input_path),
        "documents_total": total,
        "documents_evaluated": evaluated,
        "parse_errors": parse_errors,
        "evaluation_errors": evaluation_errors,
        "average_score": round(score_sum / evaluated, 2)
        if evaluated else 0,
        "classification_counts": dict(
            sorted(classification_counts.items())
        ),
        "issue_counts": dict(
            sorted(issue_counts.items())
        ),
        "training_approved": False,
        "status": "completed",
    }

    report = {
        **summary,
        "documents": results,
    }

    report_path = output_dir / "semantic-quality-report.json"
    summary_path = output_dir / "semantic-quality-summary.json"

    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("\nETHERION SEMANTIC QUALITY ENGINE")
    print(f"Version:            {ENGINE_VERSION}")
    print(f"Documents:          {total}")
    print(f"Evaluated:          {evaluated}")
    print(f"JSON errors:        {parse_errors}")
    print(f"Evaluation errors:  {evaluation_errors}")
    print(f"Average score:      {summary['average_score']}")

    print("\nCLASSIFICATION")
    for name, count in sorted(classification_counts.items()):
        print(f"{name:20} {count}")

    print("\nISSUES")
    for name, count in sorted(issue_counts.items()):
        print(f"{name:40} {count}")

    print(f"\nReport:  {report_path}")
    print(f"Summary: {summary_path}")
    print("Training approval: NOT GRANTED")
    print("\nSEMANTIC QUALITY EVALUATION COMPLETED")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate ETHERION curated corpus."
    )

    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
    )

    args = parser.parse_args()

    run(args.input, args.output)


if __name__ == "__main__":
    main()
