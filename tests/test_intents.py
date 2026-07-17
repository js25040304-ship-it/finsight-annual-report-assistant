from unittest import TestCase

from src.intents import (
    GUIDED_AREAS,
    needs_investment_clarification,
    topic_question,
    topic_retrieval_query,
)


class InvestmentIntentTests(TestCase):
    def test_ambiguous_investment_question_requires_clarification(self) -> None:
        self.assertTrue(needs_investment_clarification("给我讲讲投资部分的区别"))
        self.assertTrue(needs_investment_clarification("两年的投资有什么不同？"))

    def test_specific_investment_question_can_run_directly(self) -> None:
        self.assertFalse(
            needs_investment_clarification("两年的投资收益有什么区别？")
        )
        self.assertFalse(
            needs_investment_clarification("投资活动现金流发生了什么变化？")
        )

    def test_topic_question_is_stable(self) -> None:
        self.assertIn("投资收益", topic_question("total"))
        self.assertIn("现金流", topic_question("cash_flow"))
        self.assertIn("本期发生额", topic_retrieval_query("increases"))
        self.assertIn("长期股权投资", topic_retrieval_query("long_term_equity"))
        self.assertIn("主要业务", topic_question("overview", "business"))
        self.assertIn("大模型", topic_retrieval_query("technology", "business"))
        self.assertEqual(len(GUIDED_AREAS["business"]["topics"]), 6)
        self.assertIn("营业总收入", topic_question("revenue_profit", "financial"))
        self.assertEqual(len(GUIDED_AREAS["financial"]["topics"]), 6)
        self.assertIn("法律合规风险", topic_question("compliance", "risk"))
        self.assertTrue(GUIDED_AREAS["risk"]["comparison_table"])
        self.assertEqual(len(GUIDED_AREAS["risk"]["topics"]), 6)
        self.assertIn("研发投入", topic_question("investment", "research"))
        self.assertTrue(
            GUIDED_AREAS["research"]["topics"]["projects"]["comparison_table"]
        )
        self.assertEqual(len(GUIDED_AREAS["research"]["topics"]), 6)
        self.assertIn("未来发展战略", topic_question("strategy", "future"))
        self.assertIn("人工智能", topic_retrieval_query("technology", "future"))
        self.assertTrue(GUIDED_AREAS["future"]["comparison_table"])
        self.assertEqual(len(GUIDED_AREAS["future"]["topics"]), 7)
