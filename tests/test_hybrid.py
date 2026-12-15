import csv
from pathlib import Path
import unittest

from src import rag
from src.hybrid import hybrid_search, standalone_terms, vectors
from src.retrieval import load_index

ROOT=Path(__file__).resolve().parents[1]


class HybridTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index=load_index(ROOT/'data/index/bm25_index.json')

    def test_fusion(self):
        for year in (2024,2025):
            rows=hybrid_search(self.index,f'{year}年赚了多少钱',year)
            self.assertEqual(rows[0].chunk['pdf_page'],7)
            self.assertEqual({r.chunk['report_year'] for r in rows},{year})
            self.assertEqual(len({r.chunk['chunk_id'] for r in rows}),len(rows))
            self.assertTrue(vectors(self.index,'归属于上市公司股东的净利润',{year},5))

    def test_no_query(self):
        for q in ('','2025年','zzzxxxyyy'):
            self.assertEqual(hybrid_search(self.index,q,2025),[])

    def test_preserve_leader(self):
        for q in ('研发投入','佣金收入','卖基金的生意怎么样'):
            baseline=hybrid_search(self.index,q,2025,use_vectors=False)
            self.assertEqual(baseline[0].chunk,hybrid_search(self.index,q,2025)[0].chunk)

    def test_scope(self):
        self.assertEqual(standalone_terms('2024年赚了多少钱'),'归属于上市公司股东的净利润')
        for q in ('2025年一季度赚了多少钱','同花顺赚了多少钱','预测2027年营收','火星业务赚多少'):
            self.assertFalse(standalone_terms(q))

    def test_refusals(self):
        with (ROOT/'eval/refusal_questions.csv').open() as f:
            for row in csv.DictReader(f):
                q=row['question']
                self.assertFalse(standalone_terms(q))
                hits=rag.build_evidence(self.index,q,[2025],hybrid=True,top_k=6)
                self.assertLess(rag.evidence_coverage(self.index,q,hits),rag.MIN_EVIDENCE_COVERAGE)
