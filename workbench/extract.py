"""Build offline evidence for East Money's two annual reports."""
import base64
import io
import json
from decimal import Decimal
from pathlib import Path

import pdfplumber

HERE = Path(__file__).resolve().parent
LABELS = ['营业总收入', '归属于上市公司股东的净利润', '归属于上市公司股东的扣除非经常性损益的净利润',
          '经营活动产生的现金流量净额', '基本每股收益', '稀释每股收益', '加权平均净资产收益率',
          '资产总额', '归属于上市公司股东的净资产']


def rows(table, quarterly=False):
    result = []
    for row, cells in zip(table.rows, table.extract()):
        fields = [s for s in cells if s]
        if len(fields) == 1 and result and not fields[0].endswith('增减'):
            result[-1]['name'] += fields[0]
            result[-1]['bottom'] = row.bbox[3]
        elif len(fields) == 5 and not fields[0].startswith('20'):
            boxes = [box for box, value in zip(row.cells, cells) if value][1:]
            result.append(dict(name=fields[0], values=fields[1:], boxes=boxes,
                               top=row.bbox[1], bottom=row.bbox[3]))
    expected = LABELS[:4] if quarterly else LABELS
    if len(expected) != len(result) or any(not r['name'].startswith(label) for r,label in zip(result, expected)):
        raise ValueError('Unexpected report layout')
    return result


def extract(year):
    path = HERE.parent / f'data/raw/eastmoney_{year}_annual_report.pdf'
    with pdfplumber.open(path) as doc:
        page = doc.pages[6]
        annual, quarters = page.find_tables()[:2]
        if str(year)+'年' not in annual.extract()[0]:
            raise ValueError('Report year mismatch')
        buf = io.BytesIO()
        page.to_image(resolution=210).original.save(buf, 'PNG')
        return dict(annual=rows(annual), quarters=rows(quarters, True), height=page.height, width=page.width,
                    image='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode())


if __name__ == '__main__':
    reports = {year: extract(year) for year in (2024,2025)}
    for i, row in enumerate(reports[2025]['annual']):
        if row['values'][1] != reports[2024]['annual'][i]['values'][0]:
            raise ValueError(row['name']+' inconsistent across reports')
    for report in reports.values():
        for annual, quarter in zip(report['annual'], report['quarters']):
            total = sum(Decimal(x.replace(',', '')) for x in quarter['values'])
            if total != Decimal(annual['values'][0].replace(',', '')):
                raise ValueError(annual['name']+' quarterly sum mismatch')
    import sys
    sys.path.insert(0, str(HERE.parent))
    from src.financial_tools import YEARS, execute
    reports[2025]['example'] = execute('exclude_investment', '', YEARS, lambda step: None)
    from src.evidence_review import review
    from src.retrieval import load_index
    index = load_index(HERE.parent / 'data/index/bm25_index.json')
    reports[2025]['epsReview'] = review(index, 'eps')
    if reports[2025]['example']['status']=='answered':
        reports[2025]['example']['review'] = review(index, 'investment')
    from evaluation import snapshot
    reports[2025]['evaluation'] = snapshot(HERE.parent / 'eval')
    (HERE / 'report.json').write_text(json.dumps(reports,ensure_ascii=False), encoding='utf8')
