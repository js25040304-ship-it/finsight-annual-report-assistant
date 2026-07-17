from unittest import TestCase

from src.evaluate_retrieval import parse_years
from src.retrieval import build_index, expand_query, search, search_by_year, tokenize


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


class TokenizationTests(TestCase):
    def test_chinese_bigrams_and_ascii_terms_are_retained(self) -> None:
        tokens = tokenize("人工智能 AI 2025")
        self.assertIn("人工", tokens)
        self.assertIn("智能", tokens)
        self.assertIn("ai", tokens)
        self.assertIn("2025", tokens)

    def test_domain_query_is_expanded(self) -> None:
        expanded = expand_query("公司如何应用人工智能技术？")
        self.assertIn("大模型", expanded)
        self.assertIn("妙想", expanded)

    def test_single_and_comparison_years_are_parsed(self) -> None:
        self.assertEqual(parse_years("2025"), [2025])
        self.assertEqual(parse_years("2024-2025"), [2024, 2025])


class RetrievalTests(TestCase):
    def setUp(self) -> None:
        self.index = build_index(
            [
                make_chunk("2024-business", 2024, "公司主要开展证券经纪业务。"),
                make_chunk("2025-ai", 2025, "妙想金融大模型应用于智能投研场景。"),
                make_chunk("2025-fund", 2025, "天天基金为用户提供基金销售服务。"),
            ]
        )

    def test_relevant_document_is_ranked_first(self) -> None:
        results = search(self.index, "人工智能如何应用？", years={2025}, top_k=2)
        self.assertEqual(results[0].chunk["chunk_id"], "2025-ai")

    def test_document_frequency_counts_documents_not_term_repetitions(self) -> None:
        index = build_index(
            [make_chunk("repeated", 2025, "人工智能人工智能人工智能")]
        )
        self.assertEqual(index["document_frequency"]["人工"], 1)
        self.assertLessEqual(
            max(index["document_frequency"].values()),
            index["document_count"],
        )

    def test_year_filter_prevents_cross_year_mixing(self) -> None:
        results = search(self.index, "证券业务", years={2025}, top_k=5)
        self.assertTrue(all(result.chunk["report_year"] == 2025 for result in results))

    def test_compare_mode_returns_each_year_separately(self) -> None:
        grouped = search_by_year(self.index, "主要业务", [2024, 2025], top_k=2)
        self.assertEqual(set(grouped), {2024, 2025})
        self.assertTrue(
            all(result.chunk["report_year"] == 2024 for result in grouped[2024])
        )
        self.assertTrue(
            all(result.chunk["report_year"] == 2025 for result in grouped[2025])
        )
