"""Evidence-grounded answering with strict citation validation."""

from __future__ import annotations

import json
import math
import os
import re
import ssl
import sqlite3
import unicodedata
import urllib.error
import urllib.request
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import certifi

from src import usage
from src.retrieval import expand_query, load_index, search_by_year, tokenize


DEFAULT_DEEPSEEK_MODEL = "deepseek-v4-flash"
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash-lite"
DEFAULT_TOP_K = 5
MIN_EVIDENCE_COVERAGE = 0.20
REFUSAL_TEXT = "当前年报中未找到充分依据。"
TLS_CONTEXT = ssl.create_default_context(cafile=certifi.where())

SYSTEM_INSTRUCTION = """你是上市公司年报研读助手。
你只能依据用户提供的“证据”回答，不能使用外部知识、常识补充或猜测。
每个事实性结论必须能够由至少一条证据支持。
引用只能使用证据中真实存在的 evidence_id。
不要在 answer 正文中显示 evidence_id，引用由系统单独展示。
如果是跨年度问题，并且证据中包含可以按同一口径比较的数值，请将最重要的数值写入 comparisons。
comparisons 中的 value_2024 和 value_2025 必须是原始数值，不得自行换算、估算或补齐。
无法从两年证据中取得同口径数值时，comparisons 必须为空数组。
需要定性对比表时，将同一业务维度的两年内容写入 comparison_rows，
每行包含 dimension、year_2024、year_2025 和 change，不得用外部知识补齐。
跨年度数值回答按“总体变化、主要增加项、主要减少项”组织，最多列出 6 个重点，不要堆砌全部数字。
不得因为当前证据包没有出现某项信息，就断言整份年报未披露该信息。
如果证据不足以回答问题，status 必须为 insufficient_evidence，answer 必须为“当前年报中未找到充分依据。”，citations 必须为空数组。
跨年度问题应分别说明各年份，再总结共同点或变化；不得混淆年份。
跨年度比较应检查类别、编号或排序、具体表述和应对措施；即使没有实质变化，也要说明仅有的形式变化。
证据块和分页是系统的技术拆分，不是年报内容变化；不得把证据位于不同块或不同页解释为表述变化。
回答使用简洁中文，不提供投资建议。"""

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {
            "type": "string",
            "enum": ["answered", "insufficient_evidence"],
        },
        "answer": {"type": "string"},
        "citations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "evidence_id": {"type": "string"},
                },
                "required": ["evidence_id"],
                "additionalProperties": False,
            },
        },
        "comparisons": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "metric": {"type": "string"},
                    "value_2024": {"type": "number"},
                    "value_2025": {"type": "number"},
                    "unit": {"type": "string"},
                },
                "required": ["metric", "value_2024", "value_2025", "unit"],
                "additionalProperties": False,
            },
        },
        "comparison_rows": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "dimension": {"type": "string"},
                    "year_2024": {"type": "string"},
                    "year_2025": {"type": "string"},
                    "change": {"type": "string"},
                },
                "required": ["dimension", "year_2024", "year_2025", "change"],
                "additionalProperties": False,
            },
        },
    },
    "required": [
        "status",
        "answer",
        "citations",
        "comparisons",
        "comparison_rows"
    ],
    "additionalProperties": False,
}


class ProviderError(RuntimeError):
    """Raised when a model provider cannot return a usable response."""


class DeepSeekError(ProviderError):
    """Raised when DeepSeek cannot return a usable response."""


class GeminiError(ProviderError):
    """Raised when Gemini cannot return a usable response."""


class InvalidModelResponse(ValueError):
    """Raised when a model response violates citation constraints."""


@dataclass(frozen=True)
class Evidence:
    evidence_id: str
    score: float
    chunk_id: str
    year: int
    pdf_page: int
    report_page: int
    section: str
    subsection: str
    text: str


@dataclass(frozen=True)
class Citation:
    evidence_id: str
    year: int
    pdf_page: int
    report_page: int
    source_file: str
    quote: str


@dataclass(frozen=True)
class ComparisonMetric:
    metric: str
    value_2024: float
    value_2025: float
    unit: str


@dataclass(frozen=True)
class QualitativeComparisonRow:
    dimension: str
    year_2024: str
    year_2025: str
    change: str


@dataclass(frozen=True)
class RAGAnswer:
    status: str
    answer: str
    citations: list[Citation]
    evidence: list[Evidence]
    provider: str
    model: str
    coverage: float
    comparisons: list[ComparisonMetric] | None = None
    comparison_rows: list[QualitativeComparisonRow] | None = None


def load_local_env(path: Path = Path(".env")) -> None:
    """Load simple KEY=VALUE entries without overriding process variables."""
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", maxsplit=1)
        key = key.strip()
        value = value.strip().strip("\"'")
        if key.startswith(("DEEPSEEK_", "GEMINI_")):
            os.environ.setdefault(key, value)


def normalize_question(question: str) -> str:
    """Remove presentation-only differences before retrieval and generation."""
    normalized = unicodedata.normalize("NFKC", question)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    normalized = re.sub(r"[?？!！。；;，,\s]+$", "", normalized)
    normalized = normalized.replace("有何", "有什么")
    normalized = normalized.replace("有什么不同", "有什么区别")
    normalized = normalized.replace("有什么差异", "有什么区别")
    normalized = normalized.replace("有啥不同", "有什么区别")
    normalized = normalized.replace("有啥区别", "有什么区别")
    normalized = normalized.replace("有何差异", "有什么区别")
    return normalized


def build_evidence(
    index: dict[str, Any],
    question: str,
    years: Iterable[int],
    *,
    top_k: int = DEFAULT_TOP_K,
    hybrid: bool = False,
) -> list[Evidence]:
    is_risk_question = "风险" in question
    if is_risk_question:
        evidence: list[Evidence] = []
        for year in years:
            risk_chunks = [
                document["chunk"]
                for document in index["documents"]
                if document["chunk"]["report_year"] == year
                and "管理层讨论与分析" in document["chunk"]["section"]
                and "风险" in document["chunk"]["subsection"]
                and (
                    len(document["chunk"]["text"]) >= 80
                    or "公司可能面临的行业风险" in document["chunk"]["text"]
                )
            ]
            risk_chunks.sort(
                key=lambda chunk: (
                    int(re.match(r"(\d+)", chunk["subsection"]).group(1))
                    if re.match(r"(\d+)", chunk["subsection"])
                    else 99,
                    chunk["pdf_page"],
                    chunk["chunk_index"],
                )
            )
            for rank, chunk in enumerate(risk_chunks, start=1):
                evidence.append(
                    Evidence(
                        evidence_id=f"E{year}-{rank}",
                        score=0.0,
                        chunk_id=chunk["chunk_id"],
                        year=year,
                        pdf_page=chunk["pdf_page"],
                        report_page=chunk["report_page"],
                        section=chunk["section"],
                        subsection=chunk["subsection"],
                        text=chunk["text"],
                    )
                )
        return evidence

    if hybrid:
        from src.hybrid import hybrid_search
        grouped = {y: hybrid_search(index, question, y, top_k) for y in years}
    else:
        grouped = search_by_year(index, question, years, top_k=top_k)
    evidence: list[Evidence] = []
    for year, results in grouped.items():
        for rank, result in enumerate(results[:top_k], start=1):
            chunk = result.chunk
            evidence.append(
                Evidence(
                    evidence_id=f"E{year}-{rank}",
                    score=result.score,
                    chunk_id=chunk["chunk_id"],
                    year=year,
                    pdf_page=chunk["pdf_page"],
                    report_page=chunk["report_page"],
                    section=chunk["section"],
                    subsection=chunk["subsection"],
                    text=chunk["text"],
                )
            )
    return evidence


def evidence_coverage(
    index: dict[str, Any],
    question: str,
    evidence: list[Evidence],
) -> float:
    """Estimate whether distinctive words in the question occur in evidence."""
    query_tokens = set(tokenize(expand_query(question)))
    if not query_tokens or not evidence:
        return 0.0

    evidence_tokens = set()
    for item in evidence:
        evidence_tokens.update(tokenize(item.text))

    document_count = index["document_count"]
    document_frequency = index["document_frequency"]
    weighted_total = 0.0
    weighted_match = 0.0
    for token in query_tokens:
        frequency = document_frequency.get(token, 0)
        weight = math.log(1 + (document_count + 0.5) / (frequency + 0.5))
        weighted_total += weight
        if token in evidence_tokens:
            weighted_match += weight
    return weighted_match / weighted_total if weighted_total else 0.0


def structured_risk_coverage(
    question: str,
    evidence: list[Evidence],
    years: Iterable[int],
) -> float:
    """Recognize broad risk queries backed by the report's dedicated risk section."""
    compact_question = re.sub(r"\s+", "", question)
    supported_scopes = (
        "主要风险",
        "风险因素",
        "经营风险",
        "行业风险",
        "哪些风险",
        "什么风险",
        "风险有哪些",
        "公司的风险",
        "风险及应对",
        "风险和应对",
        "风险与应对",
        "资本市场景气度",
        "市场景气度",
        "信息传输",
        "交易系统",
        "系统安全",
        "网络安全",
        "宏观经济",
        "行业政策",
        "行业竞争",
        "法律合规",
        "合规风险",
    )
    if "风险" not in compact_question or not any(
        scope in compact_question for scope in supported_scopes
    ):
        return 0.0

    requested_years = set(years)
    covered_years = {
        item.year
        for item in evidence
        if "管理层讨论与分析" in item.section
        and "风险" in item.subsection
        and len(item.text) >= 80
    }
    return 1.0 if requested_years and requested_years <= covered_years else 0.0


def format_prompt(question: str, years: Iterable[int], evidence: list[Evidence]) -> str:
    evidence_payload = [
        {
            "evidence_id": item.evidence_id,
            "year": item.year,
            "pdf_page": item.pdf_page,
            "report_page": item.report_page,
            "section": item.section,
            "subsection": item.subsection,
            "text": item.text,
        }
        for item in evidence
    ]
    return (
        f"问题：{question}\n"
        f"要求分析的报告年份：{', '.join(map(str, years))}\n"
        "请严格依据以下 JSON 证据回答：\n"
        f"{json.dumps(evidence_payload, ensure_ascii=False)}"
    )


def call_gemini(
    *,
    prompt: str,
    api_key: str,
    model: str = DEFAULT_GEMINI_MODEL,
    timeout: int = 60,
) -> dict[str, Any]:
    if not re.fullmatch(r"[A-Za-z0-9._-]+", model):
        raise GeminiError("Gemini model name contains unsupported characters")
    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent"
    )
    payload = {
        "system_instruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": RESPONSE_SCHEMA,
            "maxOutputTokens": 2048,
        },
    }
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(
            request,
            timeout=timeout,
            context=TLS_CONTEXT,
        ) as response:
            response_data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise GeminiError(f"Gemini HTTP {error.code}: {detail[:500]}") from error
    except (urllib.error.URLError, TimeoutError) as error:
        raise GeminiError(f"Gemini request failed: {error}") from error

    try:
        parts = response_data["candidates"][0]["content"]["parts"]
        text = "".join(part.get("text", "") for part in parts)
        return json.loads(text)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as error:
        raise GeminiError("Gemini returned an unexpected response structure") from error


def call_deepseek(
    *,
    prompt: str,
    api_key: str,
    model: str = DEFAULT_DEEPSEEK_MODEL,
    timeout: int = 120,
    system_prompt: str | None = None,
    tools: list[dict] | None = None,
) -> dict[str, Any]:
    if not re.fullmatch(r"[A-Za-z0-9._-]+", model):
        raise DeepSeekError("DeepSeek model name contains unsupported characters")
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": system_prompt or (
                    f"{SYSTEM_INSTRUCTION}\n"
                    "必须只输出一个 JSON 对象，不要输出 Markdown。JSON 格式示例："
                    '{"status":"answered","answer":"回答内容",'
                    '"citations":[{"evidence_id":"E2025-1"}],'
                    '"comparisons":[],"comparison_rows":[]}'
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "response_format": {"type": "json_object"},
        "thinking": {"type": "disabled"},
        "temperature": 0,
        "max_tokens": 2048,
    }
    if tools:
        payload.pop("response_format")
        payload.update(tools=tools, tool_choice="auto")
    request = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    usage.begin()
    try:
        with urllib.request.urlopen(
            request,
            timeout=timeout,
            context=TLS_CONTEXT,
        ) as response:
            response_data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise DeepSeekError(f"DeepSeek HTTP {error.code}: {detail[:500]}") from error
    except (urllib.error.URLError, TimeoutError) as error:
        raise DeepSeekError(f"DeepSeek request failed: {error}") from error

    try:
        usage.record(response_data.get("usage"))
        choice = response_data["choices"][0]
        if choice.get("finish_reason") == "length":
            raise DeepSeekError("DeepSeek response was truncated")
        calls = choice["message"].get("tool_calls")
        if tools and calls:
            if not isinstance(calls, list) or len(calls) != 1 or calls[0]["type"] != "function":
                raise DeepSeekError("Expected one tool call")
            function = calls[0]["function"]
            return {"_tool": function["name"], "arguments": json.loads(function["arguments"])}
        content = choice["message"]["content"]
        if not content:
            raise DeepSeekError("DeepSeek returned empty content")
        parsed = json.loads(content)
        if tools and isinstance(parsed, dict) and "_tool" in parsed:
            raise DeepSeekError("Expected a native tool call")
        return parsed
    except DeepSeekError:
        raise
    except (KeyError, IndexError, TypeError, AttributeError, json.JSONDecodeError) as error:
        raise DeepSeekError("DeepSeek returned an unexpected response structure") from error


def validate_model_response(
    raw: dict[str, Any],
    evidence: list[Evidence],
    *,
    source_files: dict[int, str],
) -> tuple[str, str, list[Citation]]:
    status = raw.get("status")
    answer = raw.get("answer")
    raw_citations = raw.get("citations")
    if status not in {"answered", "insufficient_evidence"}:
        raise InvalidModelResponse("Unknown answer status")
    if not isinstance(answer, str) or not isinstance(raw_citations, list):
        raise InvalidModelResponse("Answer or citations have the wrong type")

    if status == "insufficient_evidence":
        if raw_citations:
            raise InvalidModelResponse("Refusal responses cannot contain citations")
        return status, REFUSAL_TEXT, []

    evidence_by_id = {item.evidence_id: item for item in evidence}
    citations: list[Citation] = []
    cited_evidence_ids: set[str] = set()
    for item in raw_citations:
        if not isinstance(item, dict):
            raise InvalidModelResponse("Citation must be an object")
        evidence_id = item.get("evidence_id")
        if evidence_id not in evidence_by_id:
            raise InvalidModelResponse(f"Unknown evidence id: {evidence_id}")
        source = evidence_by_id[evidence_id]
        if evidence_id in cited_evidence_ids:
            continue
        cited_evidence_ids.add(evidence_id)
        citations.append(
            Citation(
                evidence_id=evidence_id,
                year=source.year,
                pdf_page=source.pdf_page,
                report_page=source.report_page,
                source_file=source_files[source.year],
                quote=source.text[:200].strip(),
            )
        )
    if not citations:
        raise InvalidModelResponse("Answered responses require at least one citation")
    return status, answer.strip(), citations


def parse_comparisons(raw: dict[str, Any]) -> list[ComparisonMetric]:
    """Validate optional, same-basis 2024/2025 metrics returned by the model."""
    raw_comparisons = raw.get("comparisons", [])
    if not isinstance(raw_comparisons, list):
        return []

    comparisons: list[ComparisonMetric] = []
    seen_metrics: set[str] = set()
    for item in raw_comparisons[:8]:
        if not isinstance(item, dict):
            continue
        metric = item.get("metric")
        unit = item.get("unit")
        value_2024 = item.get("value_2024")
        value_2025 = item.get("value_2025")
        if (
            not isinstance(metric, str)
            or not metric.strip()
            or len(metric) > 40
            or not isinstance(unit, str)
            or len(unit) > 12
            or isinstance(value_2024, bool)
            or isinstance(value_2025, bool)
            or not isinstance(value_2024, (int, float))
            or not isinstance(value_2025, (int, float))
            or not math.isfinite(value_2024)
            or not math.isfinite(value_2025)
        ):
            continue
        clean_metric = metric.strip()
        if clean_metric in seen_metrics:
            continue
        seen_metrics.add(clean_metric)
        comparisons.append(
            ComparisonMetric(
                metric=clean_metric,
                value_2024=float(value_2024),
                value_2025=float(value_2025),
                unit=unit.strip(),
            )
        )
    return comparisons


def parse_qualitative_comparisons(
    raw: dict[str, Any],
) -> list[QualitativeComparisonRow]:
    raw_rows = raw.get("comparison_rows", [])
    if not isinstance(raw_rows, list):
        return []

    rows: list[QualitativeComparisonRow] = []
    seen_dimensions: set[str] = set()
    for item in raw_rows[:8]:
        if not isinstance(item, dict):
            continue
        values = {
            key: item.get(key)
            for key in ("dimension", "year_2024", "year_2025", "change")
        }
        if any(not isinstance(value, str) or not value.strip() for value in values.values()):
            continue
        if len(values["dimension"]) > 30:
            continue
        dimension = values["dimension"].strip()
        if dimension in seen_dimensions:
            continue
        seen_dimensions.add(dimension)
        rows.append(
            QualitativeComparisonRow(
                dimension=dimension,
                year_2024=values["year_2024"].strip()[:240],
                year_2025=values["year_2025"].strip()[:240],
                change=values["change"].strip()[:240],
            )
        )
    return rows


def parse_answer_comparisons(answer: str) -> list[ComparisonMetric]:
    """Extract clearly paired RMB values when a provider omits comparisons."""
    pattern = re.compile(
        r"2024年"
        r"(?P<metric>[^，。；\n]{1,50}?)"
        r"(?:为|是)"
        r"(?P<value_2024>-?[\d,]+(?:\.\d+)?)\s*元"
        r"[^。；\n]{0,80}?"
        r"2025年"
        r"[^，。；\n]{0,30}?"
        r"(?:为|是)"
        r"(?P<value_2025>-?[\d,]+(?:\.\d+)?)\s*元"
    )
    comparisons: list[ComparisonMetric] = []
    seen_metrics: set[str] = set()
    for match in pattern.finditer(answer):
        metric = match.group("metric").strip("，,：:、 ")
        if metric in seen_metrics:
            continue
        seen_metrics.add(metric)
        comparisons.append(
            ComparisonMetric(
                metric=metric,
                value_2024=float(match.group("value_2024").replace(",", "")),
                value_2025=float(match.group("value_2025").replace(",", "")),
                unit="元",
            )
        )
        if len(comparisons) == 8:
            break
    return comparisons


def _extract_paired_rows(text: str) -> list[ComparisonMetric]:
    number = r"-?[\d,]+(?:\.\d+)?"
    row_pattern = re.compile(
        rf"(?P<metric>[\u4e00-\u9fff“”‘’（）()、·\-－]+?)\s+"
        rf"(?P<current>{number})\s+"
        rf"(?P<prior>{number})"
    )
    rows: list[ComparisonMetric] = []
    for match in row_pattern.finditer(text):
        metric = match.group("metric").strip("，,：:、 ")
        if not metric or len(metric) > 40:
            continue
        rows.append(
            ComparisonMetric(
                metric=metric,
                value_2024=float(match.group("prior").replace(",", "")),
                value_2025=float(match.group("current").replace(",", "")),
                unit="元",
            )
        )
    return rows


def _extract_core_financial_metrics(
    evidence: list[Evidence],
    focus: str,
) -> list[ComparisonMetric]:
    number = r"-?[\d,]+(?:\.\d+)?"
    definitions = [
        (
            "营业总收入",
            rf"营业总收入（元）\s*({number})\s*({number})",
            "元",
        ),
        (
            "归母净利润",
            rf"归属于上市公司股东的净利润（元）\s*({number})\s*({number})",
            "元",
        ),
        (
            "扣非净利润",
            rf"归属于上市公司股东的扣除非经常性损益的净利润（元）\s*({number})\s*({number})",
            "元",
        ),
        (
            "经营活动现金流量净额",
            rf"经营活动产生的现金流量净额（元）\s*({number})\s*({number})",
            "元",
        ),
        (
            "基本每股收益",
            rf"基本每股收益（元/股）\s*({number})\s*({number})",
            "元/股",
        ),
        (
            "稀释每股收益",
            rf"稀释每股收益（元/股）\s*({number})\s*({number})",
            "元/股",
        ),
        (
            "加权平均净资产收益率",
            rf"加权平均净资产收益率\s*({number})%\s*({number})%",
            "%",
        ),
        (
            "资产总额",
            rf"资产总额（元）\s*({number})\s*({number})",
            "元",
        ),
        (
            "归母净资产",
            rf"归属于上市公司股东的净资产（元）\s*({number})\s*({number})",
            "元",
        ),
    ]
    metrics: list[ComparisonMetric] = []
    source_text = next(
        (
            item.text
            for item in evidence
            if item.year == 2025
            and "主要会计数据和财务指标" in item.text
            and "营业总收入（元）" in item.text
        ),
        "",
    )
    for metric, pattern, unit in definitions:
        match = re.search(pattern, source_text)
        if not match:
            continue
        metrics.append(
            ComparisonMetric(
                metric=metric,
                value_2024=float(match.group(2).replace(",", "")),
                value_2025=float(match.group(1).replace(",", "")),
                unit=unit,
            )
        )

    if "营业总收入" in focus and "资产总额" in focus:
        return metrics
    if "每股收益" in focus:
        wanted = {"基本每股收益", "稀释每股收益", "加权平均净资产收益率"}
    elif "资产总额" in focus:
        wanted = {"资产总额", "归母净资产"}
    elif "经营活动产生的现金流量净额" in focus:
        wanted = {"经营活动现金流量净额", "归母净利润"}
    elif "扣除非经常性损益" in focus and "营业总收入" not in focus:
        wanted = {"归母净利润", "扣非净利润"}
    elif "营业总收入" in focus and "扣除非经常性损益" in focus:
        wanted = {"营业总收入", "归母净利润", "扣非净利润"}
    else:
        return metrics
    return [item for item in metrics if item.metric in wanted]


def _extract_research_metrics(
    evidence: list[Evidence],
    focus: str,
) -> list[ComparisonMetric]:
    number = r"-?[\d,]+(?:\.\d+)?"
    definitions = [
        ("研发投入金额", rf"研发投入金额（元）\s*({number})\s*({number})", "元"),
        (
            "研发投入占营业总收入比例",
            rf"研发投入占营业总收入比例\s*({number})%\s*({number})%",
            "%",
        ),
        (
            "研发支出资本化金额",
            rf"研发支出资本化的金额（元）\s*({number})\s*({number})",
            "元",
        ),
        (
            "资本化研发支出占研发投入比例",
            rf"资本化研发支出占研发投入的比例\s*({number})%\s*({number})%",
            "%",
        ),
        ("研发人员数量", rf"研发人员数量（人）\s*({number})\s*({number})", "人"),
        ("研发人员数量占比", rf"研发人员数量占比\s*({number})%\s*({number})%", "%"),
        ("本科及以下", rf"本科及以下\s*({number})\s*({number})", "人"),
        ("硕士", rf"硕士\s*({number})\s*({number})", "人"),
        ("博士", rf"博士\s*({number})\s*({number})", "人"),
        ("30岁以下", rf"30岁以下\s*({number})\s*({number})", "人"),
        ("30至40岁", rf"30[~～至]40岁\s*({number})\s*({number})", "人"),
        ("40岁以上", rf"40岁以上\s*({number})\s*({number})", "人"),
    ]
    source_text = "".join(
        item.text
        for item in evidence
        if item.year == 2025 and item.subsection == "4、研发投入"
    )
    metrics: list[ComparisonMetric] = []
    for metric, pattern, unit in definitions:
        match = re.search(pattern, source_text)
        if not match:
            continue
        metrics.append(
            ComparisonMetric(
                metric=metric,
                value_2024=float(match.group(2).replace(",", "")),
                value_2025=float(match.group(1).replace(",", "")),
                unit=unit,
            )
        )

    if "研发人员学历" in focus:
        wanted = {"本科及以下", "硕士", "博士", "30岁以下", "30至40岁", "40岁以上"}
    elif "研发人员数量" in focus:
        wanted = {"研发人员数量", "研发人员数量占比"}
    elif "研发投入占营业总收入比例" in focus:
        wanted = {
            "研发投入占营业总收入比例",
            "资本化研发支出占研发投入比例",
        }
    elif "研发投入金额" in focus:
        wanted = {"研发投入金额", "研发支出资本化金额"}
    else:
        wanted = {
            "研发投入金额",
            "研发投入占营业总收入比例",
            "研发人员数量",
            "研发人员数量占比",
        }
    return [item for item in metrics if item.metric in wanted]


def extract_evidence_comparisons(
    evidence: list[Evidence],
    focus: str = "",
) -> list[ComparisonMetric]:
    """Read 2025/current and 2024/prior values directly from evidence tables."""
    if "研发投入" in focus or "研发人员" in focus:
        return _extract_research_metrics(evidence, focus)
    if "主要会计数据" in focus:
        return _extract_core_financial_metrics(evidence, focus)

    if "投资活动" in focus:
        wanted_metrics = {
            "投资活动产生的现金流量净额": 0,
            "投资活动现金流入小计": 1,
            "投资活动现金流出小计": 2,
            "收回投资收到的现金": 3,
            "投资支付的现金": 4,
            "取得投资收益收到的现金": 5,
        }
        found: dict[str, tuple[int, ComparisonMetric]] = {}
        for item in evidence:
            if item.year != 2025 or "投资活动" not in item.text:
                continue
            for row in _extract_paired_rows(item.text):
                stored = found.get(row.metric)
                if (
                    row.metric in wanted_metrics
                    and (stored is None or item.pdf_page < stored[0])
                ):
                    found[row.metric] = (item.pdf_page, row)
        return sorted(
            (item[1] for item in found.values()),
            key=lambda row: wanted_metrics[row.metric],
        )

    if "长期股权投资" in focus:
        wanted_phrases = (
            "成本法核算的长期股权投资收益",
            "权益法核算的长期股权投资收益",
            "合计",
        )
        for item in evidence:
            if (
                item.year == 2025
                and "本期发生额上期发生额" in item.text
                and "成本法核算的长期股权投资收益" in item.text
            ):
                rows = _extract_paired_rows(
                    item.text.split("本期发生额上期发生额", maxsplit=1)[1]
                )
                return [
                    row
                    for row in rows
                    if any(phrase == row.metric for phrase in wanted_phrases)
                ]

    candidates: list[list[ComparisonMetric]] = []
    for item in evidence:
        if (
            item.year != 2025
            or "本期发生额上期发生额" not in item.text
            or "单位：元" not in item.text
        ):
            continue
        table_text = item.text.split("本期发生额上期发生额", maxsplit=1)[1]
        rows = _extract_paired_rows(table_text)
        if rows:
            candidates.append(rows)

    if not candidates:
        return []
    most_complete = max(candidates, key=len)
    most_complete.sort(
        key=lambda item: (
            0 if item.metric == "合计" else 1,
            -abs(item.value_2025 - item.value_2024),
        )
    )
    return most_complete[:8]


def wants_quantitative_comparison(question: str) -> bool:
    keywords = {
        "投资",
        "收益",
        "收入",
        "利润",
        "营收",
        "现金流",
        "金额",
        "指标",
        "资产",
        "负债",
        "成本",
        "费用",
        "研发投入",
        "研发人员",
    }
    return any(keyword in question for keyword in keywords)


def preview_answer(
    evidence: list[Evidence],
    *,
    source_files: dict[int, str],
) -> tuple[str, str, list[Citation]]:
    """Return a clearly labeled evidence preview without pretending to be an LLM."""
    citations: list[Citation] = []
    seen_years: set[int] = set()
    for item in evidence:
        if item.year in seen_years:
            continue
        seen_years.add(item.year)
        quote = item.text[:120]
        citations.append(
            Citation(
                evidence_id=item.evidence_id,
                year=item.year,
                pdf_page=item.pdf_page,
                report_page=item.report_page,
                source_file=source_files[item.year],
                quote=quote,
            )
        )
    return (
        "preview",
        "本地证据预览：已找到候选原文；配置模型 API Key 后才能生成并评测正式回答。",
        citations,
    )


def initialize_log_database(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS qa_runs (
                run_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                question TEXT NOT NULL,
                years_json TEXT NOT NULL,
                provider TEXT NOT NULL,
                model TEXT NOT NULL,
                status TEXT NOT NULL,
                answer TEXT NOT NULL,
                coverage REAL NOT NULL,
                citations_json TEXT NOT NULL,
                evidence_json TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS answer_cache (
                cache_key TEXT PRIMARY KEY,
                raw_response_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )


def make_answer_cache_key(
    *,
    question: str,
    years: list[int],
    provider: str,
    model: str,
    top_k: int,
    evidence: list[Evidence],
    retrieval_query: str | None = None,
    output_mode: str = "standard",
) -> str:
    return json.dumps(
        {
            "question": question,
            "retrieval_query": retrieval_query,
            "output_mode": output_mode,
            "years": sorted(years),
            "provider": provider,
            "model": model,
            "top_k": top_k,
            "evidence": [item.chunk_id for item in evidence],
        },
        ensure_ascii=False,
        sort_keys=True,
    )


def load_cached_response(path: Path, cache_key: str) -> dict[str, Any] | None:
    initialize_log_database(path)
    with sqlite3.connect(path) as connection:
        row = connection.execute(
            "SELECT raw_response_json FROM answer_cache WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()
    if row is None:
        return None
    try:
        cached = json.loads(row[0])
    except json.JSONDecodeError:
        return None
    return cached if isinstance(cached, dict) else None


def save_cached_response(path: Path, cache_key: str, raw: dict[str, Any]) -> None:
    initialize_log_database(path)
    with sqlite3.connect(path) as connection:
        connection.execute(
            """
            INSERT INTO answer_cache (cache_key, raw_response_json, created_at)
            VALUES (?, ?, ?)
            ON CONFLICT(cache_key) DO UPDATE SET
                raw_response_json = excluded.raw_response_json,
                created_at = excluded.created_at
            """,
            (
                cache_key,
                json.dumps(raw, ensure_ascii=False),
                datetime.now(timezone.utc).isoformat(),
            ),
        )


def log_answer(path: Path, question: str, years: list[int], result: RAGAnswer) -> str:
    initialize_log_database(path)
    run_id = str(uuid.uuid4())
    with sqlite3.connect(path) as connection:
        connection.execute(
            """
            INSERT INTO qa_runs (
                run_id, created_at, question, years_json, provider, model,
                status, answer, coverage, citations_json, evidence_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                datetime.now(timezone.utc).isoformat(),
                question,
                json.dumps(years),
                result.provider,
                result.model,
                result.status,
                result.answer,
                result.coverage,
                json.dumps([asdict(item) for item in result.citations], ensure_ascii=False),
                json.dumps([asdict(item) for item in result.evidence], ensure_ascii=False),
            ),
        )
    return run_id


def answer_question(
    *,
    index_path: Path,
    question: str,
    years: list[int],
    provider: str,
    model: str | None = None,
    top_k: int = DEFAULT_TOP_K,
    log_database: Path | None = None,
    retrieval_query: str | None = None,
    require_comparison_table: bool = False,
    supplemental_evidence: tuple[Evidence, ...] = (),
    hybrid: bool = False,
) -> tuple[RAGAnswer, str | None]:
    normalized_question = normalize_question(question)
    if not normalized_question:
        raise ValueError("Question cannot be empty")
    normalized_retrieval_query = normalize_question(
        retrieval_query or normalized_question
    )
    index = load_index(index_path)
    evidence = build_evidence(
        index,
        normalized_retrieval_query,
        years,
        hybrid=hybrid,
        top_k=top_k,
    )
    if supplemental_evidence:
        evidence.extend(e for e in supplemental_evidence if e.year in years)
    coverage = max(
        evidence_coverage(index, normalized_retrieval_query, evidence),
        structured_risk_coverage(normalized_question, evidence, years),
    )
    evidence_comparisons = (
        extract_evidence_comparisons(
            evidence,
            focus=normalized_retrieval_query,
        )
        if set(years) == {2024, 2025}
        and wants_quantitative_comparison(normalized_question)
        else []
    )
    source_files = {
        document["chunk"]["report_year"]: document["chunk"]["source_file"]
        for document in index["documents"]
    }

    if coverage < MIN_EVIDENCE_COVERAGE:
        result = RAGAnswer(
            status="insufficient_evidence",
            answer=REFUSAL_TEXT,
            citations=[],
            evidence=evidence,
            provider="local-rule",
            model="coverage-check",
            coverage=coverage,
        )
    elif provider == "preview":
        status, answer, citations = preview_answer(
            evidence,
            source_files=source_files,
        )
        result = RAGAnswer(
            status=status,
            answer=answer,
            citations=citations,
            evidence=evidence,
            provider=provider,
            model="none",
            coverage=coverage,
        )
    elif provider == "deepseek":
        load_local_env()
        api_key = os.environ.get("DEEPSEEK_API_KEY", "")
        effective_model = model or os.environ.get(
            "DEEPSEEK_MODEL",
            DEFAULT_DEEPSEEK_MODEL,
        )
        if not api_key:
            raise DeepSeekError(
                "DEEPSEEK_API_KEY is not configured. Add it to .env "
                "or use --provider preview."
            )
        prompt = format_prompt(normalized_question, years, evidence)
        if require_comparison_table:
            prompt += (
                "\n输出要求：comparison_rows 必须包含 2 至 8 行。"
                "每行按同一业务维度填写 dimension、year_2024、year_2025、change；"
                "内容保持简洁，若证据未显示实质变化，应明确写“未见实质变化”。"
            )
        cache_key = make_answer_cache_key(
            question=normalized_question,
            years=years,
            provider=provider,
            model=effective_model,
            top_k=top_k,
            evidence=evidence,
            retrieval_query=normalized_retrieval_query,
            output_mode="comparison_table" if require_comparison_table else "standard",
        )
        raw = (
            load_cached_response(log_database, cache_key)
            if log_database is not None
            else None
        )
        if raw is None:
            raw = call_deepseek(
                prompt=prompt,
                api_key=api_key,
                model=effective_model,
            )
        status, answer, citations = validate_model_response(
            raw,
            evidence,
            source_files=source_files,
        )
        comparison_rows = (
            parse_qualitative_comparisons(raw)
            if require_comparison_table
            else []
        )
        if (
            require_comparison_table
            and status == "answered"
            and len(comparison_rows) < 2
        ):
            raw = call_deepseek(
                prompt=(
                    f"{prompt}\n"
                    "上一次输出的 comparison_rows 不足 2 行。请重新输出完整 JSON，"
                    "至少拆分为“风险影响”和“应对措施”两个维度。"
                ),
                api_key=api_key,
                model=effective_model,
            )
            status, answer, citations = validate_model_response(
                raw,
                evidence,
                source_files=source_files,
            )
            comparison_rows = parse_qualitative_comparisons(raw)
        if status == "insufficient_evidence" and evidence_comparisons:
            raw = call_deepseek(
                prompt=(
                    f"{prompt}\n"
                    "补充要求：证据中存在本期发生额与上期发生额的同口径表格，"
                    "请依据这些数值回答，不要拒答。"
                ),
                api_key=api_key,
                model=effective_model,
            )
            status, answer, citations = validate_model_response(
                raw,
                evidence,
                source_files=source_files,
            )
        if log_database is not None:
            save_cached_response(log_database, cache_key, raw)
        comparisons = evidence_comparisons
        if set(years) == {2024, 2025} and not comparisons:
            comparisons = parse_comparisons(raw)
        if set(years) == {2024, 2025} and not comparisons:
            comparisons = parse_answer_comparisons(answer)
        result = RAGAnswer(
            status=status,
            answer=answer,
            citations=citations,
            evidence=evidence,
            provider=provider,
            model=effective_model,
            coverage=coverage,
            comparisons=comparisons,
            comparison_rows=comparison_rows,
        )
    elif provider == "gemini":
        load_local_env()
        api_key = os.environ.get("GEMINI_API_KEY", "")
        effective_model = model or os.environ.get(
            "GEMINI_MODEL",
            DEFAULT_GEMINI_MODEL,
        )
        if not api_key:
            raise GeminiError(
                "GEMINI_API_KEY is not configured. Copy .env.example to .env "
                "and add your key, or use --provider preview."
            )
        prompt = format_prompt(normalized_question, years, evidence)
        if require_comparison_table:
            prompt += (
                "\n输出要求：comparison_rows 必须包含 2 至 8 行，"
                "逐行对比同一业务维度的2024年、2025年内容和变化判断。"
            )
        cache_key = make_answer_cache_key(
            question=normalized_question,
            years=years,
            provider=provider,
            model=effective_model,
            top_k=top_k,
            evidence=evidence,
            retrieval_query=normalized_retrieval_query,
            output_mode="comparison_table" if require_comparison_table else "standard",
        )
        raw = (
            load_cached_response(log_database, cache_key)
            if log_database is not None
            else None
        )
        if raw is None:
            raw = call_gemini(
                prompt=prompt,
                api_key=api_key,
                model=effective_model,
            )
        status, answer, citations = validate_model_response(
            raw,
            evidence,
            source_files=source_files,
        )
        comparison_rows = (
            parse_qualitative_comparisons(raw)
            if require_comparison_table
            else []
        )
        if log_database is not None:
            save_cached_response(log_database, cache_key, raw)
        comparisons = evidence_comparisons
        if set(years) == {2024, 2025} and not comparisons:
            comparisons = parse_comparisons(raw)
        if set(years) == {2024, 2025} and not comparisons:
            comparisons = parse_answer_comparisons(answer)
        result = RAGAnswer(
            status=status,
            answer=answer,
            citations=citations,
            evidence=evidence,
            provider=provider,
            model=effective_model,
            coverage=coverage,
            comparisons=comparisons,
            comparison_rows=comparison_rows,
        )
    else:
        raise ValueError(f"Unknown provider: {provider}")

    run_id = (
        log_answer(log_database, question, years, result)
        if log_database is not None
        else None
    )
    return result, run_id
