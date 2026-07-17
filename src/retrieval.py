"""Dependency-free Chinese BM25 retrieval for the FinSight baseline."""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


INDEX_VERSION = 1
K1 = 1.5
B = 0.75

QUERY_EXPANSIONS = {
    "主要业务": "业务结构 服务内容",
    "经营表现": "经营业绩 营业收入 净利润 主要财务指标 同比",
    "证券业务": "东方财富证券 证券经纪 融资融券",
    "天天基金": "基金销售 金融电子商务服务",
    "人工智能": "AI 大模型 妙想 智能化",
    "经营风险": "行业风险 风险 应对措施",
    "风险表述": "行业风险 风险 应对措施",
    "业务方向": "未来发展战略 经营计划",
    "研发和技术投入": "研发投入 科技创新 技术研发 业务场景",
    "金融科技": "数字金融 科技赋能 智能化",
    "数字化": "数字金融 科技赋能 智能化",
}


@dataclass(frozen=True)
class SearchResult:
    score: float
    chunk: dict[str, Any]


def tokenize(text: str) -> list[str]:
    """Tokenize Chinese into character n-grams and retain ASCII terms."""
    normalized = text.lower()
    tokens = re.findall(r"[a-z]+(?:\+[a-z]+)?|\d+(?:\.\d+)?", normalized)

    for sequence in re.findall(r"[\u3400-\u9fff]+", normalized):
        if len(sequence) == 1:
            tokens.append(sequence)
            continue
        for size in (2, 3):
            if len(sequence) >= size:
                tokens.extend(
                    sequence[index : index + size]
                    for index in range(len(sequence) - size + 1)
                )
    return tokens


def expand_query(question: str) -> str:
    additions = [
        expansion
        for phrase, expansion in QUERY_EXPANSIONS.items()
        if phrase in question
    ]
    if not additions:
        return question
    return f"{question} {' '.join(additions)}"


def searchable_text(chunk: dict[str, Any]) -> str:
    return "\n".join(
        part
        for part in (chunk.get("section", ""), chunk.get("subsection", ""), chunk["text"])
        if part
    )


def build_index(chunks: Iterable[dict[str, Any]]) -> dict[str, Any]:
    documents: list[dict[str, Any]] = []
    document_frequency: Counter[str] = Counter()
    total_length = 0

    for chunk in chunks:
        token_counts = Counter(tokenize(searchable_text(chunk)))
        length = sum(token_counts.values())
        total_length += length
        document_frequency.update(token_counts.keys())
        documents.append(
            {
                "chunk": chunk,
                "token_counts": dict(token_counts),
                "length": length,
            }
        )

    document_count = len(documents)
    return {
        "version": INDEX_VERSION,
        "method": "bm25-chinese-character-ngram",
        "parameters": {"k1": K1, "b": B},
        "document_count": document_count,
        "average_document_length": total_length / document_count if document_count else 0,
        "document_frequency": dict(document_frequency),
        "documents": documents,
    }


def load_chunks(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def save_index(index: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(index, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )


def load_index(path: Path) -> dict[str, Any]:
    index = json.loads(path.read_text(encoding="utf-8"))
    if index.get("version") != INDEX_VERSION:
        raise ValueError(
            f"Unsupported index version: {index.get('version')}; expected {INDEX_VERSION}"
        )
    return index


def search(
    index: dict[str, Any],
    question: str,
    *,
    years: set[int] | None = None,
    top_k: int = 5,
) -> list[SearchResult]:
    query_counts = Counter(tokenize(expand_query(question)))
    if not query_counts or top_k < 1:
        return []

    total_documents = index["document_count"]
    average_length = index["average_document_length"] or 1
    document_frequency = index["document_frequency"]
    k1 = index["parameters"]["k1"]
    b = index["parameters"]["b"]
    results: list[SearchResult] = []

    for document in index["documents"]:
        chunk = document["chunk"]
        if years is not None and chunk["report_year"] not in years:
            continue

        length_normalization = k1 * (
            1 - b + b * document["length"] / average_length
        )
        score = 0.0
        for token, query_frequency in query_counts.items():
            term_frequency = document["token_counts"].get(token, 0)
            if not term_frequency:
                continue
            frequency = document_frequency.get(token, 0)
            inverse_document_frequency = math.log(
                1 + (total_documents - frequency + 0.5) / (frequency + 0.5)
            )
            score += (
                inverse_document_frequency
                * (term_frequency * (k1 + 1))
                / (term_frequency + length_normalization)
                * min(query_frequency, 2)
            )

        if score > 0:
            results.append(SearchResult(score=score, chunk=chunk))

    return sorted(
        results,
        key=lambda result: (-result.score, result.chunk["chunk_id"]),
    )[:top_k]


def search_by_year(
    index: dict[str, Any],
    question: str,
    years: Iterable[int],
    *,
    top_k: int = 5,
) -> dict[int, list[SearchResult]]:
    """Search each year independently to prevent cross-year result crowding."""
    return {
        year: search(index, question, years={year}, top_k=top_k)
        for year in years
    }
