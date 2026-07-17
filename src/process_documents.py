"""Extract, clean, label, and chunk the annual reports into JSONL records."""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

from pypdf import PdfReader


COMPANY = "东方财富信息股份有限公司"
STOCK_CODE = "300059"
DEFAULT_SECTION = "封面及目录"
MAX_CHARS = 800
OVERLAP_CHARS = 80

HEADER_PATTERN = re.compile(
    r"300059\s+东方财富信息股份有限公司\s+\d{4}\s*年年度报告全文"
)
TOP_SECTION_PATTERN = re.compile(r"^第[一二三四五六七八九十]+节\s+\S+")
SUBSECTION_PATTERNS = (
    re.compile(r"^[一二三四五六七八九十]+、\S+"),
    re.compile(r"^（[一二三四五六七八九十]+）\S+"),
    re.compile(r"^\d{1,2}、\S+"),
)
DOT_LEADER_PATTERN = re.compile(r"\.{3,}|…{2,}")
SENTENCE_ENDINGS = tuple("。！？；：")


@dataclass(frozen=True)
class DocumentSpec:
    report_year: int
    path: Path

    @property
    def document_title(self) -> str:
        return f"东方财富 {self.report_year} 年年度报告全文"


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    company: str
    stock_code: str
    report_year: int
    document_title: str
    source_file: str
    pdf_page: int
    report_page: int
    section: str
    subsection: str
    chunk_index: int
    text: str
    char_count: int


def normalize_line(line: str) -> str:
    line = line.replace("\u3000", " ").replace("\xa0", " ")
    line = re.sub(r"[ \t]+", " ", line).strip()
    previous = None
    while line != previous:
        previous = line
        line = re.sub(r"(?<=[\u3400-\u9fff]) (?=[\u3400-\u9fff])", "", line)
    return line


def extract_report_page(raw_lines: list[str], pdf_page: int) -> int:
    """Read the printed page number near the top; fall back to the PDF page."""
    for line in raw_lines[:8]:
        normalized = normalize_line(line)
        if re.fullmatch(r"\d{1,3}", normalized):
            return int(normalized)
    return pdf_page


def clean_lines(raw_text: str, report_page: int) -> list[str]:
    """Remove repeated headers, printed page numbers, and empty lines."""
    cleaned: list[str] = []
    for raw_line in raw_text.splitlines():
        line = normalize_line(raw_line)
        if not line:
            continue
        if HEADER_PATTERN.search(line):
            continue
        if line == str(report_page):
            continue
        section_match = re.match(r"^(第[一二三四五六七八九十]+节)\s*(\S.*)$", line)
        if section_match:
            line = f"{section_match.group(1)} {section_match.group(2)}"
        cleaned.append(line)
    return cleaned


def is_top_section(line: str) -> bool:
    return bool(TOP_SECTION_PATTERN.match(line)) and not DOT_LEADER_PATTERN.search(line)


def is_subsection(line: str) -> bool:
    return any(pattern.match(line) for pattern in SUBSECTION_PATTERNS)


def is_heading(line: str) -> bool:
    if is_top_section(line) or is_subsection(line):
        return True
    return len(line) <= 40 and line in {"目录", "释义"}


def smart_join(left: str, right: str) -> str:
    """Join wrapped PDF lines without introducing spaces inside Chinese words."""
    if not left:
        return right
    if left[-1].isascii() and left[-1].isalnum() and right[0].isascii() and right[0].isalnum():
        return f"{left} {right}"
    return f"{left}{right}"


def lines_to_paragraphs(lines: Iterable[str]) -> list[str]:
    """Reconstruct paragraphs from visual PDF line wraps."""
    paragraphs: list[str] = []
    current = ""

    for line in lines:
        if is_heading(line):
            if current:
                paragraphs.append(current)
                current = ""
            paragraphs.append(line)
            continue

        if not current:
            current = line
        else:
            current = smart_join(current, line)

        if current.endswith(SENTENCE_ENDINGS):
            paragraphs.append(current)
            current = ""

    if current:
        paragraphs.append(current)
    return paragraphs


def split_long_text(text: str, max_chars: int, overlap_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    pieces: list[str] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + max_chars)
        pieces.append(text[start:end])
        if end == len(text):
            break
        start = max(start + 1, end - overlap_chars)
    return pieces


def make_page_chunks(
    *,
    spec: DocumentSpec,
    pdf_page: int,
    report_page: int,
    paragraphs: list[str],
    section: str,
    subsection: str,
    max_chars: int,
    overlap_chars: int,
) -> tuple[list[Chunk], str, str]:
    chunks: list[Chunk] = []
    buffer: list[str] = []
    buffer_chars = 0
    chunk_subsection = ""

    def flush() -> None:
        nonlocal buffer, buffer_chars, chunk_subsection
        if not buffer:
            return
        text = "\n".join(buffer).strip()
        chunk_index = len(chunks) + 1
        chunks.append(
            Chunk(
                chunk_id=(
                    f"eastmoney-{spec.report_year}-"
                    f"p{pdf_page:04d}-c{chunk_index:03d}"
                ),
                company=COMPANY,
                stock_code=STOCK_CODE,
                report_year=spec.report_year,
                document_title=spec.document_title,
                source_file=spec.path.name,
                pdf_page=pdf_page,
                report_page=report_page,
                section=section,
                subsection=chunk_subsection,
                chunk_index=chunk_index,
                text=text,
                char_count=len(text),
            )
        )
        buffer = []
        buffer_chars = 0
        chunk_subsection = subsection

    for paragraph in paragraphs:
        if is_heading(paragraph):
            buffer_has_body = any(not is_heading(item) for item in buffer)
            if buffer_has_body:
                flush()

            if is_top_section(paragraph):
                if buffer:
                    flush()
                section = paragraph
                subsection = ""
            elif is_subsection(paragraph):
                subsection = paragraph

            chunk_subsection = subsection
            buffer.append(paragraph)
            buffer_chars += len(paragraph) + (1 if len(buffer) > 1 else 0)
            continue

        pieces = split_long_text(paragraph, max_chars, overlap_chars)
        for piece in pieces:
            added_chars = len(piece) + (1 if buffer else 0)
            if buffer and buffer_chars + added_chars > max_chars:
                flush()
            if not buffer:
                chunk_subsection = subsection
            buffer.append(piece)
            buffer_chars += len(piece) + (1 if len(buffer) > 1 else 0)
            if len(piece) >= max_chars:
                flush()

    flush()
    return chunks, section, subsection


def process_document(
    spec: DocumentSpec,
    *,
    max_chars: int = MAX_CHARS,
    overlap_chars: int = OVERLAP_CHARS,
) -> list[Chunk]:
    reader = PdfReader(spec.path)
    chunks: list[Chunk] = []
    current_section = DEFAULT_SECTION
    current_subsection = ""

    for pdf_page, page in enumerate(reader.pages, start=1):
        raw_text = page.extract_text() or ""
        raw_lines = raw_text.splitlines()
        report_page = extract_report_page(raw_lines, pdf_page)
        cleaned_lines = clean_lines(raw_text, report_page)
        paragraphs = lines_to_paragraphs(cleaned_lines)
        page_chunks, current_section, current_subsection = make_page_chunks(
            spec=spec,
            pdf_page=pdf_page,
            report_page=report_page,
            paragraphs=paragraphs,
            section=current_section,
            subsection=current_subsection,
            max_chars=max_chars,
            overlap_chars=overlap_chars,
        )
        chunks.extend(page_chunks)

    return chunks


def write_jsonl(chunks: Iterable[Chunk], output: Path) -> int:
    output.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with output.open("w", encoding="utf-8") as file:
        for chunk in chunks:
            file.write(json.dumps(asdict(chunk), ensure_ascii=False) + "\n")
            count += 1
    return count


def parse_document(value: str) -> DocumentSpec:
    try:
        year_text, path_text = value.split("=", maxsplit=1)
        year = int(year_text)
    except ValueError as error:
        raise argparse.ArgumentTypeError("Use YEAR=PATH, for example 2025=data/raw/report.pdf") from error
    path = Path(path_text)
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"PDF file not found: {path}")
    return DocumentSpec(report_year=year, path=path)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--document",
        action="append",
        required=True,
        type=parse_document,
        help="Annual report in YEAR=PATH format. Repeat for multiple reports.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/processed/chunks.jsonl"),
    )
    parser.add_argument("--max-chars", type=int, default=MAX_CHARS)
    parser.add_argument("--overlap-chars", type=int, default=OVERLAP_CHARS)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.max_chars < 100:
        raise SystemExit("--max-chars must be at least 100")
    if not 0 <= args.overlap_chars < args.max_chars:
        raise SystemExit("--overlap-chars must be non-negative and smaller than --max-chars")

    all_chunks: list[Chunk] = []
    for spec in args.document:
        document_chunks = process_document(
            spec,
            max_chars=args.max_chars,
            overlap_chars=args.overlap_chars,
        )
        all_chunks.extend(document_chunks)
        print(f"{spec.report_year}: created {len(document_chunks)} chunks")

    total = write_jsonl(all_chunks, args.output)
    print(f"Wrote {total} chunks to {args.output}")


if __name__ == "__main__":
    main()
