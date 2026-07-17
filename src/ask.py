"""Ask a grounded annual-report question and display verified citations."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.rag import InvalidModelResponse, ProviderError, answer_question


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--year", action="append", required=True, type=int)
    parser.add_argument(
        "--provider",
        choices=["deepseek", "gemini", "preview"],
        default="deepseek",
    )
    parser.add_argument("--model")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument(
        "--index",
        type=Path,
        default=Path("data/index/bm25_index.json"),
    )
    parser.add_argument(
        "--log-database",
        type=Path,
        default=Path("data/processed/finsight.db"),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    try:
        result, run_id = answer_question(
            index_path=args.index,
            question=args.question,
            years=args.year,
            provider=args.provider,
            model=args.model,
            top_k=args.top_k,
            log_database=args.log_database,
        )
    except (ProviderError, InvalidModelResponse, ValueError) as error:
        raise SystemExit(str(error)) from error

    print(f"状态：{result.status}")
    print(f"证据覆盖度：{result.coverage:.1%}")
    print(result.answer)
    if result.comparisons:
        print("\n关键数据对比：")
        for item in result.comparisons:
            print(
                f"- {item.metric}: 2024={item.value_2024:g}{item.unit}, "
                f"2025={item.value_2025:g}{item.unit}"
            )
    if result.citations:
        print("\n引用：")
        for citation in result.citations:
            print(
                f"- [{citation.evidence_id}] {citation.year} 年报告，"
                f"PDF 第 {citation.pdf_page} 页：{citation.quote}"
            )
    if run_id:
        print(f"\n记录编号：{run_id}")


if __name__ == "__main__":
    main()
