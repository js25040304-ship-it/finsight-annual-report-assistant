"""Streamlit interface for the FinSight annual-report research assistant."""

from __future__ import annotations

import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import streamlit as st


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if sys.path[0] != str(PROJECT_ROOT):
    sys.path.insert(0, str(PROJECT_ROOT))

from src.rag import (
    ComparisonMetric,
    InvalidModelResponse,
    ProviderError,
    QualitativeComparisonRow,
    RAGAnswer,
    answer_question,
)
from src.intents import (
    GUIDED_AREAS,
    INVESTMENT_TOPICS,
    needs_investment_clarification,
    topic_question,
    topic_retrieval_query,
)
from app.multimodal_ui import render_multimodal


INDEX_PATH = PROJECT_ROOT / "data/index/bm25_index.json"
DATABASE_PATH = PROJECT_ROOT / "data/processed/finsight.db"

SINGLE_YEAR_QUESTIONS = {
    "主要业务": "东方财富的主要业务有哪些？",
    "人工智能布局": "公司在人工智能方面有哪些业务布局？",
    "主要风险": "公司披露了哪些主要风险？",
}

COMPARISON_QUESTIONS = {
    "业务变化": "2025 年相比 2024 年，公司的主要业务发生了哪些变化？",
    "风险对照": "两年的风险因素有哪些共同点和变化？",
    "经营重点": "两年经营计划的重点有何变化？",
}


def load_styles() -> None:
    style_path = Path(__file__).with_name("style.css")
    st.markdown(f"<style>{style_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def save_feedback(run_id: str, helpful: bool) -> None:
    """Save one feedback choice per answer, replacing an earlier choice."""
    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS qa_feedback (
                run_id TEXT PRIMARY KEY,
                helpful INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            INSERT INTO qa_feedback (run_id, helpful, created_at)
            VALUES (?, ?, ?)
            ON CONFLICT(run_id) DO UPDATE SET
                helpful = excluded.helpful,
                created_at = excluded.created_at
            """,
            (
                run_id,
                int(helpful),
                datetime.now(timezone.utc).isoformat(),
            ),
        )


def render_sidebar() -> str:
    with st.sidebar:
        st.markdown(
            """
            <div class="sidebar-brand">
                <div class="brand-mark">F</div>
                <div>
                    <div class="brand-name">FinSight</div>
                    <div class="brand-caption">年度报告研读工具</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<p class="sidebar-label">研究范围</p>', unsafe_allow_html=True)
        st.markdown(
            """
            <div class="company-card">
                <div class="company-name">东方财富</div>
                <div class="company-code">300059 · 深交所</div>
                <div class="report-line"><span class="status-dot"></span>2025 年年度报告</div>
                <div class="report-line"><span class="status-dot"></span>2024 年年度报告</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<p class="sidebar-label">使用方式</p>', unsafe_allow_html=True)
        entry_mode = st.radio(
            "选择使用方式",
            ["快速研读", "自由提问", "多模态研读"],
            label_visibility="collapsed",
        )
        st.markdown(
            """
            <div class="creator-credit">
                <span>项目制作</span>
                <strong>胡莺心</strong>
            </div>
            """,
            unsafe_allow_html=True,
        )
    return entry_mode


def render_quick_research() -> tuple[
    list[int],
    tuple[str, str | None, bool] | None,
]:
    request: tuple[str, str | None, bool] | None = None
    years = [2024, 2025]
    with st.container(border=True):
        st.markdown(
            '<div class="section-kicker">快速研读</div>',
            unsafe_allow_html=True,
        )
        st.subheader("选择研读主题与分析角度")
        topic_column, angle_column = st.columns(2)
        with topic_column:
            area_key = st.selectbox(
                "研读主题",
                list(GUIDED_AREAS),
                format_func=lambda key: GUIDED_AREAS[key]["label"],
                key="main_guided_area",
            )
        area = GUIDED_AREAS[area_key]
        topics = area["topics"]
        with angle_column:
            selected_topic = st.selectbox(
                "分析角度",
                list(topics),
                format_func=lambda key: topics[key]["label"],
                key=f"main_topic_{area_key}",
            )
        st.caption(
            f"{topics[selected_topic]['description']}　·　"
            "按固定口径对照 2024 年与 2025 年。"
        )
        if st.button(
            "查看这项分析",
            type="primary",
            width="stretch",
            key="main_quick_submit",
        ):
            comparison_table = topics[selected_topic].get(
                "comparison_table",
                area.get("comparison_table", False),
            )
            request = (
                topic_question(selected_topic, area_key),
                topic_retrieval_query(selected_topic, area_key),
                bool(comparison_table),
            )
    return years, request


def render_free_question() -> tuple[
    list[int],
    tuple[str, str | None, bool] | None,
]:
    request: tuple[str, str | None, bool] | None = None
    with st.container(border=True):
        st.markdown(
            '<div class="section-kicker">自由提问</div>',
            unsafe_allow_html=True,
        )
        st.subheader("输入你想从年报中了解的问题")
        mode_column, year_column = st.columns([1.2, 1])
        with mode_column:
            mode = st.radio(
                "分析方式",
                ["单年研读", "跨年对照"],
                horizontal=True,
                key="main_analysis_mode",
            )
        with year_column:
            if mode == "单年研读":
                year = st.radio(
                    "报告年度",
                    [2025, 2024],
                    horizontal=True,
                    format_func=lambda value: f"{value} 年",
                    key="main_report_year",
                )
                years = [year]
            else:
                years = [2024, 2025]
                st.markdown(
                    """
                    <div class="year-summary">
                        <span>报告范围</span>
                        <strong>2024 年 · 2025 年</strong>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        questions = (
            SINGLE_YEAR_QUESTIONS
            if mode == "单年研读"
            else COMPARISON_QUESTIONS
        )
        selected_example = st.selectbox(
            "常用问题",
            ["自行输入", *questions.keys()],
            key="main_common_question",
        )
        default_question = (
            ""
            if selected_example == "自行输入"
            else questions[selected_example]
        )
        with st.form("main_research_question", clear_on_submit=False):
            question = st.text_area(
                "问题",
                value=default_question,
                placeholder="输入你想从年报中了解的问题",
                height=120,
                label_visibility="collapsed",
            )
            submitted = st.form_submit_button(
                "查阅年报",
                type="primary",
                width="stretch",
            )
        if submitted:
            clean_question = question.strip()
            if not clean_question:
                st.warning("请先输入一个与年报有关的问题。")
            elif needs_investment_clarification(clean_question):
                st.session_state.pending_investment_question = clean_question
            else:
                st.session_state.pop("pending_investment_question", None)
                request = (clean_question, None, False)

        clarified_request = render_investment_clarification()
        if clarified_request:
            clarified_question, clarified_query = clarified_request
            request = (clarified_question, clarified_query, False)
            years = [2024, 2025]
    return years, request


def render_header() -> None:
    st.markdown(
        """
        <div class="page-header">
            <div class="eyebrow">ANNUAL REPORT RESEARCH</div>
            <h1>东方财富年度报告研读与分析</h1>
            <p>基于东方财富 2024—2025 年年度报告，提供跨年对照、结构化分析与可核验的原文依据。</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_investment_clarification() -> tuple[str, str] | None:
    if "pending_investment_question" not in st.session_state:
        return None
    st.markdown(
        """
        <div class="clarification-box">
            <div class="clarification-title">“投资”在年报中包含多个部分</div>
            <p>为避免系统替你猜测，请选择这次想看的方向。</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    selected_topic = st.radio(
        "投资方向",
        list(INVESTMENT_TOPICS),
        format_func=lambda key: INVESTMENT_TOPICS[key]["label"],
        key="clarification_topic",
    )
    st.caption(INVESTMENT_TOPICS[selected_topic]["description"])
    if st.button("按这个方向分析", type="primary", width="stretch"):
        st.session_state.pop("pending_investment_question", None)
        return (
            topic_question(selected_topic),
            topic_retrieval_query(selected_topic),
        )
    return None


def render_citations(result: RAGAnswer) -> None:
    st.markdown('<div class="section-kicker evidence-heading">原文依据</div>', unsafe_allow_html=True)
    st.subheader(f"本次使用 {len(result.citations)} 处报告原文")

    for index, citation in enumerate(result.citations, start=1):
        page_label = (
            f"报告第 {citation.report_page} 页"
            if citation.report_page > 0
            else f"PDF 第 {citation.pdf_page} 页"
        )
        with st.expander(
            f"{index:02d}　{citation.year} 年年度报告 · {page_label}",
            expanded=index == 1,
        ):
            st.markdown(f"> {citation.quote}")
            st.caption(
                f"原始文件：{citation.source_file}　·　PDF 第 {citation.pdf_page} 页"
            )


def format_metric_value(value: float, unit: str) -> str:
    normalized_unit = unit.lower().strip()
    if normalized_unit in {"元", "人民币元", "cny", "rmb"}:
        if abs(value) >= 100_000_000:
            return f"{value / 100_000_000:,.2f} 亿元"
        if abs(value) >= 10_000:
            return f"{value / 10_000:,.2f} 万元"
        return f"{value:,.2f} 元"
    if normalized_unit in {"%", "％", "百分比"}:
        return f"{value:,.2f}%"
    return f"{value:,.2f} {unit}".strip()


def format_change(metric: ComparisonMetric) -> str:
    difference = metric.value_2025 - metric.value_2024
    if metric.value_2024 == 0:
        return "新增" if difference > 0 else "—"
    change = difference / abs(metric.value_2024) * 100
    arrow = "↑" if change > 0 else "↓" if change < 0 else "→"
    return f"{arrow} {abs(change):.1f}%"


def render_comparison(comparisons: list[ComparisonMetric]) -> None:
    if not comparisons:
        return

    st.markdown('<div class="section-kicker comparison-heading">关键数据对比</div>', unsafe_allow_html=True)
    st.subheader("先看变化，再回到原文核验")
    rows = [
        {
            "指标": item.metric,
            "2024 年": format_metric_value(item.value_2024, item.unit),
            "2025 年": format_metric_value(item.value_2025, item.unit),
            "同比变化": format_change(item),
        }
        for item in comparisons
    ]
    st.dataframe(
        rows,
        hide_index=True,
        width="stretch",
        column_config={
            "指标": st.column_config.TextColumn(width="large"),
            "2024 年": st.column_config.TextColumn(width="medium"),
            "2025 年": st.column_config.TextColumn(width="medium"),
            "同比变化": st.column_config.TextColumn(width="small"),
        },
    )

    money_units = {"元", "人民币元", "cny", "rmb"}
    money_metrics = [
        item for item in comparisons if item.unit.lower().strip() in money_units
    ][:6]
    if len(money_metrics) >= 2:
        chart_data = pd.DataFrame(
            {
                "指标": [item.metric for item in money_metrics],
                "2024 年": [item.value_2024 / 100_000_000 for item in money_metrics],
                "2025 年": [item.value_2025 / 100_000_000 for item in money_metrics],
            }
        ).set_index("指标")
        st.caption("金额对比（亿元）")
        st.bar_chart(
            chart_data,
            color=["#173f4f", "#8ba89d"],
            horizontal=True,
        )


def render_qualitative_comparison(
    rows: list[QualitativeComparisonRow],
) -> None:
    if not rows:
        return
    st.markdown(
        '<div class="section-kicker comparison-heading">年度业务对比</div>',
        unsafe_allow_html=True,
    )
    st.subheader("同一维度看两年变化")
    st.dataframe(
        [
            {
                "对比维度": row.dimension,
                "2024 年": row.year_2024,
                "2025 年": row.year_2025,
                "变化判断": row.change,
            }
            for row in rows
        ],
        hide_index=True,
        width="stretch",
        row_height=76,
        column_config={
            "对比维度": st.column_config.TextColumn(width="small"),
            "2024 年": st.column_config.TextColumn(width="large"),
            "2025 年": st.column_config.TextColumn(width="large"),
            "变化判断": st.column_config.TextColumn(width="medium"),
        },
    )


def render_result(result: RAGAnswer, run_id: str | None, years: list[int]) -> None:
    st.divider()
    st.markdown('<div class="section-kicker">研读结论</div>', unsafe_allow_html=True)

    if result.status == "insufficient_evidence":
        st.subheader("当前资料不足以形成结论")
        st.info(result.answer)
    else:
        st.subheader("基于年报原文的回答")
        with st.container(border=True):
            st.markdown(result.answer)

    render_qualitative_comparison(result.comparison_rows or [])
    render_comparison(result.comparisons or [])

    if result.citations:
        render_citations(result)

    if run_id:
        st.markdown('<div class="feedback-label">这项回答对你有帮助吗？</div>', unsafe_allow_html=True)
        feedback_columns = st.columns([1, 1, 5])
        with feedback_columns[0]:
            if st.button("有帮助", key=f"helpful-{run_id}", width="stretch"):
                save_feedback(run_id, True)
                st.session_state.feedback_saved = run_id
                st.session_state.feedback_value = True
        with feedback_columns[1]:
            if st.button("需改进", key=f"unhelpful-{run_id}", width="stretch"):
                save_feedback(run_id, False)
                st.session_state.feedback_saved = run_id
                st.session_state.feedback_value = False
        if st.session_state.get("feedback_saved") == run_id:
            message = "已记录，谢谢。" if st.session_state.feedback_value else "已记录，我们会用于后续改进。"
            st.caption(message)

    with st.expander("运行信息"):
        st.caption(
            f"分析年度：{'、'.join(map(str, years))}　·　"
            f"证据覆盖度：{result.coverage:.0%}　·　"
            f"模型：{result.model}"
        )
        if run_id:
            st.caption(f"记录编号：{run_id}")


def run_research(
    question: str,
    years: list[int],
    retrieval_query: str | None = None,
    require_comparison_table: bool = False,
) -> None:
    with st.spinner("正在检索年报并整理原文依据…"):
        try:
            result, run_id = answer_question(
                index_path=INDEX_PATH,
                question=question,
                years=years,
                provider="deepseek",
                log_database=DATABASE_PATH,
                retrieval_query=retrieval_query,
                require_comparison_table=require_comparison_table,
            )
        except (ProviderError, InvalidModelResponse, ValueError) as error:
            st.error("本次查询没有完成。请稍后重试，或检查模型配置。")
            with st.expander("查看错误信息"):
                st.code(str(error))
        else:
            st.session_state.last_result = result
            st.session_state.last_run_id = run_id
            st.session_state.last_years = years
            st.session_state.feedback_saved = None


def main() -> None:
    st.set_page_config(
        page_title="FinSight · 东方财富年度报告研读与分析",
        page_icon="📄",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    load_styles()

    render_header()
    entry_mode = render_sidebar()
    if entry_mode == "多模态研读":
        render_multimodal()
        return
    if entry_mode == "快速研读":
        years, request = render_quick_research()
    else:
        years, request = render_free_question()

    if request:
        question, retrieval_query, require_comparison_table = request
        run_research(
            question,
            years,
            retrieval_query,
            require_comparison_table,
        )

    if "last_result" in st.session_state:
        render_result(
            st.session_state.last_result,
            st.session_state.get("last_run_id"),
            st.session_state.get("last_years", years),
        )
    else:
        st.markdown(
            """
            <div class="empty-state">
                <div class="empty-state-index">RESEARCH DESK</div>
                <div class="empty-state-title">从上方开始研读</div>
                <p>分析结论、年度对比表、图形和年报原文将在下方展示。</p>
            </div>
            """,
            unsafe_allow_html=True,
        )


if __name__ == "__main__":
    main()
