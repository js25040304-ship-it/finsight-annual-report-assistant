from pathlib import Path
from unittest import TestCase

from src.process_documents import (
    DocumentSpec,
    clean_lines,
    extract_report_page,
    lines_to_paragraphs,
    make_page_chunks,
    normalize_line,
)


class CleaningTests(TestCase):
    def test_header_and_page_number_are_removed(self) -> None:
        raw_text = (
            "300059 东方财富信息股份有限公司 2025年年度报告全文\n"
            "9\n"
            "第三节 管理层讨论与分析\n"
            "一、报告期内公司从事的主要业务\n"
        )
        self.assertEqual(
            clean_lines(raw_text, report_page=9),
            ["第三节 管理层讨论与分析", "一、报告期内公司从事的主要业务"],
        )

    def test_printed_page_is_read_from_header_area(self) -> None:
        lines = ["300059 东方财富信息股份有限公司 2025年年度报告全文", "21", "正文"]
        self.assertEqual(extract_report_page(lines, pdf_page=23), 21)

    def test_wrapped_chinese_lines_are_reconstructed(self) -> None:
        lines = [
            "报告期内，公司主要业务有证券业务、金融电子商务服务业",
            "务、金融数据服务业务等。",
        ]
        self.assertEqual(
            lines_to_paragraphs(lines),
            ["报告期内，公司主要业务有证券业务、金融电子商务服务业务、金融数据服务业务等。"],
        )

    def test_layout_spaces_between_chinese_characters_are_removed(self) -> None:
        self.assertEqual(normalize_line("推动财富 管 理 服务升级"), "推动财富管理服务升级")


class ChunkingTests(TestCase):
    def test_chunks_keep_page_and_section_metadata(self) -> None:
        spec = DocumentSpec(
            report_year=2025,
            path=Path("data/raw/eastmoney_2025_annual_report.pdf"),
        )
        paragraphs = [
            "第三节 管理层讨论与分析",
            "一、报告期内公司从事的主要业务",
            "报告期内，公司主要业务有证券业务、金融电子商务服务业务、金融数据服务业务等。",
        ]
        chunks, section, subsection = make_page_chunks(
            spec=spec,
            pdf_page=9,
            report_page=9,
            paragraphs=paragraphs,
            section="第二节 公司简介和主要财务指标",
            subsection="",
            max_chars=800,
            overlap_chars=80,
        )

        self.assertEqual(section, "第三节 管理层讨论与分析")
        self.assertEqual(subsection, "一、报告期内公司从事的主要业务")
        self.assertEqual(chunks[0].pdf_page, 9)
        self.assertEqual(chunks[0].report_page, 9)
        self.assertEqual(chunks[0].section, "第三节 管理层讨论与分析")
        self.assertEqual(chunks[0].subsection, "一、报告期内公司从事的主要业务")
        self.assertIn("公司主要业务有证券业务", chunks[0].text)

    def test_subsection_can_be_carried_to_the_next_page(self) -> None:
        spec = DocumentSpec(report_year=2025, path=Path("report.pdf"))
        chunks, _, subsection = make_page_chunks(
            spec=spec,
            pdf_page=22,
            report_page=22,
            paragraphs=["下一页继续的小节正文。"],
            section="第三节 管理层讨论与分析",
            subsection="3、深化智慧服务能力，推动基金销售发展",
            max_chars=800,
            overlap_chars=80,
        )

        self.assertEqual(subsection, "3、深化智慧服务能力，推动基金销售发展")
        self.assertEqual(chunks[0].subsection, subsection)
