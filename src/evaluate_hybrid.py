"""Run from project root with python -m src.evaluate_hybrid."""
import csv
from pathlib import Path
from src.hybrid import hybrid_search
from src.retrieval import search,load_index


def evaluate(index):
    for path in ['test_questions','colloquial']:
        with open(f'eval/{path}.csv',encoding='utf-8-sig') as f:
            for row in csv.DictReader(f):
                expected={}
                for pair in row['expected_evidence_page'].split(';'):
                    y,p=pair.split(':')
                    a,*b=map(int,p.split('-'))
                    expected.setdefault(int(y),set()).update(range(a,(b or [a])[0]+1))
                for year,pages in expected.items():
                    q=row['question']
                    out=dict(id=row['id'],year=year,question=q)
                    for name,items in [
                        ('bm25',search(index,q,years={year})),
                        ('alias',hybrid_search(index,q,year,5,use_vectors=False)),
                        ('hybrid',hybrid_search(index,q,year,5))]:
                        results=[i.chunk['pdf_page'] for i in items]
                        out[name]=next((n for n,p in enumerate(results,1) if p in pages),0)
                        out[name+'_pages']=' '.join(map(str,results))
                    yield out


if __name__=='__main__':
    rows=list(evaluate(load_index(Path('data/index/bm25_index.json'))))
    with open('eval/hybrid_results.csv','w',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    for group in 'QC':
        batch=[r for r in rows if r['id'].startswith(group)]
        for name in ('bm25','alias','hybrid'):
            print(group,name,len(batch),sum(r[name]==1 for r in batch),sum(r[name]>0 for r in batch))
