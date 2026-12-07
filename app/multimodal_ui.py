"""Streamlit research desk for structured tables and original-page vision."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from src.multimodal import (
    MAX_PAGES, REPORT_URLS, TABLE_PATH, TEXT_PATH, REPORTS,
    analyze_pages, load_corpus, render_page, retrieve_pages, source_id, table_index,
)
from src.rag import DeepSeekError
from src.retrieval import load_index


@st.cache_resource
def get_multimodal_indexes():
    corpus = load_corpus()
    return corpus, load_index(TEXT_PATH), table_index(corpus)


@st.cache_data(show_spinner=False, max_entries=20)
def page_image(year: int, page: int) -> bytes:
    return render_page(year, page)


def page_key(page: dict) -> str:
    return source_id(page["year"], page["page"])


def render_multimodal() -> None:
    st.markdown('<div class="section-kicker">多模态研读</div>', unsafe_allow_html=True)
    st.subheader("从文字、表格到原始报告页面")
    st.caption("财务表格保留单元格结构；视觉分析直接读取报告原始页面，不将模型识别结果当成已核验数据。")
    if not TABLE_PATH.exists() or not all(path.exists() for path in REPORTS.values()):
        st.warning("多模态资料尚未准备完成。请准备两份年报并运行 python -m src.multimodal。")
        return
    corpus, text_idx, table_idx = get_multimodal_indexes()
    table_count = len(corpus["tables"])
    st.caption(f"资料库：{len(corpus['pages'])} 个原文页 · {table_count} 个检测到的表格"
               f" · {len(corpus.get('visual_descriptions', []))} 个图片描述")

    mode = st.radio("查找方式", ["智能检索", "财务表格检索", "图表图片检索", "图表图片研读"], horizontal=True)
    question = st.text_area(
        "研读问题", placeholder="例如：比较两年营业总收入和归母净利润；解释这张表的列与单位",
        height=95, key="multimodal_question",
    )
    if mode == "图表图片研读":
        year = st.selectbox("年报年度", [2025, 2024], key="mm_manual_year")
        available = [p for p in corpus["pages"] if p["year"] == year]
        visuals = [p["page"] for p in available if p["images"]]
        if visuals:
            st.caption("包含较大嵌入图片的候选 PDF 页：" + "、".join(map(str, visuals))
                       + "（不等同于已确认的财务趋势图）")
        st.caption("可选择任何原文页，包括矢量绘制的图表；无需依赖图片检测。")
        chosen = st.multiselect("PDF 原文页（最多四页）", [p["page"] for p in available],
                                max_selections=MAX_PAGES, key=f"mm_manual_pages_{year}")
        candidates = [{"year": year, "page": p, "sources": ["指定页面"]} for p in chosen]
    else:
        years_option = st.radio("报告范围", ["跨年对照", "2025 年", "2024 年"], horizontal=True)
        years = [2024, 2025] if years_option == "跨年对照" else [int(years_option[:4])]
        if st.button("查找原文证据", type="primary", disabled=not question.strip(), key="mm_search"):
            search_mode = {"财务表格检索": "table", "图表图片检索": "visual"}.get(mode, "mixed")
            candidates = retrieve_pages(question, years, corpus, text_idx, table_idx, mode=search_mode)
            st.session_state.mm_candidates = {"question": question, "years": years, "mode": mode, "pages": candidates}
            st.session_state.pop("mm_result", None)
        search_state = st.session_state.get("mm_candidates", {})
        candidates = (search_state.get("pages", []) if search_state.get("question") == question
                      and search_state.get("mode") == mode and search_state.get("years") == years else [])
    if not candidates:
        st.info("先检索问题或指定原始报告页，再选择需要视觉分析的证据。")
        return

    st.markdown("#### 选取原文页面")
    page_by_key = {page_key(p): p for p in candidates}
    default = []
    for p in candidates:
        if not any(page_by_key[k]["year"] == p["year"] for k in default) or mode == "图表图片研读":
            default.append(page_key(p))
    def label(key: str) -> str:
        p = page_by_key[key]
        return f"{p['year']} 年 · PDF 第 {p['page']} 页 · {' / '.join(p['sources'])}"
    selected_keys = st.multiselect("送入视觉模型的页面", list(page_by_key), default=default[:MAX_PAGES],
                                  max_selections=MAX_PAGES, format_func=label)
    selected = [page_by_key[k] for k in selected_keys]
    if not selected:
        return
    st.caption("查询与表格浏览在本地完成。点击视觉分析才会调用 DeepSeek API，并发送所选公开年报页。")
    if st.button("分析已选原文页", type="primary", disabled=not question.strip(), key="mm_analyze"):
        with st.spinner("正在读取原文图片与表格数据…"):
            try:
                result = analyze_pages(question, selected, corpus)
            except (DeepSeekError, ValueError, OSError) as error:
                st.error(str(error))
                st.session_state.pop("mm_result", None)
            else:
                st.session_state.mm_result = {"question": question, "keys": selected_keys, "result": result}
    state = st.session_state.get("mm_result", {})
    if state.get("question") == question and state.get("keys") == selected_keys:
        result = state["result"]
        st.markdown("#### 原文视觉解读")
        st.write(result["summary"])
        st.caption("模型解读供研读参考，精确数字请使用下方校验结果和原文。")
        if result["facts"]:
            st.markdown("#### 数值与口径核验")
            st.dataframe([{
                "指标": f["metric"], "数值": f["value"], "期间": f["period"],
                "单位": f["unit"], "核验状态": f["validation"],
                "原文": f["source_id"], "表格": f["table_id"],
            } for f in result["facts"]], hide_index=True, width="stretch")
        st.caption(f"视觉模型：{result['model']} · 引用：{', '.join(result['citations']) or '无'}")

    st.markdown("#### 原始报告与结构化表格")
    for p in selected:
        year, page = p["year"], p["page"]
        matching = [t for t in corpus["tables"] if t["year"] == year and t["page"] == page]
        with st.expander(f"{year} 年 · PDF 第 {page} 页 · {len(matching)} 个表格", expanded=True):
            tab_names = ["结构化表格", "原文图像"] if matching else ["原文图像"]
            tabs = st.tabs(tab_names)
            if matching:
                with tabs[0]:
                    for table in matching:
                        st.markdown(f"**表格 {table['id']}**")
                        if table["context"]:
                            st.caption(table["context"])
                        df = pd.DataFrame(table["rows"])
                        df.columns = [f"列 {i+1}" for i in range(len(df.columns))]
                        df.index = range(1, len(df)+1)
                        df.index.name = "行"
                        st.dataframe(df.fillna(""), width="stretch")
                    st.caption("原始单元格网格；空值代表 PDF 空白或合并单元格，不自动补齐。跨页表头及单位仍需原文核查。")
            with tabs[-1]:
                for description in corpus.get("visual_descriptions", []):
                    if description["year"] == year and description["page"] == page:
                        st.caption("视觉检索摘要（仅用于定位原图）：" + description["description"])
                st.image(page_image(year, page), caption=f"{year} 年报原始页面", width="stretch")
                st.markdown(f"[打开完整年报 PDF]({REPORT_URLS[year]}#page={page})")
