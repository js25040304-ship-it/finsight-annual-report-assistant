"""Bounded follow-up retrieval for the two annual reports."""
import re
from dataclasses import replace
from src import rag

# Require both the note title and a distinctive row to exclude parent-only tables.
CHECKS = {
    'investment': [
        ('投资收益构成', ('、投资收益', '交易性金融资产在持有期间的投资收益', '处置交易性金融资产取得的投资收益')),
        ('所得税调节表', ('当期所得税费用', '递延所得税费用', '会计利润与所得税费用调整过程')),
    ],
    'eps': [
        ('股份变动说明', ('注销已回购股份会引起', '影响较小')),
        ('限制性股票归属', ('限制性股票归属登记完成后', '摊薄公司基本每股收益')),
    ],
}
FIELDS = {
    'investment': {
        '投资收益单项对应的所得税影响': r'投资收益.{0,12}所得税|所得税.{0,12}投资收益',
        '该项税后收益在母公司股东与少数股东间的分配': r'投资收益.{0,15}少数股东|少数股东.{0,15}投资收益',
    },
    'eps': {
        '稀释口径的加权平均股数': r'稀释.{0,25}加权平均股数|加权平均股数.{0,25}稀释',
        '潜在普通股对分子和分母的具体调整额': r'稀释性潜在普通股|潜在普通股.{0,15}调整',
    },
}


def review(index, kind):
    """Scan the indexed passages once. A related note is not a verified input."""
    hits = []
    found = set()
    for doc in index['documents']:
        c = doc['chunk']
        year = c['report_year']
        if year not in (2024, 2025):
            continue
        text = c['text']
        for field, pattern in FIELDS[kind].items():
            match = re.search(pattern, text)
            if match and (field,year) not in found:
                found.add((field,year))
                hits.append(dict(year=year, page=c['pdf_page'], label='待核实 · '+field,
                                 text=text[max(0,match.start()-30):match.end()+65]))
        for label, anchors in CHECKS[kind]:
            if not all(a in text for a in anchors):
                continue
            if kind == 'investment' and '成本法核算' in text:
                continue
            pos = text.index(anchors[-1])
            hits.append(dict(year=year, page=c['pdf_page'], label=label,
                             text=text[max(0,pos-40):pos+86]))
    missing = []
    for field in FIELDS[kind]:
        absent = [str(y) for y in (2024,2025) if (field,y) not in found]
        if absent:
            missing.append(field+'（'+'、'.join(absent)+'）')
    return dict(hits=hits, missing=missing,
                limit=('公司整体税费无法直接分摊到投资收益。这里只计算税前情景。'
                       if kind=='investment' else
                       '股份变动说明不能量化各项安排对稀释每股收益的影响。'))


def supplement(index, result, question, years):
    """One expanded search, up to two new passages per requested year."""
    terms = question
    for key, extra in [('现金流','代理买卖证券 金融资产净增加额'),
                       ('投资收益','处置交易性金融资产 所得税费用'),
                       ('每股收益','稀释性潜在普通股 加权平均股数 股份变动'),
                       ('研发','研发人员 研发投入 资本化'),
                       ('净利润','营业总成本 利润总额 所得税费用')]:
        if key in question:
            terms += ' '+extra
    seen = {(e.year,e.text.strip()) for e in result.evidence}
    counts = dict.fromkeys(years,0)
    additions = []
    for e in rag.build_evidence(index,terms,years,top_k=10,hybrid=True):
        key = (e.year,e.text.strip())
        if e.year not in counts or counts[e.year]>=2 or key in seen:
            continue
        seen.add(key)
        counts[e.year]+=1
        additions.append(replace(e,evidence_id=f'E{e.year}-S{counts[e.year]}'))
    return additions
