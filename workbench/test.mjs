import {build} from 'esbuild'
import {createRequire} from 'node:module'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import assert from 'node:assert/strict'
const require=createRequire(import.meta.url)
const result=await build({entryPoints:['App.tsx'],platform:'node',packages:'external',bundle:true,jsx:'automatic',write:false})
const mod={exports:{}}
new Function('module','require',result.outputFiles[0].text)(mod,require)
const {App,groups}=mod.exports
const render=props=>renderToStaticMarkup(createElement(App,props))
const home=render({})
for(const label of ['160.68','120.85','+38.46%','+25.75%','+1.39 个百分点','由正转负'])assert.ok(home.includes(label),label)
assert.ok(!render({expanded:false}).includes('<aside'))
const exactTable=render({initialExact:true}).split('<tbody>')[1].split('</tbody>')[0]
for(const v of ['16,067,741,039.51','-10,222,245,645.14','0.7650','14.03','元/股'])assert.ok(exactTable.includes(v),v)
const reports=require('./report.json')
let n=0
for(const [initialGroup,group] of groups.entries()){
 for(const initialId of group.ids){
  for(const initialYear of [2024,2025]){
   for(const initialQuarter of initialId<4?[-1,0,1,2,3]:[-1]){
    const html=render({initialGroup,initialId,initialYear,initialQuarter})
    const entry=reports[initialYear][initialQuarter<0?'annual':'quarters'][initialId]
    const aside=html.split('<aside>')[1].split('</aside>')[0]
    assert.ok(aside.includes(entry.values[Math.max(initialQuarter,0)]))
    const report=reports[initialYear]
    const [x,y,x2,y2]=entry.boxes[Math.max(initialQuarter,0)]
    assert.ok(x>0&&x<x2&&x2<report.width&&y>=entry.top&&y2<=entry.bottom)
    const position=[['top',y/report.height],['left',x/report.width],['width',(x2-x)/report.width],['height',(y2-y)/report.height]]
    assert.ok(aside.includes('<mark style="'+position.map(([key,v])=>key+':'+v*100+'%').join(';')+'"'))
    assert.doesNotMatch(html.replace(/data:image[^"]+/g,""),/NaN|Infinity|undefined/)
    n++
   }
  }
 }
}
console.log(n,'report states passed')
assert.ok(home.includes('研究摘要')&&home.includes('经营现金流为什么转负'))
assert.ok(home.includes('12.71 个百分点'))
const research=await build({entryPoints:['Research.tsx'],platform:'node',packages:'external',bundle:true,jsx:'automatic',write:false})
const notes={exports:{}}
new Function('module','require',research.outputFiles[0].text)(notes,require)
const {search}=notes.exports
assert.deepEqual(search('  '),[])
assert.ok(search('ROE').some(s=>s.page===7))
assert.ok(search('代理买卖证券收到的现金净额减少').some(s=>s.year===2025&&s.page===17))
const facts=await build({entryPoints:['facts.ts'],platform:'node',bundle:true,write:false})
const api={exports:{}}
new Function('module','require',facts.outputFiles[0].text)(api,require)
const {lookup}=api.exports
for(const q of ['2024年赚了多少钱','**2024年赚了多少钱&#x20;**','东方财富2024年一共赚了多少钱？','请问2024年东方财富净赚多少','24年净利润是多少']){
 const result=lookup(q)
 assert.ok(result?.answer.includes('归母净利润为 96.10 亿元'),q)
 assert.equal(result.sources.length,1)
 assert.equal(result.sources[0].page,7)
 assert.ok(result.sources[0].text.includes('9,610,120,743.64'))
}
assert.ok(lookup('那2025年呢？',1).answer.includes('120.85'))
assert.ok(lookup('去年赚了多少',undefined,2026).answer.includes('120.85'))
assert.equal(lookup('2024年和2025年赚了多少钱').sources.length,2)
assert.ok(lookup('2024年营收多少').answer.includes('116.04'))
assert.ok(lookup('2024年ROE是多少').answer.includes('12.64%'))
assert.ok(lookup('2024年扣非净利润多少').answer.includes('92.53'))
for(const q of ['2024年第一季度赚了多少钱','同花顺2024年赚了多少钱','2027年赚了多少钱','2024年赚了多少钱，为什么','2024年少赚了多少','2024年投资亏了多少','2024年利润是增长还是下降','2024年股票赚了还是亏了'])assert.equal(lookup(q),undefined,q)
for(const q of ['2024是赚了还是亏了','**2024是赚了还是亏了&#x20;**','2024年亏了多少钱','东方财富2024年是盈利还是亏损？','24年有没有赚钱','2024年赔钱了吗','2024年盈亏情况如何','2024亏没亏','2024年净利润是正的还是负的']){
 const fact=lookup(q)
 assert.ok(fact?.answer.includes('东方财富盈利，归母净利润为 96.10 亿元'),q)
 assert.deepEqual(fact.sources.map(s=>[s.year,s.page]),[[2024,7]])
}
assert.ok(lookup('2024年扣非后赚了还是亏了').answer.includes('扣非口径盈利'))
assert.ok(lookup('那2025年呢',1).answer.includes('盈利，归母净利润为 120.85'))
assert.deepEqual([-1,0,1].map(api.exports.profitDirection),['亏损','盈亏平衡','盈利'])
console.log(lookup('2024是赚了还是亏了').answer)
console.log('Financial lookup tests passed')
const earningsModule=await build({entryPoints:['earnings.ts'],platform:'node',bundle:true,write:false})
const earningsAPI={exports:{}}
new Function('module','require',earningsModule.outputFiles[0].text)(earningsAPI,require)
const {earnings}=earningsAPI.exports
for(const q of ['为什么2025赚了','**为什么2025赚了&#x20;**','东方财富2025年靠什么赚钱','为啥2025年盈利了','为什么2025亏了']){
 const note=earnings(q,'2024年归母净利润')
 assert.ok(note?.answer.includes('120.85'),q)
 assert.ok(note.answer.includes('91.00'))
 assert.deepEqual(note.sources.map(x=>[x.year,x.page]),[[2025,74],[2025,75]])
}
assert.ok(earnings('为什么','2024年归母净利润').answer.includes('96.10'))
assert.ok(earnings('2025年净利润为什么增长').answer.includes('24.74'))
for(const q of ['同花顺为什么2025赚了','为什么2025年Q1赚了','为什么2027赚了','为什么2025年现金流下降'])assert.equal(earnings(q),undefined)
console.log(earnings('为什么2025赚了').answer)
const convo=await build({entryPoints:['conversation.ts'],platform:'node',bundle:true,write:false})
const turns={exports:{}}
new Function('module','require',convo.outputFiles[0].text)(turns,require)
const {localAnswer,historyFor}=turns.exports
const dialogTurns=[]
for(const [q,expected] of [['2024年赚了多少钱','96.10'],['那25年呢？','120.85'],['为什么多了这么多？','24.74']]){
 const result=localAnswer(q,dialogTurns)
 assert.ok(result?.answer.includes(expected),q)
 dialogTurns.unshift({...result,question:q})
}
assert.deepEqual(historyFor(dialogTurns),['2024年归母净利润','2025年归母净利润','2025年与2024年归母净利润增长原因'])
for(const q of ['那如果不算投资收益呢？','剔除投资收益后呢','如果去掉投资收益的话']){
 const note=localAnswer(q,dialogTurns)
 assert.match(note.answer,/归母净利润.*税前利润/)
 assert.equal(note.table[2].rate,'44.41%')
 assert.deepEqual(note.sources.map(s=>s.page),[74,75,74,75])
}
assert.equal(localAnswer('那如果不算投资收益呢？',[]),undefined)
assert.equal(localAnswer('那如果不算投资收益呢？',dialogTurns.slice(1)),undefined)
assert.equal(localAnswer('不算投资收益后每股收益呢？',dialogTurns),undefined)
const scoped=dialogTurns.map((n,i)=>({...n,topic:i===1?'现金流':'盈利'}))
assert.deepEqual(turns.exports.currentTurns(scoped,'现金流'),[])
assert.deepEqual(historyFor(turns.exports.currentTurns(scoped,'盈利')),['2025年与2024年归母净利润增长原因'])
assert.equal(localAnswer('为什么多了这么多？',[]),undefined)
assert.deepEqual(historyFor(Array.from({length:9},(_,i)=>({question:String(i)}))),['5','4','3','2','1','0'])
console.log('Conversation tests passed')
const evidence=renderToStaticMarkup(createElement(notes.exports.EvidenceList,{
 note:{question:'为什么',context:'稀释每股收益比较',sources:[
  {year:2025,page:7,text:'第一行'},{year:2025,page:7,text:'第二行'},
  {year:2025,page:7,text:'第二行'},{year:2024,page:7,text:'上年数据'}]},
 links:{2024:'a',2025:'b'},select:()=>{}
}))
assert.match(evidence,/查看年报原文 · 2 页/)
assert.equal(evidence.split('第二行').length,2)
assert.match(evidence,/会计准则第 34 号/)
assert.doesNotMatch(evidence,/ open=/)
const dictionary=require('./finance.json')
assert.equal(dictionary.metrics.length,9)
for(const m of dictionary.metrics){
 const note=localAnswer('什么是'+m.name+'？',[])
 assert.equal(note?.answer,m.meaning,m.name)
 assert.equal(note.sources.length,0)
 assert.match(dictionary.references[m.ref][1],/^https:\/\/[a-z]+\.(mof|csrc)\.gov\.cn\//)
 assert.ok(home.includes(m.name))
}
assert.equal(localAnswer('ROE 怎么算？',[]).concept,6)
assert.equal(localAnswer('这个指标怎么算？',[{context:'稀释每股收益'}]).concept,5)
const first=localAnswer('2025跟2024年的稀释每股收益是多少？怎么解释这两个数字 ',[])
assert.equal(first.metric,5)
const next=localAnswer('那为什么2025年的比2024年的高 ',[first])
for(const value of ['0.7647','0.6086','0.1561','0.1563','0.0002','25.65%'])assert.ok(next.answer.includes(value))
assert.equal(next.sources.length,2)
assert.equal(localAnswer('为什么同花顺2025年稀释每股收益比2024年高',[first]),undefined)
assert.equal(localAnswer('那为什么2025年的比2024年的高',[]),undefined)
console.log('Glossary and EPS tests passed')
for(const [initialGroup,group] of groups.entries()){
 for(const initialPanel of ['ai','dictionary','source',null]){
  const output=render({initialGroup,initialPanel})
  const main=output.split('<main>')[1].split('</main>')[0]
  assert.ok(main.includes('研究摘要')&&main.includes('询问 AI'))
  assert.doesNotMatch(main,/<form|<select|class="questions"/)
  assert.equal(output.split('<form').length,2)
  assert.equal(output.split('<select').length,2)
  assert.equal(output.includes('<aside>'),initialPanel==='source')
  assert.equal(output.includes('class="brief toolBody" hidden=""'),initialPanel!=='ai')
  assert.equal(output.includes('class="toolBody" hidden=""'),initialPanel!=='dictionary')
  assert.ok(output.includes('class="currentTopic">'+group.label+' · '))
  assert.ok(main.includes('role="tooltip"'))
 }
}
console.log('5 themes × 4 panel states passed')

const {readRun,Calculation}=notes.exports
const offline=reports[2025].example
assert.equal(offline.table[2].rate,'44.41%')
const table=renderToStaticMarkup(createElement(Calculation,{note:offline}))
assert.match(table,/34.96/)
assert.doesNotMatch(table,/执行记录/)
const headers={'Content-Type':'application/x-ndjson'}
const bytes=new TextEncoder().encode('{"step":"核对"}\n{"result":{"status":"answered"}}\n')
const steps=[]
const frames=new ReadableStream({start(c){for(const b of bytes)c.enqueue(Uint8Array.of(b));c.close()}})
assert.equal((await readRun(new Response(frames,{headers}),s=>steps.push(s))).status,'answered')
assert.deepEqual(steps,['核对'])
for(const msg of ['{"error":true}\n','{"step":"开始"}\n']){
 await assert.rejects(readRun(new Response(msg,{headers}),()=>{}))
}
assert.equal((await readRun(Response.json({status:'legacy'}),()=>{})).status,'legacy')
console.log('Calculation and streamed progress tests passed')

for(const [note,pages] of [[next,[52,53]],[offline,[139,141,142,143]]]){
 assert.deepEqual(note.review.hits.map(h=>h.page),pages)
 const reviewHTML=renderToStaticMarkup(createElement(notes.exports.ReviewPanel,{
   review:note.review,links:{2024:'a.pdf',2025:'b.pdf'}}))
 assert.match(reviewHTML,/本次检索未定位到/)
 for(const page of pages)assert.ok(reviewHTML.includes('#page='+page+'"'))
}
console.log('Evidence review panels passed')

const dashboard=await build({entryPoints:['Evaluation.tsx'],platform:'node',packages:'external',bundle:true,jsx:'automatic',write:false})
const ev={exports:{}}
new Function('module','require',dashboard.outputFiles[0].text)(ev,require)
const {Dashboard,summarize,restoreGrades}=ev.exports
assert.ok(home.includes('AI 评测后台'))
for(const [initial,checks] of [['35.7%','92.9%','C09','未命中'],['待评','0 / 10','恢复评分','2025 年第 9 页'],['100%','3 / 3','火星'],['尚未采集','中位耗时','估算费用']].entries()){
 const html=renderToStaticMarkup(createElement(Dashboard,{initial,links:{2024:'a.pdf',2025:'b.pdf'}}))
 for(const key of checks)assert.ok(html.includes(key),key)
}
const ids=reports[2025].evaluation.answers.map(a=>a.run_id)
assert.deepEqual(restoreGrades({answers:[{run_id:ids[0],accuracy:'yes'},{run_id:ids[1],accuracy:'no'},{run_id:'invalid',accuracy:'yes'}]},{[ids[0]]:'no'}),{restored:{[ids[0]]:'no',[ids[1]]:'no'},count:1})
const usage={calls:2,prompt:1000,completion:200,cached:400,missing:0}
const rates=['2','1','5']
assert.equal(summarize([{ms:111,usage}],rates).cost,'¥0.002600')
assert.equal(summarize([{ms:111,usage}],['','','']).cost,'待核价')
assert.equal(summarize([{ms:111,usage:{...usage,cached:null}}],rates).cost,'待核价')
assert.equal(summarize([{ms:111,usage:{...usage,missing:1}}],rates).cost,'用量不全')
assert.equal(summarize([{ms:111}],rates).tokens,'—')
assert.equal(summarize([],rates).cost,'—')
const summary=summarize([7,2,18,4,11].map(ms=>({ms,usage})),rates)
assert.equal(summary.p50,'7 ms')
assert.equal(summary.p95,'18 ms')
console.log('Dashboard views, scoring and usage tests passed')
