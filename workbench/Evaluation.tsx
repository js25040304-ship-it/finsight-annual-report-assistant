import {useEffect,useRef,useState} from 'react'
import {Download,X} from 'lucide-react'
import reports from './report.json'

const data=reports[2025].evaluation
type Usage={calls:number,prompt:number,completion:number,cached:number|null,missing:number}
type Sample={ms:number,usage?:Usage,route:string}
const samples:Sample[]=[]
export function recordSample(sample:Sample){
 samples.unshift(sample)
 if(samples.length>100)samples.pop()
}
type Grades=Record<string,'yes'|'no'>
const slot='finsight:accuracy:v1'
export function restoreGrades(payload:{answers:{run_id:string,accuracy:string}[]},prior:Grades){
 const restored={...prior}
 let count=0
 for(const row of payload.answers){
  if(data.answers.some(a=>a.run_id===row.run_id)&&(row.accuracy==='yes'||row.accuracy==='no')&&!prior[row.run_id]){
   restored[row.run_id]=row.accuracy;count++
  }
 }
 return {restored,count}
}
function load():Grades{
 try{return JSON.parse(localStorage.getItem(slot)||'{}')||{}}catch{return {}}
}
const methods=['bm25','alias','hybrid'] as const
const labels=['BM25','加入年份清理与口语映射','再加入语义向量']
const pct=(a:number,n:number)=>n?+(100*a/n).toFixed(1)+'%':'待评'
const score=(n:number)=>n?'第 '+n+' 条':'未命中'
const badge=(label:string,value:string,sub:string)=><div><small>{label}</small><b>{value}</b><small>{sub}</small></div>
export function summarize(rows:Sample[],rates:string[]){
 const times=rows.map(r=>r.ms).sort((a,b)=>a-b)
 const known=rows.every(r=>r.usage&&!r.usage.missing)
 const total=(key:keyof Usage)=>rows.reduce((s,r)=>s+(r.usage?.[key]??0),0)
 const prompt=total('prompt'),output=total('completion'),cached=total('cached')
 const valid=rates.every(s=>s.trim()!==''&&Number.isFinite(+s)&&+s>=0)
 const priced=valid&&(+rates[0]===+rates[1]||rows.every(r=>r.usage?.cached!=null))
 const cost=!rows.length?'—':!known?'用量不全':!total('calls')?'¥0':!priced?'待核价':
  '¥'+(((prompt-cached)*+rates[0]+cached*+rates[1]+output*+rates[2])/1e6).toFixed(6)
 const quantile=(q:number)=>times.length?Math.round(times[Math.ceil(q*times.length)-1])+' ms':'—'
 return {cost,p50:quantile(.5),p95:quantile(.95),tokens:known&&rows.length?String(prompt+output):'—',calls:total('calls')}
}

export function Dashboard({links,initial=0}:{links:Record<number,string>,initial?:number}){
 const [tab,setTab]=useState(initial)
 const [set,choose]=useState('C')
 const [year,select]=useState('')
 const [miss,filter]=useState(false)
 const [grades,grade]=useState(load)
 const [message,inform]=useState('')
 const [warning,warn]=useState(false)
 const [rates,price]=useState(['','',''])
 const [runs,update]=useState(()=>samples.slice())
 const totals=summarize(runs,rates)
 const rows=data.rankings.filter(r=>r.id.startsWith(set)&&(!year||r.year===year))
 const shown=rows.filter(r=>!miss||!r.hybrid)
 const reviewed=data.answers.filter(a=>['yes','no'].includes(grades[a.run_id]))
 const correct=reviewed.filter(a=>grades[a.run_id]==='yes').length
 const refs=data.answers.filter(a=>['yes','no'].includes(a.citation_correct))
 const cited=refs.filter(a=>a.citation_correct==='yes').length
 const refused=data.refusals.filter(a=>!a.failed&&a.status===a.expected_status&&a.citation_count==='0').length
 function mark(id:string,value:string){
  const next={...grades}
  if(value==='yes'||value==='no')next[id]=value
  else delete next[id]
  persist(next)
 }
 async function restore(file:File){
  try{
   if(file.size>2_000_000)throw Error()
   const {restored,count}=restoreGrades(JSON.parse(await file.text()),grades)
   persist(restored);inform('已补充 '+count+' 条评分，保留已有评分。')
  }catch{inform('无法读取，请使用本后台导出的 JSON 文件。')}
 }
 function persist(next:Grades){
  grade(next)
  try{localStorage.setItem(slot,JSON.stringify(next));warn(false)}catch{warn(true)}
 }
 function save(){
  const payload={retrieval:shown,answers:data.answers.map(a=>({...a,accuracy:grades[a.run_id]||null})),refusals:data.refusals,runs,rates,totals}
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'}))
  a.download='FinSight-evaluation.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
 }
 return <div className="evalBody">
 <div className="evTabs">{['检索对比','回答复核','拒答检查','耗时与成本'].map((x,i)=><button key={x} aria-pressed={i===tab} onClick={()=>{setTab(i);update(samples.slice())}}>{x}</button>)}
 <button onClick={save} title="当前检索明细、全部历史复核与本页用量"><Download/>导出 JSON</button></div>
 {tab===0&&<>
 <div className="evControls"><select aria-label="样本集" value={set} onChange={e=>choose(e.target.value)}><option value="C">口语开发集</option><option value="Q">标准问题集</option></select>
 <select aria-label="报告年度" value={year} onChange={e=>select(e.target.value)}><option value="">两个年度</option><option>2024</option><option>2025</option></select>
 <span>{rows.length} 组问题与年度 · 检索快照</span></div>
 <div className="evPlot">{methods.map((m,i)=>{
 const n=rows.filter(r=>r[m]>0).length
 return <div key={m}><span>{labels[i]}</span><div><i style={{width:(rows.length?n/rows.length*100:0)+'%'}}/></div><b>{pct(n,rows.length)}</b><small>{n} / {rows.length}</small></div>
 })}</div>
 <p>前五条中出现预设年报页即算命中。跨年问题逐年计数，同页可有多条片段。命中页码仍需核对原文。</p>
 <div className="evControls"><strong>逐题排名 · {shown.length}</strong><label><input type="checkbox" checked={miss} onChange={e=>filter(e.target.checked)}/> 只看混合检索未命中</label></div>
 <div className="evScroll"><table><thead><tr>{['编号','问题','年度','目标页','BM25','加映射','混合'].map(t=><th key={t}>{t}</th>)}</tr></thead>
 <tbody>{shown.map(r=><tr key={r.id+r.year}><td>{r.id}</td><td><details><summary>{r.question}</summary>
 {methods.map((m,i)=><p key={m}>{labels[i]} {r[(m+'_pages') as keyof typeof r]}</p>)}</details></td><td>{r.year}</td><td><a href={links[+r.year]+'#page='+parseInt(r.expected)} target="_blank" rel="noreferrer">{r.expected} ↗</a></td>
 {methods.map(m=><td key={m} className={r[m]?'':'evMiss'}>{score(r[m])}</td>)}</tr>)}</tbody></table></div>
 {!shown.length&&<p>当前筛选范围内没有符合条件的记录。</p>}
 </>}
 {tab===1&&<>
 <div className="evStats">{badge('回答准确率',pct(correct,reviewed.length),correct+' 正确 / '+reviewed.length+' 已复核')}{badge('复核进度',reviewed.length+' / '+data.answers.length,'当前浏览器评分')}{badge('引用正确率',pct(cited,refs.length),cited+' / '+refs.length+' · 历史人工标注')}</div>
 <p>历史问答 · {data.answers[0]?.model}。展开原文核对年份、金额、口径及因果。仅在所有关键结论均有支持时判为正确。评分保存在当前浏览器地址下，重启服务可能更换端口。请先导出 JSON，之后可恢复评分。</p>
 <div className="evControls"><label>恢复评分　<input type="file" accept=".json" onChange={e=>{const f=e.target.files?.[0];if(f)restore(f);e.target.value=''}}/></label><span role="status">{message}</span></div>
 {warning&&<p role="alert">无法写入浏览器存储，请在关闭前导出。</p>}
 {data.answers.map(a=><details className="evCase" key={a.id}><summary>{a.id}　{a.question} · {({yes:'正确',no:'有误'})[grades[a.run_id]]||'待复核'}</summary>
 <p>{a.answer}</p><div className="evRefs">{[...new Set(a.citation_pages.split(';').filter(Boolean))].map(x=>{const [y,p]=x.split(':');return <a key={x} href={links[+y]+'#page='+p} target="_blank" rel="noreferrer">{y} 年第 {p} 页 ↗</a>})}</div>
 <label>事实准确性　<select value={grades[a.run_id]||''} onChange={e=>mark(a.run_id,e.target.value)}><option value="">待复核</option><option value="yes">正确</option><option value="no">有误</option></select></label></details>)}
 </>}
 {tab===2&&<><h3>历史拒答通过率　{pct(refused,data.refusals.length)} · {refused} / {data.refusals.length}</h3>
 <p>仅包含预期应拒答的问题。状态符合预期、无引用且无请求错误才通过。该组无法衡量正常问题被误拒的比例。</p>
 {data.refusals.map(r=><section className="evCase" key={r.id}><strong>{r.id}　{r.question}</strong><p>{r.answer}</p><small>{r.model} · {r.status} · {r.citation_count} 条引用</small></section>)}</>}
 {tab===3&&<>
 <div className="evControls"><strong>本页最近 {runs.length} 次请求</strong><button onClick={()=>update(samples.slice())}>刷新</button><button onClick={()=>{samples.length=0;update([])}}>清空统计</button></div>
 <div className="evStats">{badge('中位耗时',totals.p50,'P95　'+totals.p95)}{badge('Token 合计',totals.tokens,'已记录 API 请求 '+totals.calls+' 次')}{badge('估算费用',totals.cost,'人民币 · 非账单')}</div>
 <p>仅统计本页发往本机服务的问答与检索，最多保留 100 次，刷新页面后清除。耗时从发出请求到读取完整响应，包含失败与重试。纯浏览器回答不计入。</p>
 <div className="evRates">{['输入 · 未命中缓存','输入 · 命中缓存','输出'].map((s,i)=><label key={s}>{s}<input type="number" min="0" step="any" placeholder="元 / 百万 Token" value={rates[i]} onChange={e=>price(rates.map((v,j)=>j===i?e.target.value:v))}/></label>)}</div>
 <p>按同一套单价估算。用量缺失时不估算。缓存拆分未知时仅支持相同输入价。</p>
 {!runs.length?<p>尚未采集。通过 FinSight.command 启动后，在研究助手提交自由问题。</p>:runs.map((r,i)=><div className="evCase" key={i}>{r.route}　{Math.round(r.ms)} ms　{r.usage&&!r.usage.missing?'输入 '+r.usage.prompt+' · 输出 '+r.usage.completion:'用量未知'}</div>)}
 </>}
 </div>
}

export function Evaluation({links,close}:{links:Record<number,string>,close:()=>void}){
 const ref=useRef<HTMLDialogElement>(null)
 useEffect(()=>{ref.current?.showModal()},[])
 return <dialog className="evaluation" ref={ref} onClose={close} aria-label="AI 评测后台">
 <header className="row"><strong>FinSight　/　AI 评测后台</strong><button aria-label="关闭评测后台" onClick={()=>ref.current?.close()}><X/></button></header>
 <Dashboard links={links}/></dialog>
}
