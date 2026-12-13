import unittest
import json
from unittest.mock import patch
from research import investigate, rag


class ResearchTests(unittest.TestCase):
    def setUp(self):
        planner=patch('research.plan_question',return_value=None)
        planner.start()
        self.addCleanup(planner.stop)

    @patch.dict('os.environ', {'DEEPSEEK_API_KEY':'test-only'})
    def test_context_and_real_evidence(self):
        def respond(prompt,**kwargs):
            self.assertIn('上一个问题:现金流转负',prompt)
            self.assertIn('代理买卖证券收到的现金净额减少',prompt)
            return {'answer':'核对现金流量表','status':'answered','citations':[{'evidence_id':'E2025-1'}]}
        with patch.object(rag,'call_deepseek',side_effect=respond):
            response=investigate('经营现金流同比减少的原因是什么？','现金流转负')
        self.assertEqual(response['sources'][0]['year'],2025)

    def test_scope(self):
        self.assertEqual(investigate('2027年收入')['sources'],[])
        with self.assertRaises(ValueError):
            investigate(' ')

    @patch.dict('os.environ', {'DEEPSEEK_API_KEY':'test-only'})
    def test_missing_evidence(self):
        with patch.object(rag,'call_deepseek',return_value={'status':'insufficient_evidence','answer':'','citations':[]}):
            self.assertEqual(investigate('公司主要业务有哪些？')['status'],'insufficient_evidence')

    @patch.dict('os.environ', {'DEEPSEEK_API_KEY':'test-only'})
    def test_profit_question_reaches_generation(self):
        def respond(prompt, **kwargs):
            self.assertIn('16,067,741,039.51',prompt)
            self.assertIn('手续费及佣金净收入',prompt)
            return {'answer':'分析','status':'answered','citations':[{'evidence_id':'E2025-1'}]}
        with patch.object(rag,'call_deepseek',side_effect=respond):
            self.assertEqual(investigate('为什么2025赚了')['status'],'answered')


@patch.dict('os.environ', {'DEEPSEEK_API_KEY':'test-only'})
class PlanningTests(unittest.TestCase):
    def test_contextual_plan(self):
        history=['2024年归母净利润','2025年归母净利润','2025年与2024年归母净利润增长原因']
        def respond(prompt,**kwargs):
            if 'system_prompt' in kwargs:
                self.assertEqual(json.loads(prompt)['history'],history)
                return dict(intent='explain',years=[2024,2025],question='两年扣除投资收益后如何比较？',
                            query='投资收益 所得税费用 合并利润表')
            self.assertIn('两年扣除投资收益后如何比较',prompt)
            self.assertIn('投资收益',prompt)
            return dict(status='answered',answer='需考虑税费',citations=[dict(evidence_id='E2025-1')])
        with patch.object(rag,'call_deepseek',side_effect=respond) as model:
            result=investigate('那如果不算投资收益呢？',history=history)
        self.assertEqual(model.call_count,2)
        self.assertEqual(result['years'],[2024,2025])
        self.assertEqual(result['mode'],'原因分析')
        self.assertTrue(result['sources'])

    def test_single_year_change_of_subject(self):
        plan=dict(intent='research',years=[2025],question='2025年研发人员数量是多少？',query='研发人员数量')
        answer=dict(status='answered',answer='见研发人员情况',citations=[dict(evidence_id='E2025-1')])
        with patch.object(rag,'call_deepseek',side_effect=[plan,answer]) as model:
            result=investigate('2025研发有多少人',history=['2024年现金流'])
        self.assertEqual(result['years'],[2025])
        self.assertNotIn('E2024-',model.call_args.kwargs['prompt'])
        self.assertIn('研发人员数量',result['sources'][0]['text'])

    def test_clarification_and_scope(self):
        for intent in ['clarify','unsupported']:
            with patch.object(rag,'call_deepseek',return_value=dict(intent=intent,question='你想看哪项投资？')) as m:
                result=investigate('投资呢')
                self.assertEqual(result['status'],intent)
                self.assertEqual(result['sources'],[])
                m.assert_called_once()

    def test_bad_plan_fallback(self):
        answer=dict(status='insufficient_evidence',answer='',citations=[])
        for bad in [None,rag.DeepSeekError('timeout'),dict(intent='lookup',years=[2024],question='研发',query='研发')]:
            with patch.object(rag,'call_deepseek',side_effect=[bad,answer]):
                result=investigate('2025年研发人员数量')
                self.assertEqual(result['mode'],'原问题检索')
                self.assertEqual(result['status'],'insufficient_evidence')

    def test_bounds(self):
        with patch.object(rag,'call_deepseek') as m:
            for history in [['a']*7,['a'*301],[None],{}]:
                with self.assertRaises(ValueError):
                    investigate('盈利',history=history)
            self.assertEqual(investigate('2027年赚多少')['sources'],[])
            m.assert_not_called()


class MetricTests(unittest.TestCase):
    def test_matching(self):
        from research import metric_guidance
        for q, expected in [('稀释 EPS','稀释每股收益'),('扣非归母净利润','扣非归母净利润'),
                            ('roe','加权平均净资产收益率')]:
            self.assertEqual([m['name'] for m in metric_guidance(q)],[expected])
        self.assertEqual(metric_guidance('业务规划'),[])

    @patch.dict('os.environ', {'DEEPSEEK_API_KEY':'test-only'})
    def test_separate_method_and_report(self):
        plan=dict(intent='explain',years=[2025,2024],question='稀释每股收益为何改变？',query='稀释每股收益')
        answer=dict(status='answered',answer='见年报',citations=[dict(evidence_id='E2025-1')])
        with patch.object(rag,'call_deepseek',side_effect=[plan,answer]) as m:
            result=investigate('为什么更高',history=['2024与2025年稀释每股收益'])
        self.assertIn('调整后的普通股加权平均股数',m.call_args.kwargs['prompt'])
        self.assertIn('0.7647',result['sources'][0]['text'])
        self.assertNotIn('调整后的普通股加权平均股数',result['sources'][0]['text'])

class TopicTests(unittest.TestCase):
    @patch.dict('os.environ', {'DEEPSEEK_API_KEY':'test-only'})
    def test_page_context_is_separate_from_question(self):
        topic='现金流量 · 经营现金流净额'
        plan=dict(intent='explain',years=[2025],question='2025年经营现金流净额为什么转负？',
                  query='经营活动产生的现金流量净额同比减少 主要原因')
        reply=dict(status='answered',answer='参考现金流',citations=[dict(evidence_id='E2025-1')])
        with patch.object(rag,'call_deepseek',side_effect=[plan,reply]) as m:
            result=investigate('为什么变负了',history=['每股收益'],topic=topic)
        payload=json.loads(m.call_args_list[0].kwargs['prompt'])
        self.assertEqual(payload['active_topic'],topic)
        self.assertEqual(payload['question'],'为什么变负了')
        self.assertEqual(result['years'],[2025])
