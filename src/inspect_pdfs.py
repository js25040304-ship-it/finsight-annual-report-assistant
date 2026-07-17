"""Inspect annual-report PDFs before building the document pipeline.

The script checks whether every page exposes extractable text, locates target
sections, and compares pypdf with pdfplumber on representative pages.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

import pdfplumber
from pypdf import PdfReader


TARGET_KEYWORDS = (
    "公司主要业务",
    "管理层讨论与分析",
    "未来发展",
    "经营计划",
    "公司可能面临的行业风险",
    "人工智能",
)


def normalize_text(text: str) -> str:
    """Normalize whitespace while retaining paragraph boundaries."""
    text = text.replace("\u3000", " ").replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def excerpt(text: str, keyword: str, radius: int = 70) -> str:
    one_line = re.sub(r"\s+", " ", text)
    position = one_line.find(keyword)
    if position < 0:
        return one_line[: radius * 2]
    start = max(0, position - radius)
    end = min(len(one_line), position + len(keyword) + radius)
    return one_line[start:end]


def inspect_pdf(path: Path) -> dict[str, Any]:
    reader = PdfReader(path)
    page_texts: list[str] = []
    keyword_hits: dict[str, list[dict[str, Any]]] = {
        keyword: [] for keyword in TARGET_KEYWORDS
    }

    for pdf_page, page in enumerate(reader.pages, start=1):
        text = normalize_text(page.extract_text() or "")
        page_texts.append(text)
        for keyword in TARGET_KEYWORDS:
            if keyword in text:
                keyword_hits[keyword].append(
                    {
                        "pdf_page": pdf_page,
                        "excerpt": excerpt(text, keyword),
                    }
                )

    representative_pages = sorted(
        {
            hit["pdf_page"]
            for hits in keyword_hits.values()
            for hit in hits[:1]
        }
    )[:6]

    engine_comparison: list[dict[str, Any]] = []
    with pdfplumber.open(path) as pdf:
        for pdf_page in representative_pages:
            pypdf_text = page_texts[pdf_page - 1]
            plumber_text = normalize_text(pdf.pages[pdf_page - 1].extract_text() or "")
            engine_comparison.append(
                {
                    "pdf_page": pdf_page,
                    "pypdf_characters": len(pypdf_text),
                    "pdfplumber_characters": len(plumber_text),
                    "pypdf_sample": pypdf_text[:200],
                    "pdfplumber_sample": plumber_text[:200],
                }
            )

    blank_pages = [
        page_number
        for page_number, text in enumerate(page_texts, start=1)
        if len(text) < 20
    ]

    return {
        "file": path.name,
        "bytes": path.stat().st_size,
        "sha256": sha256(path),
        "page_count": len(reader.pages),
        "encrypted": reader.is_encrypted,
        "pages_with_extractable_text": sum(len(text) >= 20 for text in page_texts),
        "pages_with_little_or_no_text": blank_pages,
        "total_extracted_characters": sum(map(len, page_texts)),
        "keyword_hits": keyword_hits,
        "engine_comparison": engine_comparison,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "pdfs",
        nargs="+",
        type=Path,
        help="One or more annual-report PDF paths.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/processed/pdf_diagnostics.json"),
        help="Path for the JSON diagnostic report.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    missing = [str(path) for path in args.pdfs if not path.is_file()]
    if missing:
        raise SystemExit(f"PDF files not found: {', '.join(missing)}")

    result = {"documents": [inspect_pdf(path) for path in args.pdfs]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    for document in result["documents"]:
        print(
            f"{document['file']}: "
            f"{document['pages_with_extractable_text']}/{document['page_count']} "
            "pages contain extractable text"
        )
    print(f"Diagnostic report written to {args.output}")


if __name__ == "__main__":
    main()
