import {Evaluation} from './Evaluation'
import {Research,Overview,InfoButton,Panel} from './Research'

import {useState, useRef, useEffect} from 'react'
import {MessageSquareText,BookOpenText,PanelsTopLeft,ChartNoAxesCombined,Layers,Wallet,Landmark,FileText,Download,PanelRight,ArrowUpRight,Maximize2,X,BookOpen,ChevronRight,Menu,CheckCheck,ChartColumn,ChartLine} from 'lucide-react'
import reports from './report.json'

const years=[2024,2025] as const
type Year=typeof years[number]
const links={2024:'https://static.cninfo.com.cn/finalpage/2025-03-15/1222806709.PDF',2025:'https://pdf.dfcfw.com/pdf/H2_AN202603191820652057_1.PDF'}
const names=['营业总收入','归母净利润','扣非归母净利润','经营现金流净额','基本每股收益','稀释每股收益','加权平均 ROE','资产总额','归母净资产']
export const groups=[
 {label:'财务概览',icon:PanelsTopLeft,ids:[0,1,6,2,3,4,5,7,8]},
 {label:'盈利表现',icon:ChartNoAxesCombined,ids:[1,2,0]},
 {label:'现金流量',icon:Wallet,ids:[3]},
 {label:'每股收益与回报',icon:Layers,ids:[4,5,6]},
 {label:'资产规模',icon:Landmark,ids:[7,8]}]
const unit=(i:number)=>i===6?'%':i===4||i===5?'元/股':'亿元'
const number=(s:string)=>Number(s.replace(/[,％%]/g,''))
const scale=(i:number)=>unit(i)==='亿元'?1e8:1
const fmt=(i:number,n:number)=>(n/scale(i)).toFixed(scale(i)===1&&i!==6?4:2)
const raw=(i:number,y:Year)=>reports[y].annual[i].values[0]
const value=(i:number,y:Year)=>fmt(i,number(raw(i,y)))
function change(i:number){
 const a=number(raw(i,2024)), b=number(raw(i,2025))
 if(i===6)return (b>=a?'+':'')+(b-a).toFixed(2)+' 个百分点'
 if(b<0&&a>0)return '由正转负'
 if(b>0&&a<0)return '由负转正'
 if(!a)return '—'
 return (b>=a?'+':'')+((b-a)/Math.abs(a)*100).toFixed(2)+'%'
}
function download(ids:number[]){
 const rows=[['指标','2024 年','2025 年','同比变化'],...ids.map(i=>[reports[2025].annual[i].name,...years.map(y=>raw(i,y).replaceAll(',','')),change(i)]),...years.map(y=>['来源',links[y]+'#page=7'])]
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob(['\ufeff'+rows.map(r=>r.join(',')).join('\r\n')],{type:'text/csv'}))
 a.download='东方财富-年度对比.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}

function Chart({id,year,quarter,pick}:{id:number,year:Year,quarter:number,pick:(y:Year,q:number)=>void}){
 const [line,setLine]=useState(false)
 const quarterly=id<4
 const data=quarterly?[0,1,2,3].map(q=>years.map(y=>number(reports[y].quarters[id].values[q]))):years.map(y=>[number(raw(id,y))])
 const values=data.flat().map(n=>n/scale(id))
 const range=Math.max(...values,0)-Math.min(...values,0)
 const base=10**Math.floor(Math.log10(range/4))
 const step=base*([1,1.5,2,2.5,3,4,5,6,8,10].find(n=>n*base>=range/4)??10)
 const max=Math.ceil(Math.max(...values,0)/step),min=Math.floor(Math.min(...values,0)/step)
 const pos=(v:number)=>100*(max-v/scale(id)/step)/(max-min)
 return <section className="chart">
 <div className="row"><h3>{names[id]}{quarterly?'季度走势':'年度对比'}</h3><div className="toggle">{[ChartColumn,ChartLine].map((Icon,i)=><button key={i} aria-label={i?'折线图':'柱状图'} aria-pressed={line===!!i} onClick={()=>setLine(!!i)}><Icon/></button>)}</div></div>
 <div className="row legend"><span>单位 · {unit(id)}</span>{quarterly&&<span><i/>2024 年 <i/>2025 年</span>}</div>
 <div className="plot">
 {Array.from({length:max-min+1},(_,k)=><div className={k===max?'grid zero':'grid'} key={k} style={{top:k*100/(max-min)+'%'}}><span>{+((max-k)*step).toFixed(5)}</span></div>)}
 {line&&<svg viewBox="0 0 100 100" preserveAspectRatio="none">{data[0].map((_,j)=><polyline key={j} fill="none" stroke={quarterly&&!j?'var(--prior)':'var(--series)'} strokeWidth="2.5" vectorEffect="non-scaling-stroke" points={data.map((a,k)=>[(k+.5)*100/data.length,pos(a[j])].join(',')).join(' ')}/>)}</svg>}
 {data.map((pair,k)=><div className={k===0?'cluster first':'cluster'} key={k}><span>{quarterly?'Q'+(k+1):years[k]+' 年'}</span>{pair.map((v,j)=>{
 const y=years[quarterly?j:k], label=y+' 年 '+(quarterly?'Q'+(k+1)+' · ':'')+fmt(id,v)+' '+unit(id)
 return <button key={j} aria-pressed={year===y && (quarterly?k===quarter:quarter===-1)} aria-label={label} data-tip={label} className={(line?'dot ':'bar ')+(y===2024?'old':'')} style={{top:(line?pos(v):Math.min(pos(0),pos(v)))+'%',height:line?12:Math.abs(pos(v)-pos(0))+'%'}} onClick={()=>pick(y,quarterly?k:-1)}/>
 })}</div>)}
 </div></section>
}

export function App({initialGroup=0, initialId=groups[initialGroup].ids[0], initialYear=2025 as Year, initialQuarter=-1, expanded=true, initialExact=false, initialPanel=expanded?'source' as Panel:null}){
 const [group,setGroup]=useState(initialGroup),[id,setId]=useState(initialId),[year,setYear]=useState<Year>(initialYear),[quarter,setQuarter]=useState(initialQuarter)
 const [panel,setPanel]=useState<Panel>(initialPanel)
 const [evaluating,evaluate]=useState(false)
 const [menu,setMenu]=useState(false)
 const [term,setTerm]=useState(initialId)
 const open=panel==='source'
 function tool(next:Panel,index=id){
  setMenu(false);setTerm(index);setPanel(next)
 }
 function info(i:number){
  return <InfoButton id={i} show={()=>tool('dictionary',i)}/>
 }
 const [exact,setExact]=useState(initialExact)
 const dialog=useRef<HTMLDialogElement>(null)
 const {label,ids}=groups[group],report=reports[year]
 const entry=quarter<0?report.annual[id]:report.quarters[id]
 function select(i:number,y:Year=2025,q=-1){
  setId(i);setYear(y);setQuarter(q);tool('source',i)
 }
 useEffect(()=>{function close(e:KeyboardEvent){if(e.key==='Escape'&&!document.querySelector('dialog[open]')){setPanel(null);setMenu(false)}}
 window.addEventListener('keydown',close);return ()=>window.removeEventListener('keydown',close)},[])
 const [left,top,right,bottom]=entry.boxes[Math.max(quarter,0)]
 const bounds={
  top:top/report.height*100+'%',left:left/report.width*100+'%',
  width:(right-left)/report.width*100+'%',height:(bottom-top)/report.height*100+'%'
 }
 const paper=<div className="paper"><img src={report.image} alt={year+' 年年报第 7 页'}/><mark style={bounds}/></div>
 return <div className={'layout '+(panel?'show':'')}>
 {menu&&<button className="shade" aria-label="收起菜单" onClick={()=>setMenu(false)}/>}
 <nav className={menu?'visible':''}>
 <div className="brand"><b><i/><i/><i/></b>FinSight</div>
 <div className="company">东方财富<small>300059 · 深交所</small></div>
 <small>研究主题</small>
 {groups.map(({label,icon:Icon,ids},g)=><button key={g} className={g===group?'active':''} onClick={()=>{setGroup(g);setId(ids[0]);setTerm(ids[0]);setYear(2025);setQuarter(-1);setMenu(false);window.scrollTo(0,0)}}><Icon/>{label}</button>)}
 <small>研究工具</small>
 <button className={panel==='ai'?'active':''} onClick={()=>tool('ai')}><MessageSquareText/>AI 研究助手</button>
 <button className={panel==='dictionary'?'active':''} onClick={()=>tool('dictionary')}><BookOpenText/>指标词典</button>
 <button onClick={()=>{setMenu(false);evaluate(true)}}><ChartNoAxesCombined/>AI 评测后台</button>
 <small>报告原文</small>
 {[...years].reverse().map(y=><button key={y} onClick={()=>select(id,y)}><FileText/>{y} 年年度报告</button>)}
 <footer>FinSight <small>© 胡莺心</small></footer>
 </nav>
 <main>
 <header className="row"><div><button className="mobile" aria-label="菜单" onClick={()=>setMenu(true)}><Menu/></button>年报研读 <ChevronRight/> <strong>东方财富</strong></div>
 <div><button className="askTool" aria-pressed={panel==='ai'} onClick={()=>tool(panel==='ai'?null:'ai')}><MessageSquareText/>询问 AI</button>
 <button aria-label="导出 CSV" onClick={()=>download(ids)}><Download/><span className="exportName">导出 CSV</span></button><button aria-label="原文核验" aria-pressed={open} onClick={()=>tool(open?null:'source')}><PanelRight/></button></div></header>
 <article>
 <div className="row heading"><h1>{label}</h1><span>2025 年度 · 对比 2024 年</span></div>
 <div className="metrics">{ids.slice(0,3).map(i=><div className="metricBox" key={i}><button className="metricSelect" aria-pressed={i===id} onClick={()=>select(i)}>
 <div className="row">{names[i]}</div><strong>{value(i,2025)}</strong> {unit(i)}<small>同比 <em>{change(i)}</em></small></button>{info(i)}</div>)}</div>
 <Overview group={group} select={select}/>
 <Chart id={id} year={year} quarter={quarter} pick={(y,q)=>select(id,y,q)}/>
 <div className="row tabletitle"><h3>年度数据对照</h3>
 {ids.some(i=>scale(i)>1)&&<div className="toggle" role="group" aria-label="表格金额单位">
 <button aria-pressed={!exact} onClick={()=>setExact(false)}>亿元</button>
 <button aria-pressed={exact} onClick={()=>setExact(true)}>原始金额（元）</button>
 </div>}</div>
 <div className="scroll"><table className={exact?"exact":""}><thead><tr><th>财务指标</th><th>2024 年</th><th>2025 年</th><th>同比变化</th></tr></thead>
 <tbody>{ids.map(i=><tr key={i} className={id===i?'selected':''}><td><div className="tableLabel"><button onClick={()=>select(i)}>{names[i]}<small>（{exact&&scale(i)>1?'元':unit(i)}）</small></button>{info(i)}</div></td>{years.map(y=><td key={y}><button aria-pressed={id===i&&year===y&&quarter<0} onClick={()=>select(i,y)}>
 {exact&&scale(i)>1?raw(i,y):value(i,y)}</button></td>)}<td>{change(i)}</td></tr>)}</tbody></table></div>
 <p className="footnote">数据来源　东方财富 2024、2025 年年度报告，第 7 页。同比按未舍入数值计算。</p>
 {ids.includes(0)&&<p className="footnote">收入口径　营业总收入不含证券业务产生的投资收益及公允价值变动损益。</p>}
 </article></main>
 {panel&&!open&&<button className="shade evidence" aria-label="收起研究工具" onClick={()=>setPanel(null)}/>}
 <Research id={id} group={group} theme={label} term={term} quarter={quarter} year={year}
  panel={panel} close={()=>setPanel(null)} select={select} links={links}/>
 {open&&<><button className="shade evidence" aria-label="返回" onClick={()=>setPanel(null)}/><aside>
 <header className="row"><div><BookOpen/>原文核验</div><button aria-label="关闭" onClick={()=>setPanel(null)}><X/></button></header>
 <section className="source"><div className="row"><strong>东方财富 · 年度报告</strong><div className="toggle">{years.map(y=><button key={y} aria-pressed={year===y} onClick={()=>setYear(y)}>{y}</button>)}</div></div>
 <div className="detail">
 <h4>{year} 年{id>=7?"末":""} {quarter>=0?'Q'+(quarter+1):''} · {names[id]}</h4><strong>{entry.values[Math.max(quarter,0)]}</strong> {id===6?'':scale(id)===1?'元/股':'元'}
 <p>{entry.name}</p><small><CheckCheck/> {quarter<0?'两份年报的 2024 年数值一致':'四个季度合计与全年一致'}</small></div>
 <div className="row caption">第 7 页 · {quarter<0?'主要会计数据和财务指标':'分季度主要财务指标'}<button aria-label="放大原文" onClick={()=>dialog.current?.showModal()}><Maximize2/></button></div>
 <button className="preview" aria-label="查看高亮页" onClick={()=>dialog.current?.showModal()}>{paper}</button>
 <a href={links[year]+'#page=7'} target="_blank" rel="noreferrer">打开完整年报 <ArrowUpRight/></a>
 </section></aside></>}
 {evaluating&&<Evaluation links={links} close={()=>evaluate(false)}/>}
 <dialog ref={dialog}><header className="row">{year} 年年报 · 第 7 页<button aria-label="退出放大" onClick={()=>dialog.current?.close()}><X/></button></header>{paper}</dialog>
 </div>
}
