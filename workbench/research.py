"""Local research endpoint. The offline build has no network dependency."""
import html
import json
import os
import re
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src import rag, financial_tools, usage
from src.hybrid import hybrid_search, standalone_terms
from src.evidence_review import review, supplement
from src.research_intent import LABELS, plan_question

INDEX = ROOT / 'data/index/bm25_index.json'
HTML = ROOT / 'workbench/FinSight.html'


LIBRARY = json.loads((ROOT / 'workbench/finance.json').read_text(encoding='utf-8'))


def metric_guidance(question):
    """Match the longest label first so diluted EPS does not also match basic EPS."""
    text = re.sub(r'\s+', '', question).casefold()
    labels = [(name.casefold(), i) for i, item in enumerate(LIBRARY['metrics'])
              for name in [item['name'], *item['aliases']]]
    selected = []
    for label, i in sorted(labels, key=lambda pair: -len(pair[0])):
        if label in text:
            text = text.replace(label, '#')
            if i not in selected:
                selected.append(i)
    return [LIBRARY['metrics'][i] for i in selected[:3]]


def investigate(question, context='', history=None, topic='', emit=None):
    steps = []

    def notify(step):
        steps.append(step)
        if emit:
            emit(step)

    with usage.collect() as stats:
        result = _investigate(question, context, history, topic, notify)
    return dict(result, steps=steps, usage=stats)


def _investigate(question, context, history, topic, emit):
    if not isinstance(topic,str) or len(topic)>100:
        raise ValueError('Invalid topic')
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 300:
        raise ValueError('Invalid question')
    if not isinstance(context, str) or len(context) > 300:
        raise ValueError('Invalid context')
    if history is None:
        history = [context] if context else []
    if not isinstance(history, list) or len(history)>6 or any(
            not isinstance(h,str) or not 1<=len(h)<=300 for h in history):
        raise ValueError('Invalid history')
    context = history[-1] if history else ''
    question = rag.normalize_question(html.unescape(question).strip(' *\t\r\n'))
    if not question:
        raise ValueError('Empty question')
    if set(re.findall(r'20\d\d', question)) - {'2024','2025'}:
        return dict(answer='研读范围仅限 2024 和 2025 年年报。', sources=[], status='insufficient_evidence')
    query = question
    for alias,full in [('ROE','加权平均净资产收益率'),('归母净利润','归属于上市公司股东的净利润'),
                       ('扣非净利润','扣除非经常性损益的净利润'),('营收','营业总收入'),
                       ('经营现金流','经营活动产生的现金流量净额')]:
        query = re.sub(alias, full, query, flags=re.I)
    # Expand colloquial language before the coverage gate, including longer questions.
    if re.search('赚|盈利|亏损|赔钱',question):
        query += ' 归属于上市公司股东的净利润'
        if re.search('为什么|为啥|原因|怎么|靠什么|如何',question):
            query += ' 合并利润表 营业总收入 营业总成本 手续费及佣金净收入 所得税费用 利润总额'
    if context and not re.search(r'202[45]', question):
        query += ' '+context
    if '现金流' in query and re.search('为什么|原因|转负|差异',query):
        query += ' 现金流量净额同比减少 重大变动的主要影响因素说明'
    if os.getenv('DEEPSEEK_API_KEY'):
        emit('请求模型选择研读工具')
    plan = plan_question(question, history, topic=topic)
    if not plan and topic and len(question)<=18 and ' · ' in topic:
        query += ' '+topic.split(' · ')[1]
    if plan and plan.intent in ('clarify','unsupported'):
        message = (plan.question if plan.intent=='clarify' else
                   '目前仅支持东方财富 2024 和 2025 年年报研读，不提供预测或买卖建议。')
        return dict(answer=message, sources=[], status=plan.intent,
                    mode=LABELS[plan.intent], context=question)
    def scenario():
        result = financial_tools.execute('exclude_investment', '', financial_tools.YEARS, emit)
        if result['status']=='answered':
            emit('补查投资收益明细、所得税与股东归属依据')
            result['review'] = review(rag.load_index(INDEX), 'investment')
            emit('尚不能核实单项税费与归属，仅展示税前情景')
        return result

    if re.fullmatch(r'(?:东方财富)?(?:202[45]年)?(?:剔除|不算|扣除|去掉)投资收益后,?(?:的)?(?:202[45]年)?(?:税后利润|归母净利润|净利润)(?:是|还剩|为|有)?多少(?:元|亿|亿元)?',question):
        emit('核对税后测算所需的单项税费和归属信息')
        result = scenario()
        if result['status']=='answered':
            result.update(mode='税后金额待核实 · 附两年税前比较',
                          answer='无法可靠计算所问的税后金额。以下仅作税前对照。\n'+result['answer'],
                          context=question)
        return result

    if plan and plan.tool != 'search_report':
        emit('模型选择 · '+plan.tool)
        if plan.tool=='exclude_investment':
            return scenario()
        return financial_tools.execute(plan.tool, plan.metric, plan.years, emit)
    if re.fullmatch(r'(?:东方财富)?(?:剔除|不算)投资收益后,?2025年比2024年税前利润增长多少[?]?',question):
        emit('匹配本地税前测算示例')
        return scenario()
    emit('按规划检索年报' if plan else '按原问题检索年报')
    explicit = sorted({int(y) for y in re.findall(r"20[0-9]{2}",question)})
    years = list(plan.years) if plan else (explicit or [2024,2025])
    resolved = plan.question if plan else question
    task = (f'理解后的问题：{resolved}' if plan else f'上一个问题：{context}')
    prompt = (f'东方财富。{task}。本次问题：{question}。原始问题优先，改写和历史不作为证据。'
              '第一句直接回答问题。用简短自然的中文分段，通常不超过三段。不要罗列披露位置或重复数字。'
              '比较时给出同口径变化量。问原因时优先用相邻指标定量解释，区分算术分解和经营原因。'
              '仅在影响结论时简述缺失信息，不要套用固定标题。每项结论选择最直接的证据，避免重复引用。'
              '不能由同比变化推断因果，不要将上年事件作为本年变动原因。')
    guidance = metric_guidance(resolved)
    if guidance:
        prompt += ('\n以下指标词典仅提供计算口径。不得把定义当作公司披露或用于推断公司原因。'
                   '公司事实只引用年报证据，界面单独展示指标释义，无需重复。')
        for entry in guidance:
            prompt += '\n' + ' · '.join(entry[k] for k in ('name','meaning','formula','limit'))
    if '稀释每股收益' in resolved:
        prompt += ('对照基本与稀释每股收益。若有两年数据，用四位小数计算各年两者差额和差额变化，'
                   '解释基本每股收益变化与稀释差额变化如何构成稀释每股收益变化。'
                   '结合归母净利润增速说明方向，不虚构股数及调整项目。')

    mapped = standalone_terms(question) if not plan and not context else ''
    if mapped:
        emit('按财务口径检索 · '+mapped)
    terms = plan.query if plan else (mapped or query)

    def answer(extra=()):
        if '风险' not in terms:
            emit('按年度检索 · BM25 与本地语义向量')
        return rag.answer_question(index_path=INDEX, years=years, provider='deepseek',
                                   question=prompt, retrieval_query=terms, top_k=6, hybrid=True,
                                   supplemental_evidence=tuple(extra))[0]

    result = answer()
    if result.status=='insufficient_evidence':
        emit('首轮证据不足，按原问题与相关财务术语补查一次')
        if result.model=='coverage-check' and terms!=query:
            # Restore the user's wording when the planned query failed coverage.
            terms = query
            emit('规划词覆盖不足，按用户原问题重新检查')
            try:
                result = answer()
            except (rag.DeepSeekError, rag.InvalidModelResponse, TimeoutError):
                emit('重新检索未能生成有效回答，保留首轮结果')
        else:
            result = retry_with_evidence(result, query, years, answer, emit)
    evidence={e.evidence_id:e.text for e in result.evidence}
    emit('已整理检索结果与引用' if result.status=='answered' else '未获得充分证据')
    return dict(status=result.status, answer=result.answer, context=resolved,
                mode=LABELS[plan.intent] if plan else '原问题检索', years=years, sources=[
        dict(year=c.year,page=c.pdf_page,text=evidence[c.evidence_id],id=c.evidence_id)
        for c in result.citations])


def retry_with_evidence(result, query, years, answer, emit):
    extra = supplement(rag.load_index(INDEX), result, query, years)
    if extra:
        emit(f'补充 {len(extra)} 个不同片段，重新核验原问题')
        try:
            result = answer(extra)
        except (rag.DeepSeekError, rag.InvalidModelResponse, TimeoutError):
            emit('补查回答未通过验证或服务不可用，保留首轮结果')
    else:
        emit('没有新片段，停止补查')
    return result


def search_passages(question):
    if not isinstance(question,str) or not 1<=len(question.strip())<=300:
        raise ValueError('Invalid question')
    years = {int(y) for y in re.findall(r'20[0-9]{2}',question)} or {2024,2025}
    if not years.issubset(financial_tools.YEARS):
        return []
    index = rag.load_index(INDEX)
    passages = []
    for year in sorted(years,reverse=True):
        for item in hybrid_search(index,question,year,5):
            c=item.chunk
            passages.append(dict(year=year,page=c['pdf_page'],text=c['text']))
    return passages


class Handler(BaseHTTPRequestHandler):
    def reply(self, data, status=200, mime='application/json'):
        body=data if isinstance(data,bytes) else json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path=='/':
            self.reply(HTML.read_bytes(),mime='text/html')
        elif self.path=='/status':
            self.reply({'available':bool(os.getenv('DEEPSEEK_API_KEY')), 'historyLimit':6, 'metricGuide':True, 'topicAware':True, 'financialTools':True, 'evidenceReview':True, 'hybrid':True})
        else:
            self.reply({},404)

    def stream(self, args):
        self.send_response(200)
        self.send_header('Content-Type','application/x-ndjson; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.end_headers()

        def send(**event):
            self.wfile.write((json.dumps(event, ensure_ascii=False)+'\n').encode())
            self.wfile.flush()

        try:
            result = investigate(*args, emit=lambda step: send(step=step))
            send(result=result)
        except ConnectionError:
            return
        except Exception:
            send(error=True)

    def do_POST(self):
        host=f'127.0.0.1:{self.server.server_port}'
        if (self.path not in ('/ask','/search') or self.headers.get('Host')!=host or
            self.headers.get('Origin')!='http://'+host or
            self.headers.get_content_type()!='application/json'):
            return self.reply({},403)
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=16384:
                return self.reply({},400)
            data=json.loads(self.rfile.read(length))
            if not isinstance(data,dict):
                return self.reply({},400)
            if self.path=='/search':
                return self.reply(search_passages(data.get('question')))
            args=(data.get('question'),data.get('context',''),data.get('history'),data.get('topic',''))
            if 'application/x-ndjson' in self.headers.get('Accept',''):
                return self.stream(args)
            response=investigate(*args)
        except ValueError:
            return self.reply({},400)
        except Exception:
            return self.reply({},502)
        self.reply(response)


if __name__=='__main__':
    rag.load_local_env(ROOT/'.env')
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        url=f'http://127.0.0.1:{server.server_port}/'
        print('FinSight',url,'  Ctrl+C 退出',flush=True)
        webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
