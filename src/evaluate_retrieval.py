"""Run the retrieval baseline against the CSV evaluation questions."""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

from src.retrieval import load_index, search_by_year


def parse_years(value: str) -> list[int]:
    years = [int(year) for year in re.findall(r"\d{4}", value)]
    if not years:
        raise ValueError(f"No report year found in: {value}")
    return years


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--questions",
        type=Path,
        default=Path("eval/test_questions.csv"),
    )
    parser.add_argument(
        "--index",
        type=Path,
        default=Path("data/index/bm25_index.json"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("eval/retrieval_results.csv"),
    )
    parser.add_argument("--top-k", type=int, default=5)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    index = load_index(args.index)
    with args.questions.open(encoding="utf-8-sig", newline="") as file:
        questions = list(csv.DictReader(file))

    rows: list[dict[str, str | int]] = []
    for question in questions:
        years = parse_years(question["year"])
        grouped = search_by_year(
            index,
            question["question"],
            years,
            top_k=args.top_k,
        )
        for year, results in grouped.items():
            for rank, result in enumerate(results, start=1):
                chunk = result.chunk
                rows.append(
                    {
                        "id": question["id"],
                        "mode": question["mode"],
                        "query_year": year,
                        "question": question["question"],
                        "rank": rank,
                        "score": f"{result.score:.4f}",
                        "chunk_id": chunk["chunk_id"],
                        "pdf_page": chunk["pdf_page"],
                        "report_page": chunk["report_page"],
                        "section": chunk["section"],
                        "subsection": chunk["subsection"],
                        "snippet": re.sub(r"\s+", " ", chunk["text"])[:240],
                    }
                )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "id",
        "mode",
        "query_year",
        "question",
        "rank",
        "score",
        "chunk_id",
        "pdf_page",
        "report_page",
        "section",
        "subsection",
        "snippet",
    ]
    with args.output.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} ranked results to {args.output}")


if __name__ == "__main__":
    main()

