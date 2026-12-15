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
            with patch.object(rag,'call_deepseek',side_effect=[bad,answer,answer]):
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


@patch.dict('os.environ', {'DEEPSEEK_API_KEY':'test-only'})
class ToolTests(unittest.TestCase):
    sample = '剔除投资收益后，2025年比2024年税前利润增长多少？'

    def test_native_call(self):
        call = dict(type='function',function=dict(name='exclude_investment',arguments='{}'))
        events = []
        with patch('urllib.request.urlopen') as http:
            http.return_value.__enter__.return_value.read.return_value = json.dumps(
                dict(choices=[dict(message=dict(tool_calls=[call]))])).encode()
            result = investigate(self.sample, emit=events.append)
            payload = json.loads(http.call_args.args[0].data)
            self.assertEqual(len(payload['tools']),4)
            self.assertNotIn('response_format',payload)
            http.assert_called_once()
        self.assertIn('模型选择 · exclude_investment',events)
        self.assertEqual(events,result['steps'])
        self.assertEqual(result['table'][-1],dict(label='剔除后税前利润',before='78.71',
                         after='113.66',delta='34.96',rate='44.41%'))
        self.assertEqual([(s['year'],s['page']) for s in result['sources']],
                         [(2024,74),(2024,75),(2025,74),(2025,75)])
        self.assertIn('无法据此',result['answer'])

    def test_followup(self):
        with patch.object(rag,'call_deepseek',return_value=dict(_tool='exclude_investment',arguments={})):
            r=investigate('那如果不算投资收益呢？',history=['2025年与2024年归母净利润增长原因'])
            self.assertIn('44.41%',r['answer'])

    def test_lookup_compare(self):
        with patch.object(rag,'call_deepseek',side_effect=[
                dict(_tool='get_financial_metric',arguments=dict(year=2024,metric='投资收益')),
                dict(_tool='compare_years',arguments=dict(metric='投资收益'))]):
            self.assertIn('31.66',investigate('2024年投资收益是多少')['answer'])
            self.assertEqual(investigate('对比两年投资收益')['table'][0]['delta'],'-5.16')

    def test_reject_wrong_calls(self):
        from src.research_intent import parse_call
        for q,tool,args in [
            ('2024年投资收益','get_financial_metric',dict(year=2025,metric='投资收益')),
            ('2024年投资收益','get_financial_metric',dict(year=2024,metric='利润总额')),
            ('2024年投资收益','get_financial_metric',dict(year=2024,metric='投资收益',amount=2)),
            ('某银行投资收益','compare_years',dict(metric='投资收益')),
            ('一季度投资收益','compare_years',dict(metric='投资收益')),
            ('剔除投资收益后净利润','exclude_investment',{}),
            (self.sample,'exclude_investment',dict(amount=20)),
            (self.sample,'eval',{})]:
            self.assertIsNone(parse_call(dict(_tool=tool,arguments=args),q,[]))

    def test_inconsistent_pdf(self):
        from src import financial_tools as ft
        get=ft.get_financial_metric
        def changed(y,k):
            r=get(y,k)
            return ft.Row(r.current,r.prior+1) if y==2025 and k=='投资收益' else r
        with patch.object(ft,'get_financial_metric',side_effect=changed):
            r=ft.execute('exclude_investment','',ft.YEARS,lambda s:None)
            self.assertNotIn('table',r)
            self.assertEqual(r['status'],'insufficient_evidence')
            self.assertIn('不一致',r['answer'])

    def test_stream(self):
        import io
        from research import Handler
        from unittest.mock import Mock
        server=Mock(wfile=io.BytesIO())
        with patch('research.plan_question',return_value=None):
            Handler.stream(server,(self.sample,))
        frames=[json.loads(line) for line in server.wfile.getvalue().splitlines()]
        self.assertEqual([f['step'] for f in frames[:-1]],frames[-1]['result']['steps'])
        self.assertIn('44.41%',frames[-1]['result']['answer'])

    def test_bad_native_payloads(self):
        from src.research_intent import plan_question
        for msg in [dict(tool_calls=[{},{}]),dict(content='{"_tool":"exclude_investment","arguments":{}}')]:
            with patch('urllib.request.urlopen') as http:
                http.return_value.__enter__.return_value.read.return_value=json.dumps(
                    dict(choices=[dict(message=msg)])).encode()
                self.assertIsNone(plan_question(self.sample,[]))


@patch.dict('os.environ', {'DEEPSEEK_API_KEY':'test-only'})
@patch('research.plan_question',return_value=None)
class ReviewTests(unittest.TestCase):
    refusal = dict(status='insufficient_evidence',answer='',citations=[])

    def test_recovered_source(self, planner):
        def respond(prompt,**kwargs):
            if 'E2025-S1' not in prompt:
                return self.refusal
            return dict(status='answered',answer='见补查片段',citations=[dict(evidence_id='E2025-S1')])
        with patch.object(rag,'call_deepseek',side_effect=respond) as model:
            r=investigate('2025年研发人员数量')
        self.assertEqual(model.call_count,2)
        self.assertEqual(r['sources'][0]['id'],'E2025-S1')
        self.assertEqual(r['sources'][0]['year'],2025)
        self.assertNotIn('E2024-',model.call_args.kwargs['prompt'])
        self.assertNotIn('E2025-S3',model.call_args.kwargs['prompt'])

    def test_stop_after_one(self, planner):
        for response in [self.refusal,rag.DeepSeekError('timeout'),
                         dict(status='answered',answer='错误',citations=[dict(evidence_id='E2025-S99')])]:
            with patch.object(rag,'call_deepseek',side_effect=[self.refusal,response]) as model:
                r=investigate('2025年研发人员数量')
            self.assertEqual(model.call_count,2)
            self.assertEqual(r['status'],'insufficient_evidence')
            self.assertFalse(r['sources'])

    def test_no_new_evidence(self, planner):
        with patch('research.supplement',return_value=[]), patch.object(
                rag,'call_deepseek',return_value=self.refusal) as model:
            r=investigate('2025年研发人员数量')
        model.assert_called_once()
        self.assertIn('没有新片段，停止补查',r['steps'])

    def test_tax_question(self, planner):
        with patch.object(rag,'call_deepseek') as model:
            r=investigate('剔除投资收益后的归母净利润是多少？')
        model.assert_not_called()
        self.assertIn('无法可靠计算',r['answer'])
        self.assertEqual([h['page'] for h in r['review']['hits']],[139,141,142,143])
        self.assertEqual(len(r['review']['missing']),2)

    def test_field_candidates(self, planner):
        from src.evidence_review import review
        result=review(dict(documents=[dict(chunk=dict(report_year=2025,pdf_page=1,
                     text='稀释口径加权平均股数'))]),'eps')
        self.assertIn('待核实',result['hits'][0]['label'])
        self.assertIn('（2024）',result['missing'][0])
        self.assertEqual(len(result['missing']),2)


class LocalSearchTests(unittest.TestCase):
    def test_without_key(self):
        from research import search_passages
        with patch.object(rag,'call_deepseek') as model:
            rows=search_passages('2025年技术开发花了多少钱')
            self.assertEqual(rows[0]['page'],16)
            self.assertEqual({r['year'] for r in rows},{2025})
            self.assertEqual(search_passages('2023年研发投入'),[])
            model.assert_not_called()

    @patch.dict('os.environ',{'DEEPSEEK_API_KEY':'test-only'})
    def test_mapped_question_passes_coverage(self):
        reply=dict(status='answered',answer='核对第七页',citations=[dict(evidence_id='E2024-1')])
        with patch('research.plan_question',return_value=None),patch.object(rag,'call_deepseek',return_value=reply):
            result=investigate('2024年赚了多少钱')
        self.assertEqual(result['sources'][0]['page'],7)


class EvaluationTests(unittest.TestCase):
    def test_snapshot(self):
        from evaluation import snapshot
        from research import ROOT
        data=snapshot(ROOT/'eval')
        self.assertEqual([len(data[k]) for k in ('rankings','answers','refusals')],[28,10,3])
        self.assertEqual(sum(r['hybrid']>0 for r in data['rankings']),27)

    def test_snapshot_rejects_inconsistent_rank(self):
        import tempfile
        from pathlib import Path
        from research import ROOT
        from evaluation import snapshot
        with tempfile.TemporaryDirectory() as target:
            for file in (ROOT/'eval').glob('*.csv'):
                (Path(target)/file.name).write_bytes(file.read_bytes())
            file=Path(target)/'hybrid_results.csv'
            file.write_text(file.read_text().replace(',1,9 ', ',0,9 ',1))
            with self.assertRaises(ValueError):
                snapshot(Path(target))

    def test_usage_isolation(self):
        from src import usage
        with usage.collect() as outer:
            usage.begin()
            usage.record(dict(prompt_tokens=100,prompt_cache_hit_tokens=40,completion_tokens=3))
            with usage.collect() as inner:
                usage.begin()
                usage.record({})
            usage.begin()
            usage.record(dict(prompt_tokens=11,completion_tokens=8))
        self.assertEqual(inner['missing'],1)
        self.assertEqual(outer,dict(calls=2,prompt=111,completion=11,cached=None,missing=0))

    @patch.dict('os.environ', {'DEEPSEEK_API_KEY':'test-only'})
    def test_planner_and_answer_accounting(self):
        def response(content):
            return json.dumps(dict(choices=[dict(message=dict(content=json.dumps(content)))],
                  usage=dict(prompt_tokens=250,prompt_cache_hit_tokens=100,completion_tokens=25))).encode()
        plan=dict(intent='lookup',years=[2025],question='2025年研发人员数量',query='研发人员数量')
        answer=dict(status='answered',answer='见原文',citations=[dict(evidence_id='E2025-1')])
        with patch('urllib.request.urlopen') as http:
            http.return_value.__enter__.return_value.read.side_effect=[response(plan),response(answer)]
            result=investigate('2025年研发人员数量')
        self.assertEqual(result['usage'],dict(calls=2,prompt=500,completion=50,cached=200,missing=0))
