import json
import sqlite3
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from src.rag import (
    DeepSeekError,
    Evidence,
    GeminiError,
    InvalidModelResponse,
    REFUSAL_TEXT,
    answer_question,
    build_evidence,
    call_deepseek,
    call_gemini,
    format_prompt,
    extract_evidence_comparisons,
    load_cached_response,
    make_answer_cache_key,
    normalize_question,
    parse_answer_comparisons,
    parse_comparisons,
    parse_qualitative_comparisons,
    save_cached_response,
    structured_risk_coverage,
    validate_model_response,
)
from src.retrieval import build_index, save_index


def make_chunk(chunk_id: str, year: int, text: str) -> dict:
    return {
        "chunk_id": chunk_id,
        "company": "东方财富信息股份有限公司",
        "stock_code": "300059",
        "report_year": year,
        "document_title": f"东方财富 {year} 年年度报告全文",
        "source_file": f"eastmoney_{year}_annual_report.pdf",
        "pdf_page": 9,
        "report_page": 9,
        "section": "第三节 管理层讨论与分析",
        "subsection": "主要业务",
        "chunk_index": 1,
        "text": text,
        "char_count": len(text),
    }


class PromptAndCitationTests(TestCase):
    def setUp(self) -> None:
        self.evidence = [
            Evidence(
                evidence_id="E2025-1",
                score=10.0,
                chunk_id="chunk-1",
                year=2025,
                pdf_page=9,
                report_page=9,
                section="第三节 管理层讨论与分析",
                subsection="主要业务",
                text="公司主要业务包括证券业务和基金销售业务。",
            )
        ]

    def test_prompt_contains_year_and_evidence_identifier(self) -> None:
        prompt = format_prompt("主要业务有哪些？", [2025], self.evidence)
        self.assertIn("2025", prompt)
        self.assertIn("E2025-1", prompt)
        self.assertIn("公司主要业务包括证券业务", prompt)

    def test_valid_citation_uses_source_metadata(self) -> None:
        status, answer, citations = validate_model_response(
            {
                "status": "answered",
                "answer": "公司开展证券和基金销售业务。",
                "citations": [
                    {
                        "evidence_id": "E2025-1",
                    }
                ],
            },
            self.evidence,
            source_files={2025: "eastmoney_2025_annual_report.pdf"},
        )
        self.assertEqual(status, "answered")
        self.assertEqual(answer, "公司开展证券和基金销售业务。")
        self.assertEqual(citations[0].pdf_page, 9)

    def test_unknown_evidence_identifier_is_rejected(self) -> None:
        with self.assertRaises(InvalidModelResponse):
            validate_model_response(
                {
                    "status": "answered",
                    "answer": "无效回答",
                    "citations": [{"evidence_id": "E2099-9"}],
                },
                self.evidence,
                source_files={2025: "eastmoney_2025_annual_report.pdf"},
            )

    def test_displayed_quote_is_generated_from_source(self) -> None:
        _, _, citations = validate_model_response(
            {
                "status": "answered",
                "answer": "回答",
                "citations": [{"evidence_id": "E2025-1"}],
            },
            self.evidence,
            source_files={2025: "eastmoney_2025_annual_report.pdf"},
        )
        self.assertEqual(citations[0].quote, self.evidence[0].text)

    def test_gemini_rest_response_is_parsed_without_sdk(self) -> None:
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self) -> bytes:
                model_output = {
                    "status": "answered",
                    "answer": "测试回答",
                    "citations": [],
                }
                response = {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "text": json.dumps(
                                            model_output,
                                            ensure_ascii=False,
                                        )
                                    }
                                ]
                            }
                        }
                    ]
                }
                return json.dumps(response, ensure_ascii=False).encode("utf-8")

        with patch("src.rag.urllib.request.urlopen", return_value=FakeResponse()):
            result = call_gemini(
                prompt="测试提示词",
                api_key="test-key",
                model="gemini-test",
            )
        self.assertEqual(result["answer"], "测试回答")

    def test_deepseek_rest_response_is_parsed_without_sdk(self) -> None:
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self) -> bytes:
                model_output = {
                    "status": "answered",
                    "answer": "DeepSeek 测试回答",
                    "citations": [],
                }
                response = {
                    "choices": [
                        {
                            "finish_reason": "stop",
                            "message": {
                                "content": json.dumps(
                                    model_output,
                                    ensure_ascii=False,
                                )
                            },
                        }
                    ]
                }
                return json.dumps(response, ensure_ascii=False).encode("utf-8")

        with patch("src.rag.urllib.request.urlopen", return_value=FakeResponse()):
            result = call_deepseek(
                prompt="测试提示词",
                api_key="test-key",
                model="deepseek-test",
            )
        self.assertEqual(result["answer"], "DeepSeek 测试回答")

    def test_invalid_model_name_is_rejected(self) -> None:
        with self.assertRaises(GeminiError):
            call_gemini(
                prompt="测试提示词",
                api_key="test-key",
                model="../invalid",
            )
        with self.assertRaises(DeepSeekError):
            call_deepseek(
                prompt="测试提示词",
                api_key="test-key",
                model="../invalid",
            )

    def test_valid_cross_year_comparisons_are_parsed(self) -> None:
        comparisons = parse_comparisons(
            {
                "comparisons": [
                    {
                        "metric": "投资收益合计",
                        "value_2024": 3165938058.90,
                        "value_2025": 2650258271.95,
                        "unit": "元",
                    }
                ]
            }
        )
        self.assertEqual(len(comparisons), 1)
        self.assertEqual(comparisons[0].metric, "投资收益合计")
        self.assertEqual(comparisons[0].value_2025, 2650258271.95)

    def test_invalid_cross_year_comparisons_are_ignored(self) -> None:
        comparisons = parse_comparisons(
            {
                "comparisons": [
                    {
                        "metric": "估算值",
                        "value_2024": "不允许字符串",
                        "value_2025": 1,
                        "unit": "元",
                    }
                ]
            }
        )
        self.assertFalse(comparisons)

    def test_qualitative_comparison_rows_are_parsed(self) -> None:
        rows = parse_qualitative_comparisons(
            {
                "comparison_rows": [
                    {
                        "dimension": "业务构成",
                        "year_2024": "证券、基金销售、金融数据",
                        "year_2025": "证券、基金销售、金融数据",
                        "change": "未见实质变化",
                    }
                ]
            }
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].dimension, "业务构成")

    def test_cross_year_values_can_be_extracted_from_answer(self) -> None:
        comparisons = parse_answer_comparisons(
            "2024年投资收益合计为3,165,938,058.90元，"
            "2025年合计为2,650,258,271.95元，同比下降。"
        )
        self.assertEqual(len(comparisons), 1)
        self.assertEqual(comparisons[0].metric, "投资收益合计")
        self.assertEqual(comparisons[0].value_2024, 3165938058.90)

    def test_question_normalization_ignores_terminal_punctuation(self) -> None:
        self.assertEqual(
            normalize_question("  两年的投资有什么区别？ "),
            normalize_question("两年的投资有什么区别"),
        )
        self.assertEqual(
            normalize_question("两年的投资有何差异"),
            normalize_question("两年的投资有什么区别"),
        )

    def test_cross_year_table_is_parsed_from_evidence(self) -> None:
        evidence = [
            Evidence(
                evidence_id="E2025-1",
                score=10.0,
                chunk_id="investment-2025",
                year=2025,
                pdf_page=142,
                report_page=142,
                section="财务报告",
                subsection="投资收益",
                text=(
                    "64、投资收益\n单位：元项目本期发生额上期发生额"
                    "处置交易性金融资产取得的投资收益 "
                    "1,457,976,482.86 517,867,431.27"
                    "合计 2,650,258,271.95 3,165,938,058.90"
                ),
            )
        ]
        comparisons = extract_evidence_comparisons(evidence)
        self.assertEqual(comparisons[0].metric, "合计")
        self.assertEqual(comparisons[0].value_2024, 3165938058.90)
        self.assertEqual(comparisons[0].value_2025, 2650258271.95)

    def test_cash_flow_comparisons_are_scoped_to_cash_flow(self) -> None:
        evidence = [
            Evidence(
                evidence_id="E2025-1",
                score=10.0,
                chunk_id="cash-flow-2025",
                year=2025,
                pdf_page=17,
                report_page=17,
                section="管理层讨论与分析",
                subsection="现金流",
                text=(
                    "投资活动现金流入小计 48,848,485,101.51 35,898,150,223.10 "
                    "投资活动现金流出小计 45,851,821,253.83 42,290,382,500.89 "
                    "投资活动产生的现金流量净额 "
                    "2,996,663,847.68 -6,392,232,277.79"
                ),
            )
        ]
        comparisons = extract_evidence_comparisons(
            evidence,
            focus="投资活动产生的现金流量",
        )
        self.assertEqual(len(comparisons), 3)
        self.assertEqual(
            comparisons[0].metric,
            "投资活动产生的现金流量净额",
        )

    def test_long_term_equity_comparisons_exclude_trading_items(self) -> None:
        evidence = [
            Evidence(
                evidence_id="E2025-1",
                score=10.0,
                chunk_id="parent-investment-2025",
                year=2025,
                pdf_page=180,
                report_page=180,
                section="财务报告",
                subsection="投资收益",
                text=(
                    "单位：元项目本期发生额上期发生额"
                    "成本法核算的长期股权投资收益 "
                    "1,622,385,598.82 1,511,750,000.00"
                    "权益法核算的长期股权投资收益 "
                    "1,181,938.21 7,069,548.03"
                    "交易性金融资产在持有期间的投资收益 "
                    "98,635.25 0.00"
                    "合计 1,710,235,989.25 1,554,167,965.76"
                ),
            )
        ]
        comparisons = extract_evidence_comparisons(
            evidence,
            focus="长期股权投资",
        )
        self.assertEqual(len(comparisons), 3)
        self.assertFalse(
            any("交易性金融资产" in item.metric for item in comparisons)
        )

    def test_core_financial_metrics_are_read_from_summary_table(self) -> None:
        evidence = [
            Evidence(
                evidence_id="E2025-1",
                score=10.0,
                chunk_id="summary-2025",
                year=2025,
                pdf_page=7,
                report_page=7,
                section="公司简介和主要财务指标",
                subsection="主要会计数据和财务指标",
                text=(
                    "五、主要会计数据和财务指标\n"
                    "2025年 2024年本年比上年增减"
                    "营业总收入（元） 16,067,741,039.51 11,604,343,090.16 38.46%"
                    "归属于上市公司股东的净利润（元） "
                    "12,084,594,947.22 9,610,120,743.64 25.75%"
                    "归属于上市公司股东的扣除非经常性损益的净利润（元） "
                    "11,653,886,754.89 9,253,228,906.81 25.94%"
                ),
            )
        ]
        comparisons = extract_evidence_comparisons(
            evidence,
            focus="主要会计数据 营业总收入 净利润 扣除非经常性损益",
        )
        self.assertEqual(len(comparisons), 3)
        self.assertEqual(comparisons[0].metric, "营业总收入")
        self.assertEqual(comparisons[0].value_2024, 11604343090.16)

    def test_research_metrics_are_read_from_research_table(self) -> None:
        evidence = [
            Evidence(
                evidence_id="E2025-1",
                score=10.0,
                chunk_id="research-2025",
                year=2025,
                pdf_page=16,
                report_page=16,
                section="管理层讨论与分析",
                subsection="4、研发投入",
                text=(
                    "公司研发人员情况2025年 2024年变动比例"
                    "研发人员数量（人） 1,973 1,868 5.62%"
                    "研发人员数量占比 30.81% 33.60% -2.79%"
                    "研发人员学历本科及以下 1,499 1,416 5.86%"
                    "硕士 469 449 4.45%博士 5 3 66.67%"
                    "研发人员年龄构成30岁以下 842 847 -0.59%"
                    "30~40岁 959 906 5.85%40岁以上 172 115 49.57%"
                    "研发投入金额（元） 1,066,549,339.24 1,142,623,276.82"
                    "研发投入占营业总收入比例 6.64% 9.85%"
                ),
            )
        ]
        comparisons = extract_evidence_comparisons(
            evidence,
            focus="研发人员学历 年龄构成 本科 硕士 博士",
        )
        self.assertEqual(len(comparisons), 6)
        self.assertEqual(comparisons[1].metric, "硕士")
        self.assertEqual(comparisons[1].value_2025, 469)

    def test_normalized_question_response_can_be_cached(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "cache.db"
            cache_key = make_answer_cache_key(
                question=normalize_question("两年的投资有什么区别？"),
                years=[2024, 2025],
                provider="deepseek",
                model="deepseek-test",
                top_k=5,
                evidence=self.evidence,
            )
            raw = {
                "status": "answered",
                "answer": "稳定回答",
                "citations": [{"evidence_id": "E2025-1"}],
                "comparisons": [],
            }
            save_cached_response(database, cache_key, raw)
            self.assertEqual(load_cached_response(database, cache_key), raw)


class AnswerFlowTests(TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.directory = Path(self.temporary_directory.name)
        chunks = [
            make_chunk(
                "business-2025",
                2025,
                "公司主要业务包括证券业务、基金销售业务和金融数据服务业务。",
            )
        ]
        self.index_path = self.directory / "index.json"
        save_index(build_index(chunks), self.index_path)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_preview_mode_returns_traceable_evidence_and_logs_run(self) -> None:
        database = self.directory / "runs.db"
        result, run_id = answer_question(
            index_path=self.index_path,
            question="基金销售业务",
            years=[2025],
            provider="preview",
            log_database=database,
        )
        self.assertEqual(result.status, "preview")
        self.assertEqual(result.citations[0].pdf_page, 9)
        self.assertIsNotNone(run_id)
        with sqlite3.connect(database) as connection:
            stored = connection.execute(
                "SELECT status, citations_json FROM qa_runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
        self.assertEqual(stored[0], "preview")
        self.assertTrue(json.loads(stored[1]))

    def test_irrelevant_question_is_refused_before_model_call(self) -> None:
        result, _ = answer_question(
            index_path=self.index_path,
            question="董事长最喜欢什么颜色？",
            years=[2025],
            provider="preview",
        )
        self.assertEqual(result.status, "insufficient_evidence")
        self.assertEqual(result.answer, REFUSAL_TEXT)
        self.assertFalse(result.citations)

    def test_risk_questions_exclude_bond_section_noise(self) -> None:
        chunks = [
            {
                **make_chunk(
                    "management-risk",
                    2025,
                    "行业及业务受资本市场景气度波动影响的风险。"
                    "市场活跃度下降可能影响公司盈利能力。" * 6,
                ),
                "subsection": "1、行业及业务受资本市场景气度波动影响的风险",
            },
            {
                **make_chunk(
                    "bond-risk",
                    2025,
                    "公司债券不存在终止上市交易风险。" * 5,
                ),
                "section": "第七节 债券相关情况",
                "subsection": "公司债券风险",
            },
        ]
        index = build_index(chunks)
        evidence = build_evidence(index, "公司的主要经营风险有哪些？", [2025])
        self.assertTrue(evidence)
        self.assertTrue(
            all("管理层讨论与分析" in item.section for item in evidence)
        )

    def test_broad_risk_questions_use_dedicated_report_section(self) -> None:
        chunks = []
        for year in (2024, 2025):
            chunks.append(
                {
                    **make_chunk(
                        f"management-risk-{year}",
                        year,
                        "资本市场景气度下降可能影响公司盈利能力。"
                        "应对措施包括完善财富管理生态和加强研发创新。" * 5,
                    ),
                    "subsection": "1、行业及业务受资本市场景气度波动影响的风险",
                }
            )
        index_path = self.directory / "risk-index.json"
        save_index(build_index(chunks), index_path)

        single_result, _ = answer_question(
            index_path=index_path,
            question="公司披露了哪些主要风险？",
            years=[2025],
            provider="preview",
        )
        comparison_result, _ = answer_question(
            index_path=index_path,
            question="两年的风险因素有哪些共同点和变化？",
            years=[2024, 2025],
            provider="preview",
        )

        self.assertEqual(single_result.status, "preview")
        self.assertEqual(single_result.coverage, 1.0)
        self.assertEqual(comparison_result.status, "preview")
        self.assertEqual(comparison_result.coverage, 1.0)
        self.assertEqual(
            {item.year for item in comparison_result.evidence},
            {2024, 2025},
        )

    def test_unknown_risk_is_not_accepted_only_because_risk_sections_exist(self) -> None:
        evidence = [
            Evidence(
                evidence_id="E2025-1",
                score=0.0,
                chunk_id="risk-2025",
                year=2025,
                pdf_page=23,
                report_page=23,
                section="第三节 管理层讨论与分析",
                subsection="1、行业竞争进一步加剧的风险",
                text="行业竞争可能加剧，公司将持续加强研发创新。" * 8,
            )
        ]
        self.assertEqual(
            structured_risk_coverage("公司是否存在火星殖民风险？", evidence, [2025]),
            0.0,
        )
