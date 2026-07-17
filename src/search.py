"""Search annual-report evidence and print traceable page references."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.retrieval import SearchResult, load_index, search_by_year


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument(
        "--year",
        action="append",
        required=True,
        type=int,
        help="Report year. Repeat to compare multiple years.",
    )
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument(
        "--index",
        type=Path,
        default=Path("data/index/bm25_index.json"),
    )
    return parser.parse_args()


def print_result(rank: int, result: SearchResult) -> None:
    chunk = result.chunk
    print(
        f"[{rank}] score={result.score:.3f} | "
        f"{chunk['report_year']} | PDF {chunk['pdf_page']} 页 | "
        f"{chunk['section']} | {chunk['subsection'] or '未标注小节'}"
    )
    print(chunk["text"])
    print()


def main() -> None:
    args = parse_args()
    if not args.index.is_file():
        raise SystemExit(
            f"Index not found: {args.index}. Run `python -m src.build_index` first."
        )
    if args.top_k < 1:
        raise SystemExit("--top-k must be at least 1")

    index = load_index(args.index)
    grouped_results = search_by_year(
        index,
        args.question,
        args.year,
        top_k=args.top_k,
    )
    for year, results in grouped_results.items():
        print(f"=== {year} 年报告：{args.question} ===")
        if not results:
            print("没有找到相关文本。\n")
            continue
        for rank, result in enumerate(results, start=1):
            print_result(rank, result)


if __name__ == "__main__":
    main()

