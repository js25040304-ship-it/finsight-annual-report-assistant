"""Build the local BM25 retrieval index from processed annual-report chunks."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.retrieval import build_index, load_chunks, save_index


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--chunks",
        type=Path,
        default=Path("data/processed/chunks.jsonl"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/index/bm25_index.json"),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not args.chunks.is_file():
        raise SystemExit(f"Processed chunks not found: {args.chunks}")

    chunks = load_chunks(args.chunks)
    index = build_index(chunks)
    save_index(index, args.output)
    print(
        f"Indexed {index['document_count']} chunks with {index['method']} "
        f"at {args.output}"
    )


if __name__ == "__main__":
    main()

