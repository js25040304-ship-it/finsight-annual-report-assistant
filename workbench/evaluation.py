"""Build the offline dashboard from versioned evaluation artifacts."""
import csv
from pathlib import Path


def snapshot(folder: Path):
    def read(name):
        with (folder / (name+'.csv')).open(encoding='utf-8-sig', newline='') as f:
            return list(csv.DictReader(f))

    def keyed(name):
        rows = read(name)
        by_id = {r['id']: r for r in rows}
        if len(rows) != len(by_id):
            raise ValueError('Duplicate evaluation id in '+name)
        return by_id

    standard = keyed('test_questions')
    labels = {**standard, **keyed('colloquial')}
    rankings = []
    seen = set()
    for row in read('hybrid_results'):
        key = row['id'], row['year']
        label = labels[row['id']]
        expected = [p.split(':')[1] for p in label['expected_evidence_page'].split(';')
                    if p.startswith(row['year']+':')]
        if not expected or key in seen or row['question'] != label['question']:
            raise ValueError(f'Mismatched retrieval row {key}')
        seen.add(key)
        valid = set()
        for span in expected:
            bounds = list(map(int,span.split('-')))
            valid.update(range(bounds[0], bounds[-1]+1))
        for method in ('bm25','alias','hybrid'):
            pages = list(map(int,row[method+'_pages'].split()))
            rank = next((i for i,p in enumerate(pages,1) if p in valid),0)
            if len(pages)>5 or int(row[method]) != rank:
                raise ValueError(f'Invalid rank {key} {method}')
            row[method] = rank
        rankings.append(dict(row, expected='、'.join(expected)))
    if seen != {(k,p.split(':')[0]) for k,v in labels.items()
                for p in v['expected_evidence_page'].split(';')}:
        raise ValueError('Incomplete retrieval snapshot')
    def join(name, cases):
        results = keyed(name)
        if cases.keys() != results.keys():
            raise ValueError('Mismatched case IDs in '+name)
        output = []
        for key, case in cases.items():
            row = results[key]
            if any(row[k] != case[k] for k in ('year','question','mode')):
                raise ValueError('Mismatched question '+key)
            output.append({**case, **{k:row[k] for k in (
                'model','run_id','status','answer','citation_pages','citation_count')},
                'failed':bool(row['error'])})
        return output
    return dict(rankings=rankings, answers=join('rag_results',standard),
                refusals=join('refusal_results',keyed('refusal_questions')))
