import {recordSample} from './Evaluation'
import library from './finance.json'
import {concepts} from './knowledge'
import {currentTurns,historyFor,localAnswer} from './conversation'
import {useEffect,useState,useRef} from 'react'
import {ArrowRight,Printer,Info,X} from 'lucide-react'
import corpus from './corpus.json'
import reports from './report.json'

type Source={year:number,page:number,text:string,id?:string}
export const example='剔除投资收益后，2025年比2024年税前利润增长多少？'
type Item={label:string,before:string,after:string,delta:string,rate:string}
type Review={hits:(Source & {label:string})[],missing:string[],limit:string}
type Note={review?:Review,steps?:string[],table?:Item[],topic?:string,concept?:number,rewrite?:string,metric?:number,context?:string,question:string,answer:string,sources:Source[],mode:string}
export async function readRun(response:Response,onStep:(step:string)=>void){
 if(!response.headers.get('Content-Type')?.includes('application/x-ndjson'))return response.json()
 const reader=response.body!.pipeThrough(new TextDecoderStream()).getReader()
 let pending=''
 let result
 for(;;){
  const {value,done}=await reader.read()
  if(done)break
  const lines=(pending+value).split('\n')
  pending=lines.pop()!
  for(const line of lines){
   const event=JSON.parse(line)
   if(event.error)throw Error('Run failed')
   if(event.step)onStep(event.step)
   if(event.result)result=event.result
  }
 }
 if(pending.trim()||!result)throw Error('Incomplete run')
 return result
}

export function ReviewPanel({review,links}:{review:Review,links:Record<number,string>}){
 return <section className="reviewPanel">
 <strong>补查结果</strong>
 <p>{review.limit}</p>
 {review.missing.length>0&&<><small>本次检索未定位到</small>
 <ul>{review.missing.map(m=><li key={m}>{m}</li>)}</ul></>}
 <details className="evidenceList"><summary>相关线索 · {review.hits.length} 条</summary>
 {review.hits.map((h,i)=><div key={i} className="passage">
 <a href={links[h.year]+'#page='+h.page} target="_blank" rel="noreferrer">{h.label} · {h.year} 年第 {h.page} 页 ↗</a>
 <blockquote>{h.text}</blockquote></div>)}</details>
 </section>
}

export function Calculation({note}:{note:Note}){
 return <>
 {note.table?.length ? <div className="calculation">
 <table><caption>合并利润表 · 亿元</caption>
 <thead><tr>{['项目','2024','2025','增减额','同比'].map(x=><th key={x}>{x}</th>)}</tr></thead>
 <tbody>{note.table.map(r=><tr key={r.label}><th scope="row">{r.label}</th>
 <td>{r.before}</td><td>{r.after}</td><td>{r.delta}</td><td>{r.rate}</td></tr>)}</tbody></table>
 <small>按原始金额计算，展示时四舍五入。</small></div>:null}
 {note.steps?.length ? <details className="evidenceList"><summary>查看执行记录 · {note.steps.length} 步</summary>
 <ol>{note.steps.map((s,i)=><li key={i}>{s}</li>)}</ol></details>:null}
 </>
}
const amount=(i:number,y:2024|2025)=>Number(reports[y].annual[i].values[0].replace(/[,%]/g,''))
const growth=(i:number)=>(amount(i,2025)/amount(i,2024)-1)*100
const money=(v:number)=>(v/1e8).toFixed(2)
const gap=(growth(0)-growth(1)).toFixed(2)

function excerpt(page:number,start:string,end:string):Source{
 const row=corpus.find(c=>c.year===2025&&c.page===page&&c.text.includes(start)&&c.text.includes(end))
 if(!row)throw Error('Missing report passage '+page+start)
 return {...row,text:row.text.slice(row.text.indexOf(start),row.text.indexOf(end,row.text.indexOf(start))+end.length)}
}
const topics=[
 {question:'经营现金流为什么转负？',
 answer:'公司将经营现金流下降主要归因于两项变化：为交易目的持有的金融资产净增加额上升，代理买卖证券收到的现金净额下降。客户结算资金、融出资金和金融资产交易会显著影响现金流，仅凭净额转负无法判断盈利质量变差。',
 sources:[excerpt(17,'经营活动产生的现金流量净额同比减少','现金净额减少。'),excerpt(17,'公司的客户交易结算资金','关联度不高。')]},
 {question:'收入增长主要来自哪里？',
 answer:'按行业看，证券业收入由 84.94 亿元增至 125.35 亿元，约占公司营业总收入增量的 91%。按利润表项目看，手续费及佣金净收入增加约 29.87 亿元。两种口径存在重叠，不能相加。',
 sources:[excerpt(13,'营业总收入合计','47.59%'),excerpt(74,'一、营业总收入','6,112,631,919.02')]},
 {question:'利润增速为什么落后？',
 answer:'合并利润表显示，营业总成本增加约 5.19 亿元，投资收益减少约 5.16 亿元，所得税费用增加约 5.05 亿元。这些项目压低了利润增量。要完整解释增速差，还需考虑上年基数、公允价值变动等其他项目。',
 sources:[excerpt(74,'二、营业总成本','4,253,405,519.87'),excerpt(74,'投资收益（损失','3,165,938,058.90'),excerpt(75,'所得税费用','1,426,393,419.15')]},
 {question:'每股收益和扣非利润如何变化？',
 answer:'2025 年加权平均 ROE 为 14.03%，基本每股收益为 0.7650 元。扣非归母净利润同比增长 '+growth(2).toFixed(2)+'%。净利润增速与 ROE 采用不同分母，不能直接比较。',
 sources:[excerpt(180,'2、净资产收益率及每股收益','0.7647'),excerpt(7,'归属于上市公司股东的扣除','25.94%')]},
 {question:'资产扩张体现在哪些项目？',
 answer:'2025 年末融出资金占总资产的比重由 19.21% 升至 20.58%，货币资金的占比从 33.05% 降至 31.63%。占比下降并不代表余额减少，货币资金余额仍比年初高。',
 sources:[excerpt(18,'货币资金 124','19.21%')]}
]

const orders=[[0,1,2],[1,2],[0],[3],[4]]
export function search(query:string){
 const term=query.trim().replace(/ROE/ig,'加权平均净资产收益率').replace(/营收/g,'营业总收入').replace(/归母净利润/g,'归属于上市公司股东的净利润').replace(/经营现金流/g,'经营活动产生的现金流量净额')
 const terms=term.split(/\s+/).filter(Boolean)
 if(!terms.length)return []
 return [2025,2024].flatMap(year=>corpus.filter(c=>c.year===year&&terms.every(t=>c.text.toLowerCase().includes(t.toLowerCase()))).slice(0,3))
}

function Definition({id,compact=false}:{id:number,compact?:boolean}){
 const m=library.metrics[id]
 const [label,url]=library.references[m.ref as keyof typeof library.references]
 return <div className="definition">
 {!compact&&<div><strong>{m.name}</strong>　{m.meaning}</div>}
 <div className="formula">{m.formula}</div>
 <div>{m.limit}</div>
 <a href={url} target="_blank" rel="noreferrer">{label} ↗</a>
 </div>
}

function Glossary({id,select}:{id:number,select:(i:number,y:2024|2025)=>void}){
 const [chosen,setChosen]=useState(id)
 return <div className="glossary">
 <small>选择指标，查看计算口径与出处</small>
 <select aria-label="选择财务指标" value={chosen} onChange={e=>setChosen(Number(e.target.value))}>
 {library.metrics.map((m,i)=><option key={i} value={i}>{m.name}</option>)}
 </select>
 <Definition id={chosen}/>
 <small>东方财富年报 · 第 7 页</small>
 <div className="examples">{([2024,2025] as const).map(y=>
 <button key={y} onClick={()=>select(chosen,y)}>{y} 年　{reports[y].annual[chosen].values[0]}{chosen===6?'':chosen===4||chosen===5?' 元/股':' 元'}</button>)}</div>
 </div>
}

export function EvidenceList({note,links,select}:{note:Note,links:Record<number,string>,select:(id:number,y:2024|2025)=>void}){
 const pages=new Map<string,Source[]>()
 for(const s of note.sources){
  const key=s.year+'-'+s.page
  const list=pages.get(key)??[]
  if(!list.some(x=>x.text===s.text))list.push(s)
  pages.set(key,list)
 }
 const linked=concepts(note.context||note.question).ids
 return <>
 {note.concept!==undefined?<Definition id={note.concept} compact/>:
 pages.size>0&&linked.slice(0,3).map(id=><details key={id} className="evidenceList">
 <summary>指标释义 · {library.metrics[id].name}</summary><Definition id={id}/></details>)}
 {note.metric!==undefined&&note.sources.map(s=><button key={s.year} className="cite pinpoint" onClick={()=>select(note.metric!,s.year as 2024|2025)}>定位 {s.year} 年原表</button>)}
 {pages.size>0&&<details className="evidenceList" open={note.mode==='原文检索'||note.mode==='混合检索'}>
 <summary>{note.table?'核对年报数据':'查看年报原文'} · {pages.size} 页</summary>
 {Array.from(pages.entries()).map(([key,rows])=>{
   const s=rows[0]
   return <div className="passage" key={key}>
    <a href={links[s.year]+'#page='+s.page} target="_blank" rel="noreferrer">{s.year} 年报 · 第 {s.page} 页 ↗</a>
    {rows.map((r,i)=><blockquote key={i}>{r.text}</blockquote>)}
   </div>
 })}
 </details>}
 </>
}

export type Panel='ai'|'dictionary'|'source'|null
type Selection=(i:number,y:2024|2025)=>void
export function InfoButton({id,show}:{id:number,show:()=>void}){
 const m=library.metrics[id]
 return <button className="infoLink" aria-label={'查看'+m.name+'释义'} onClick={show}>
  <Info/><span className="shortMeaning" role="tooltip">{m.meaning}</span>
 </button>
}
export function Overview({group,select}:{group:number,select:Selection}){
 function printBrief(){
  const collapsed=Array.from(document.querySelectorAll<HTMLDetailsElement>('.brief details:not([open])'))
  collapsed.forEach(el=>el.open=true)
  window.addEventListener('afterprint',()=>collapsed.forEach(el=>el.open=false),{once:true})
  window.print()
 }
 function metric(i:number,text:string,y:2024|2025=2025){
  return <button className="cite" onClick={()=>select(i,y)}>{text}</button>
 }
 const summaries=[
  <>2025 年营业总收入增长 {metric(0,growth(0).toFixed(2)+'%')}，归母净利润增长 {metric(1,growth(1).toFixed(2)+'%')}，两者相差 {gap} 个百分点。经营现金流净额从 {metric(3,money(amount(3,2024))+' 亿元',2024)} 降至 {metric(3,money(amount(3,2025))+' 亿元')}。</>,
  <>归母净利润增长 {metric(1,growth(1).toFixed(2)+'%')}，扣非归母净利润增长 {metric(2,growth(2).toFixed(2)+'%')}。两项利润增速接近，均低于营业总收入增速。</>,
  <>经营现金流净额同比减少 {metric(3,money(amount(3,2024)-amount(3,2025))+' 亿元')}。第三季度净流出最大，需结合证券业务的资金流动理解。</>,
  <>加权平均 ROE 从 {metric(6,'12.64%',2024)} 升至 {metric(6,'14.03%')}，提高 1.39 个百分点。基本每股收益增长 {metric(4,growth(4).toFixed(2)+'%')}。</>,
  <>年末总资产增长 {metric(7,growth(7).toFixed(2)+'%')}，归母净资产增长 {metric(8,growth(8).toFixed(2)+'%')}。资产扩张快于归母净资产增长。</>
 ]
 return <section className="brief">
 <div className="row"><h3>研究摘要</h3><button className="print" onClick={printBrief}><Printer/>打印 / PDF</button></div>
 <p>{summaries[group]}</p>
 <small>据两份年报第 7 页计算 · 点击数字核验</small>
 </section>
}
type ToolProps={id:number,group:number,theme:string,term:number,quarter:number,year:number,
 panel:Panel,close:()=>void,select:Selection,links:Record<number,string>}
export function Research({id,group,theme,term,quarter,year,panel,close,select,links}:ToolProps){
 const [progress,setProgress]=useState('')
 const [hybrid,setHybrid]=useState(false)
 const [oldServer,setOldServer]=useState(false)
 const [outdated,setOutdated]=useState(false)
 const [live,setLive]=useState(false),[busy,setBusy]=useState(false)
 const [query,setQuery]=useState(''),[notes,setNotes]=useState<Note[]>([])
 const [error,setError]=useState('')
 useEffect(()=>{
  if(location.hostname==='127.0.0.1')fetch('/status').then(r=>r.json()).then(x=>{
    setHybrid(x.hybrid===true)
    setOldServer(!x.hybrid)
    setOutdated(x.historyLimit!==6)
    setLive(x.available===true&&x.historyLimit===6)
  }).catch(()=>{})
 },[])
 const rail=useRef<HTMLDivElement>(null)
 useEffect(()=>{
  if(panel==='ai'||panel==='dictionary'){
   rail.current?.scrollTo(0,0)
   rail.current?.querySelector<HTMLElement>(panel==='ai'?'input':'select')?.focus({preventScroll:true})
  }
 },[panel,term,group])
 const topic=theme+' · '+library.metrics[id].name+(quarter<0?'':' · '+year+' Q'+(quarter+1))
 function add(note:Note){
  setError('');setNotes(prev=>[{...note,topic},...prev])
 }
 async function submit(question=query.trim()){
  if(!question||busy)return
  setError('')
  const prior=currentTurns(notes,topic)
  if(id===3&&quarter<0&&/^(那)?(为啥|为什么|怎么)(会)?(突然)?(变成负数|变负|转负)(了)?[呢吗?？。]*$/.test(question)){
   add({...topics[0],question,context:'东方财富2025年经营现金流净额为何转负',mode:'年报解读'})
   setQuery('');return
  }
  const taxQuestion=/^(东方财富)?(202[45]年)?(剔除|不算|扣除|去掉)投资收益后[，,]?的?(202[45]年)?(税后利润|归母净利润|净利润)(是|还剩|为|有)?多少(元|亿|亿元)?[？?]?$/.test(question)
  if(!live&&(question===example||taxQuestion)){
   const result=reports[2025].example
   const answer=taxQuestion&&result.status==='answered'?'无法可靠计算所问的税后金额。以下仅作税前对照。\n'+result.answer:result.answer
   add({...result,question,answer,mode:result.status==='answered'?'离线预计算 · 税前情景':'核验未通过'})
   setQuery('');return
  }
  const fact=question===example?null:localAnswer(question,prior)
  if(fact){
   add({...fact,question})
   setQuery('');return
  }
  if(!live&&hybrid){
   const started=performance.now()
   setProgress('正在本地检索年报…');setBusy(true)
   try{
    const response=await fetch('/search',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question}),signal:AbortSignal.timeout(15000)})
    if(!response.ok)throw Error()
    const sources=await response.json()
    recordSample({ms:performance.now()-started,route:'本地检索',usage:{calls:0,prompt:0,completion:0,cached:0,missing:0}})
    add({question,sources,mode:'混合检索',answer:sources.length?'以下是相关段落，每年最多五条。请核对报表范围和金额。':'未找到相关段落，请检查年份或换个关键词。'})
    setQuery('');return
   }catch{recordSample({ms:performance.now()-started,route:'检索失败'});setHybrid(false)}
   finally{setBusy(false)}
  }
  if(!live){
   const sources=search(question)
   add({question,sources,mode:'原文检索',answer:sources.length?'已列出匹配片段，按年份各展示最多三条。':'未找到匹配原文，试试更短的关键词。'})
   setQuery('');return
  }
  const started=performance.now()
  setProgress('');setBusy(true)
  try{
   const response=await fetch('/ask',{method:'POST',headers:{Accept:'application/x-ndjson','Content-Type':'application/json'},body:JSON.stringify({question,history:historyFor(prior),topic}),signal:AbortSignal.timeout(265000)})
   if(!response.ok)throw Error()
   const result=await readRun(response,setProgress)
   recordSample({ms:performance.now()-started,route:result.mode||result.status,usage:result.usage})
   const mode=result.status==='answered'?(result.mode||'AI 分析')+' · 请核对引文'
     :result.status==='insufficient_evidence'?'证据不足':result.mode
   const rewrite=result.years&&result.context!==question?result.context:undefined
   add({question,answer:result.answer,sources:result.sources,context:result.context,review:result.review,steps:result.steps,table:result.table,mode,rewrite})
   setQuery('')
  }catch{recordSample({ms:performance.now()-started,route:'问答失败'});setError('暂时无法生成回答。问题已保留，请检查模型服务或改用原文检索。')}
  finally{setBusy(false)}
 }
 return <div ref={rail} className="toolRail" role="complementary" hidden={panel!=='ai'&&panel!=='dictionary'}>
 <header className="row">{panel==='dictionary'?'指标词典':'AI 研究助手'}<button aria-label="关闭研究工具" onClick={close}><X/></button></header>
 <div className="toolBody" hidden={panel!=='dictionary'}>
 <Glossary key={term} id={term} select={select}/>
 </div>
 <section className="brief toolBody" hidden={panel!=='ai'}>
 <small>当前研读</small><strong className="currentTopic">{topic}</strong>
 <div className="questions">{orders[group].map(i=><button key={i} disabled={busy} onClick={()=>add({...topics[i],mode:'年报解读'})}>{topics[i].question}<ArrowRight/></button>)}</div>
 <button className="scenario" disabled={busy} onClick={()=>submit(example)}>测算 · 剔除投资收益后，税前利润增长多少？</button>
 {busy&&<small role="status">{progress||'正在连接研读服务…'}</small>}
 <form onSubmit={e=>{e.preventDefault();submit()}}>
 <input maxLength={300} value={query} onChange={e=>setQuery(e.target.value)} disabled={busy} aria-label={live?'研究问题':'检索关键词'} placeholder={live?'向两份年报提问…':'问指标或搜原文，例如「ROE 怎么算」'}/>
 <button disabled={busy||!query.trim()}>{busy?'正在研读…':live?'提问':'检索'}</button>
 </form>
 <small className="hint">{outdated?'仍在使用旧服务。请在终端按 Control+C，再重新运行 FinSight.command 开启多轮追问。':live?'指标释义、常用数据和盈利分析在本地处理，其他问题、当前主题、同主题最近六轮问题摘要和相关原文会发送至 DeepSeek':hybrid?'本地混合检索 · 按年度查找年报原文，无需 API。':'离线模式 · 使用 FinSight.command 启动并配置 DeepSeek 后可自由提问'}</small>
 {oldServer&&live&&<div><small>请重启 FinSight.command，启用混合检索。</small></div>}
 {error&&<div role="alert">{error} <button onClick={()=>setLive(false)}>切换检索</button></div>}
 <div aria-live="polite">{notes.map((n,k)=><details key={notes.length-k} open={k===0}>
 <summary>{n.question} <small>{n.mode}</small></summary>
 {n.topic&&<small className="noteTopic">{n.topic}</small>}
 {n.rewrite&&<small>本次研读 · {n.rewrite}</small>}
 <p style={{whiteSpace:"pre-line"}}>{n.answer}</p>
 <Calculation note={n}/>
 {n.review&&<ReviewPanel review={n.review} links={links}/>}
 <EvidenceList note={n} links={links} select={select}/>
 </details>)}</div>
 {notes.length>0&&<button className="reset" disabled={busy} onClick={()=>setNotes([])}>清空研究记录</button>}
 </section></div>
}
