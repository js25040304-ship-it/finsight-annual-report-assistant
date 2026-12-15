"""Local latent semantic analysis and per-year reciprocal rank fusion."""
from collections import Counter
from functools import lru_cache
import re

import numpy as np

from src.retrieval import SearchResult, search, tokenize

# Only canonicalize recognized financial expressions. Keep the original query for BM25.
ALIASES = (
    (r'扣非|一次性(?:的)?损益|非经常性', '扣除非经常性损益的净利润'),
    (r'摊薄后?每股|每股摊薄|稀释EPS', '稀释每股收益'),
    (r'经营现金流|做生意收到的钱|经营活动收支', '经营活动现金流入小计 经营活动产生的现金流量净额'),
    (r'收佣金|佣金收入|交易手续费', '手续费及佣金净收入'),
    (r'投资赚|投资回报金额|投出去的钱(?:带来)?(?:多少)?收益', '投资收益'),
    (r'借钱炒股|融资买股|借给客户', '融出资金'),
    (r'股东(?:投进去的钱)?回报率|ROE', '加权平均净资产收益率'),
    (r'技术开发|研发花|研发开销', '研发投入金额 研发投入占营业收入比例'),
    (r'卖基金|基金代销', '天天基金 基金销售'),
    (r'归母净利|赚了多少|赚多少|赚了还是亏|亏了还是赚|挣了多少|赚没赚', '归属于上市公司股东的净利润'),
    (r'营收|营业额', '营业总收入'),
)


def concept(question):
    labels=[label for pattern,label in ALIASES if re.search(pattern,question,re.I)]
    if len(labels)>1 and '赚多少' in question:
        labels=[label for label in labels if label!='归属于上市公司股东的净利润']
    return ' '.join(labels)


def _unit(x):
    return x / np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-8)


@lru_cache(maxsize=1)
def _fit(corpus):
    """Learn a reproducible rank-64 TF-IDF subspace from the actual text."""
    bags=[Counter(t for t in tokenize(text) if t[0].isalpha()) for text in corpus]
    df=Counter(t for b in bags for t in b)
    vocab={t:i for i,t in enumerate(t for t,n in df.most_common(4000) if n>=2)}
    if not vocab:
        return None
    idf=np.log((1+len(bags))/(1+np.array([df[t] for t in vocab])))+1
    matrix=np.zeros((len(bags),len(vocab)),dtype=np.float32)
    for i,bag in enumerate(bags):
        for t,n in bag.items():
            if t in vocab:
                matrix[i,vocab[t]]=n
    matrix=_unit(np.log1p(matrix)*idf.astype(np.float32))
    width=min(80,*matrix.shape)
    sample=np.random.default_rng(42).standard_normal((len(vocab),width),dtype=np.float32)
    q=np.linalg.qr(matrix@sample)[0]
    for _ in range(2):
        q=np.linalg.qr(matrix@(matrix.T@q))[0]
    reduced=q.T@matrix
    _,axes=np.linalg.eigh(reduced@reduced.T)
    basis=_unit(axes[:,-64:].T@reduced).T
    return vocab,idf,basis,_unit(matrix@basis)


def vectors(index,question,years,k):
    chunks=[d['chunk'] for d in index['documents']]
    model=_fit(tuple(c['text'] for c in chunks))
    if model is None:
        return []
    vocab,idf,basis,docs=model
    query=np.zeros(len(vocab))
    for token in tokenize(question):
        if token in vocab:
            query[vocab[token]]+=1
    scores=docs@_unit((np.log1p(query)*idf)@basis)
    return [SearchResult(float(scores[i]),chunks[i]) for i in np.argsort(-scores)
            if scores[i]>=0.32 and chunks[i]['report_year'] in years][:k]


def hybrid_search(index,question,year,top_k=6,*,use_vectors=True):
    if top_k<1:
        return []
    depth=max(20,top_k)
    def lexical(text):
        return search(index,text,years={year},top_k=depth)
    if not re.sub(r'20[0-9]{2}年?|[\s?？。]', '', question):
        return []
    question=re.sub(r'202[45]年?', ' ', question).strip()
    base=lexical(question)
    canonical=concept(question)
    lists=[(1,base)]
    if canonical:
        lists.append((1.25,lexical(canonical)))
    if not any(ranking for _,ranking in lists):
        return []
    if use_vectors:
        dense=vectors(index,canonical or question,{year},depth)
        if dense:
            lists.append((0.65,dense))
    if len(lists)==1:
        return base[:top_k]
    scores=Counter()
    chunks={}
    leader=None
    for weight,ranking in lists:
        if weight<1 and scores:
            leader=scores.most_common(1)[0][0]
        for rank,item in enumerate(ranking,1):
            key=item.chunk['chunk_id']
            chunks[key]=item.chunk
            scores[key]+=weight/(10+rank)
    if leader is not None:
        scores[leader]=max(scores.values())+1e-9
    return [SearchResult(score,chunks[key]) for key,score in scores.most_common(top_k)]


def standalone_terms(question):
    """Only rewrite complete standalone questions, never drop unknown qualifiers."""
    text=re.sub(r'东方财富|202[45]年?|[\s?？,，。]', '',question)
    for pattern,label in ALIASES:
        if not re.search(pattern,text,re.I):
            continue
        rest=re.sub(pattern,'',text,flags=re.I)
        if re.fullmatch(r'(?:请问|公司|客户|以后|还能|能|多少|有|是|金额|余额|如何|怎么样|怎么|变少|进账|拿掉|把|靠|花了|赚多少|的|钱|了|呢|元|亿)*',rest):
            return label
    return ''
