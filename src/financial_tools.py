"""Read-only tools for the consolidated statements of the two bundled reports."""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
from pathlib import Path
import re

import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
YEARS = (2024, 2025)
# Match the first column only. Some labels continue on a second PDF row.
ROWS = {
    '营业总收入': (74, '一、营业总收入'),
    '利息净收入': (74, '利息净收入'),
    '手续费及佣金净收入': (74, '手续费及佣金净收入'),
    '营业总成本': (74, '二、营业总成本'),
    '投资收益': (74, '投资收益（损失'),
    '营业利润': (75, '三、营业利润'),
    '利润总额': (75, '四、利润总额'),
    '所得税费用': (75, '减：所得税费用'),
    '净利润': (75, '五、净利润'),
    '归母净利润': (75, '1.归属于母公司股东的净利润'),
}


class MissingEvidence(Exception):
    """A required row or its comparative figure cannot be confirmed."""


@dataclass(frozen=True)
class Row:
    current: Decimal
    prior: Decimal


def parse_amount(text):
    if not re.fullmatch(r'-?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}', text):
        raise MissingEvidence('金额格式无法核对')
    return Decimal(text.replace(',', ''))


@lru_cache(maxsize=4)
def _statement(path, year, mtime):
    rows = {}
    with pdfplumber.open(path) as doc:
        for number in (74, 75):
            page = doc.pages[number-1]
            text = ''.join(page.extract_text().split())
            if f'东方财富信息股份有限公司{year}年年度报告' not in text:
                raise MissingEvidence('公司或报告年度无法核对')
            if number == 74 and ('合并利润表' not in text or '单位：元' not in text):
                raise MissingEvidence('报表范围或货币单位无法核对')
            table = page.extract_tables()[-1 if number == 74 else 0]
            cells = [[v.strip() for v in row if v and v.strip()] for row in table]
            if number == 74 and ['项目',f'{year}年度',f'{year-1}年度'] not in cells:
                raise MissingEvidence('期间表头无法核对')
            for key, (p, prefix) in ROWS.items():
                if p != number:
                    continue
                hits = [r for r in cells if r and r[0].startswith(prefix)]
                if len(hits) != 1 or len(hits[0]) != 3:
                    raise MissingEvidence(f'{year} 年{key}缺少唯一匹配行')
                rows[key] = Row(*(parse_amount(v) for v in hits[0][1:]))
    return rows


def get_financial_metric(year, metric):
    if year not in YEARS or metric not in ROWS:
        raise ValueError('未知年度或指标')
    path = ROOT / f'data/raw/eastmoney_{year}_annual_report.pdf'
    try:
        return _statement(path, year, path.stat().st_mtime_ns)[metric]
    except (OSError, IndexError, ValueError, KeyError) as exc:
        raise MissingEvidence('未能读取合并利润表') from exc


def verify_evidence(rows):
    for key in rows[2024]:
        if rows[2024][key].current != rows[2025][key].prior:
            raise MissingEvidence(f'{key}的 2024 年数值在两份报告中不一致')
    for year, entries in rows.items():
        if entries['利润总额'].current - entries['所得税费用'].current != entries['净利润'].current:
            raise MissingEvidence(f'{year} 年税前利润与税后净利润无法勾稽')


def fixed(n):
    return str(n.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def yi(n):
    return fixed(n / 100000000)


def compare_years(a, b):
    change = b-a
    rate = fixed(change/a*100)+'%' if a>0 else '基期非正，未算增速'
    return dict(before=yi(a), after=yi(b), delta=yi(change), rate=rate)


def generate_report(tool, metric, years, rows):
    scenario = tool == 'exclude_investment'
    def values(key):
        return [rows[y][key].current for y in years]

    def line(label, series):
        return dict(label=label, **compare_years(*series))

    sources = []
    for year in years:
        for page in (74,75):
            lines = [f'{k}　{rows[year][k].current:,.2f} 元'
                     for k in rows[year] if ROWS[k][0] == page]
            if lines:
                sources.append(dict(year=year,page=page,text='合并利润表 · 当期列\n'+'\n'.join(lines)))
    table = []
    if scenario:
        pretax, investment = values('利润总额'), values('投资收益')
        adjusted = [p-i for p,i in zip(pretax,investment)]
        table = [line('利润总额',pretax),line('投资收益',investment),line('剔除后税前利润',adjusted)]
        v = table[-1]
        diff = investment[1]-investment[0]
        effect = ('减少', '多') if diff < 0 else ('增加', '少')
        reason = (f"投资收益同比{effect[0]} {yi(abs(diff))} 亿元，因此剔除后税前利润的增量"
                  f"比报表增量{effect[1]} {yi(abs(diff))} 亿元。" if diff else "投资收益两年持平。")
        answer = (f"两年都剔除投资收益后，税前利润从 {v['before']} 亿元变为 {v['after']} 亿元，"
                  f"变动 {v['delta']} 亿元，同比 {v['rate']}。同期报表利润总额同比 {table[0]['rate']}。\n"
                  f"{reason}\n"
                  "假设其他损益不变，仅从合并利润总额中减去投资收益。未调整公允价值变动。"
                  "缺少对应税费和股东归属明细，无法据此算出剔除后的归母净利润或扣非净利润。")
        context='东方财富2024年与2025年剔除投资收益后的税前利润比较'
    else:
        series=values(metric)
        answer='。'.join(f'{y} 年{metric}为 {yi(v)} 亿元' for y,v in zip(years,series))+'。'
        if len(years)==2:
            table=[line(metric,series)]
            answer+=f"两年差额（2025 − 2024）为 {table[0]['delta']} 亿元。"
        context='、'.join(map(str,years))+'年'+metric
    return dict(status='answered',mode='税前情景测算' if scenario else '合并利润表查询',
                context=context,years=list(years),answer=answer,sources=sources,table=table)


def execute(tool, metric, years, emit):
    if tool not in ('get_financial_metric','compare_years','exclude_investment'):
        raise ValueError('Unknown tool')
    if tuple(years) not in ((2024,), (2025,), YEARS):
        raise ValueError('Invalid years')
    scenario=tool=='exclude_investment'
    if not scenario and metric not in ROWS:
        raise ValueError('Invalid metric')
    if tool!='get_financial_metric' and tuple(years)!=YEARS:
        raise ValueError('Two years required')
    needed=['利润总额','投资收益'] if scenario else [metric]
    keys=list(dict.fromkeys(needed+['利润总额','所得税费用','净利润']))
    try:
        rows={}
        for y in YEARS:
            emit(f'读取 {y} 年合并利润表 · 第 74–75 页')
            rows[y]={k:get_financial_metric(y,k) for k in keys}
        verify_evidence(rows)
        emit('已核对上年数及两年利润总额、税费与净利润')
        report=generate_report(tool,metric,years,rows)
        emit('已计算两年税前差额及增速' if scenario else '已整理当期金额与来源')
        return report
    except MissingEvidence as exc:
        emit('核验未通过，已停止计算')
        return dict(status='insufficient_evidence', mode='核验未通过', answer=str(exc)+'，暂不提供计算结果。', sources=[])
