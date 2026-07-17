"""Run the answer pipeline over a CSV question set."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from src.evaluate_retrieval import parse_years
from src.rag import InvalidModelResponse, ProviderError, answer_question


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--questions",
        type=Path,
        default=Path("eval/test_questions.csv"),
    )
    parser.add_argument(
        "--provider",
        choices=["deepseek", "gemini", "preview"],
        default="deepseek",
    )
    parser.add_argument("--model")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument(
        "--id",
        action="append",
        help="Only run selected question IDs. Repeat for multiple IDs.",
    )
    parser.add_argument(
        "--index",
        type=Path,
        default=Path("data/index/bm25_index.json"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("eval/rag_results.csv"),
    )
    parser.add_argument(
        "--merge",
        action="store_true",
        help="Replace selected question rows in an existing output file.",
    )
    parser.add_argument(
        "--log-database",
        type=Path,
        default=Path("data/processed/finsight.db"),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    with args.questions.open(encoding="utf-8-sig", newline="") as file:
        questions = list(csv.DictReader(file))
    if args.id:
        selected_ids = set(args.id)
        questions = [question for question in questions if question["id"] in selected_ids]

    rows: list[dict[str, str | int]] = []
    for question in questions:
        years = parse_years(question["year"])
        try:
            result, run_id = answer_question(
                index_path=args.index,
                question=question["question"],
                years=years,
                provider=args.provider,
                model=args.model,
                top_k=args.top_k,
                log_database=args.log_database,
            )
            rows.append(
                {
                    "id": question["id"],
                    "mode": question.get("mode", "single"),
                    "year": question["year"],
                    "question": question["question"],
                    "provider": result.provider,
                    "model": result.model,
                    "status": result.status,
                    "coverage": f"{result.coverage:.4f}",
                    "answer": result.answer,
                    "citation_count": len(result.citations),
                    "citation_pages": ";".join(
                        f"{citation.year}:{citation.pdf_page}"
                        for citation in result.citations
                    ),
                    "run_id": run_id or "",
                    "error": "",
                }
            )
        except (ProviderError, InvalidModelResponse, ValueError) as error:
            rows.append(
                {
                    "id": question["id"],
                    "mode": question.get("mode", "single"),
                    "year": question["year"],
                    "question": question["question"],
                    "provider": args.provider,
                    "model": args.model or "",
                    "status": "error",
                    "coverage": "",
                    "answer": "",
                    "citation_count": 0,
                    "citation_pages": "",
                    "run_id": "",
                    "error": str(error),
                }
            )

    fieldnames = [
        "id",
        "mode",
        "year",
        "question",
        "provider",
        "model",
        "status",
        "coverage",
        "answer",
        "citation_count",
        "citation_pages",
        "run_id",
        "error",
    ]
    if args.merge and args.output.is_file():
        with args.output.open(encoding="utf-8-sig", newline="") as file:
            existing_rows = list(csv.DictReader(file))
        replacement_ids = {str(row["id"]) for row in rows}
        replacement_by_id = {str(row["id"]): row for row in rows}
        merged_rows: list[dict[str, str | int]] = []
        for existing in existing_rows:
            question_id = existing["id"]
            merged_rows.append(replacement_by_id.get(question_id, existing))
        existing_ids = {row["id"] for row in existing_rows}
        merged_rows.extend(
            row for row in rows if str(row["id"]) not in existing_ids
        )
        rows = merged_rows

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} answer results to {args.output}")


if __name__ == "__main__":
    main()
