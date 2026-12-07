import json
import os
from unittest import TestCase
from unittest.mock import patch

from src.multimodal import (
    analyze_pages, compact_grid, load_corpus, render_page, retrieve_pages,
    table_index, validate_facts,
)
from src.rag import DeepSeekError
from src.retrieval import build_index


class MultimodalTests(TestCase):
    def setUp(self):
        self.table = {
            "id": "T2025-7-1", "year": 2025, "page": 7,
            "context": "主要财务指标\n单位：元",
            "rows": [["项目", "2025年", "2024年"], ["营业总收入", "1,234.50", "900.00"]],
        }
        self.corpus = {"tables": [self.table], "pages": [{"year": 2025, "page": 7, "images": []}]}
        self.fact = {"source_id": "P2025-7", "table_id": self.table["id"], "row": 2,
                     "column": 2, "metric": "营业总收入", "period": "2025年",
                     "unit": "元", "value": "1234.50"}

    def test_grid_keeps_missing_cells_and_zero(self):
        self.assertEqual(compact_grid([["项目", "", "2025年"], ["收入", None, "0"]]),
                         [["项目", "2025年"], ["收入", "0"]])

    def test_table_retrieval_respects_year(self):
        idx = table_index(self.corpus)
        self.assertEqual(retrieve_pages("营业总收入", [2024], self.corpus, build_index([]), idx, mode="table"), [])
        self.assertEqual(retrieve_pages("营业总收入", [2025], self.corpus,
                                        build_index([]), idx, mode="table")[0]["page"], 7)

    def test_exact_value_period_unit_and_metric_are_checked(self):
        checked = validate_facts([self.fact], [self.table], {"P2025-7"})
        self.assertEqual(checked[0]["validation"], "单元格及期间、单位匹配")
        self.assertEqual(checked[0]["value"], "1,234.50")
        for changes in ({"value": "999"}, {"period": "2024年"}, {"unit": "万元"}, {"metric": "净利润"}):
            fact = {**self.fact, **changes}
            result = validate_facts([fact], [self.table], {"P2025-7"})
            self.assertNotEqual(result[0]["validation"], "单元格及期间、单位匹配")

    def test_visual_numbers_require_review_and_unselected_sources_discarded(self):
        visual = {**self.fact, "table_id": "", "row": "", "column": ""}
        self.assertEqual(validate_facts([visual], [], {"P2025-7"})[0]["validation"], "待原文核验")
        self.assertEqual(validate_facts([visual], [], {"P2024-7"}), [])

    def test_vision_request_has_real_image_and_validates_response(self):
        response = {"choices": [{"message": {"content": json.dumps({
            "summary": "收入变化", "citations": ["P2025-7"], "facts": [self.fact],
        })}}]}
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "test-key"}), \
             patch("src.multimodal.render_page", return_value=b"test-jpeg"), \
             patch("src.multimodal.urllib.request.urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value.read.return_value = json.dumps(response).encode()
            result = analyze_pages("收入", [{"year": 2025, "page": 7}], self.corpus)
            payload = json.loads(urlopen.call_args.args[0].data)
            self.assertEqual(payload["model"], "deepseek-flash")
            self.assertEqual(payload["messages"][0]["content"][-1]["type"], "image_url")
            self.assertEqual(result["facts"][0]["validation"], "单元格及期间、单位匹配")

    def test_vision_rejects_invalid_citation(self):
        response = {"choices": [{"message": {"content": '{"summary":"bad","citations":["P2024-1"]}'}}]}
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "test-key"}), \
             patch("src.multimodal.render_page", return_value=b"test-jpeg"), \
             patch("src.multimodal.urllib.request.urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value.read.return_value = json.dumps(response).encode()
            with self.assertRaises(DeepSeekError):
                analyze_pages("收入", [{"year": 2025, "page": 7}], self.corpus)

    def test_real_report_corpus_and_render(self):
        corpus = load_corpus()
        self.assertEqual(len(corpus["pages"]), 358)
        self.assertGreater(len(corpus["tables"]), 600)
        results = retrieve_pages(
            "营业总收入 归属于上市公司股东的净利润", [2024, 2025],
            corpus, build_index([]), table_index(corpus), mode="table",
        )
        for year in (2024, 2025):
            self.assertEqual(next(p for p in results if p["year"] == year)["page"], 7)
        self.assertTrue(render_page(2025, 7).startswith(b"\xff\xd8"))
        results = retrieve_pages(
            "比较两年营业总收入与归母净利润", [2024, 2025],
            corpus, build_index([]), table_index(corpus), mode="table",
        )
        for year in (2024, 2025):
            self.assertEqual(next(p for p in results if p["year"] == year)["page"], 7)

    def test_real_visual_descriptions_are_searchable(self):
        corpus = load_corpus()
        results = retrieve_pages(
            "实际控制人产权及控制关系方框图", [2024, 2025],
            corpus, build_index([]), table_index(corpus), mode="visual",
        )
        self.assertEqual([(p["year"], p["page"]) for p in results],
                         [(2024, 55), (2025, 56)])
