import library from './finance.json'
import reports from './report.json'

const clean=(s:string)=>s.normalize('NFKC').replace(/&#(?:x20|32);|&nbsp;|[\s*?！!。,，]/gi,'').toLowerCase()
const terms=library.metrics.flatMap((m,id)=>[m.name,...m.aliases].map(alias=>({id,term:clean(alias)})))
 .sort((a,b)=>b.term.length-a.term.length)

export function concepts(text:string){
 let rest=clean(text)
 const ids:number[]=[]
 for(const {term,id} of terms){
  if(!rest.includes(term))continue
  if(!ids.includes(id))ids.push(id)
  rest=rest.replaceAll(term,'#')
 }
 return {ids,rest}
}

export function knowledgeAnswer(question:string,previous=''){
 const text=clean(question).replace(/^(请问一下|请问|那|帮我解释一下)/,'').replace(/[呀呢啊]$/,'')
 const {ids,rest}=concepts(text)
 if(ids.length===1&&/^(什么是|啥是|怎么理解|如何理解|解释一下|解释|什么叫)?#(的)?(是什么|是什么意义|啥意思|是什么意思|什么意思|怎么算的?|怎么计算的?|定义|计算公式|公式|代表什么|如何计算|怎么理解)$/.test(rest)||
    ids.length===1&&/^(什么是|什么叫|解释一下|怎么理解|如何理解|解释|啥是)#$/.test(rest)){
  return definition(ids[0])
 }
 if(/^(这个指标|它|这个)(是)?(怎么计算的?|怎么算的?|什么意思|什么含义)$/.test(text)){
  const prior=concepts(previous).ids
  if(prior.length===1)return definition(prior[0])
 }
 // No inferred period or issuer for mixed company, forecast, or quarterly requests.
 const both=/2024/.test(text)&&/2025/.test(text)
 const follow=!ids.length&&concepts(previous).ids.join(',')==='5'
 const comparison=both||(/两年|这两个数字/.test(text)&&/2024/.test(previous)&&/2025/.test(previous))
 if(!comparison||!(follow||ids.join(',')==='5'))return
 const remainder=rest.replace(/东方财富|202[45]年?|的|#|跟|和|与|比|分别|是多少|怎么解释|如何解释|这两个数字|这两年|为什么|为啥|更高|高了|高|多了|上涨|增长|原因|了|多少/g,'')
 if(remainder)return
 const basic=([2024,2025] as const).map(y=>Number(reports[y].annual[4].values[0]))
 const diluted=([2024,2025] as const).map(y=>Number(reports[y].annual[5].values[0]))
 const gap=basic.map((v,k)=>v-diluted[k])
 const f=(v:number)=>v.toFixed(4)
 if(!(diluted[1]>diluted[0]&&diluted[0]>0&&gap[1]>=gap[0]&&gap[0]>=0))return
 return {
  review:reports[2025].epsReview,
  context:'东方财富2024年与2025年稀释每股收益比较',metric:5,mode:'年报数据 · 按披露值计算',
  answer:'2025 年稀释每股收益为 '+f(diluted[1])+' 元，2024 年为 '+f(diluted[0])+' 元。每股多赚了 '+f(diluted[1]-diluted[0])+' 元，同比增长 '+((diluted[1]/diluted[0]-1)*100).toFixed(2)+'%。\n基本每股收益增加了 '+f(basic[1]-basic[0])+' 元。基本与稀释每股收益的差额从 '+f(gap[0])+' 元扩大到 '+f(gap[1])+' 元，抵消了其中的 '+f(gap[1]-gap[0])+' 元。可见，基本每股收益的增长超过了新增的稀释影响。\n这些数据可以解释每股收益的变化幅度，无法单独确定具体哪项股权安排造成了稀释。',
  sources:([2024,2025] as const).map((year,k)=>({year,page:7,text:'基本每股收益 '+f(basic[k])+' 元/股，稀释每股收益 '+f(diluted[k])+' 元/股'}))
 }
}

function definition(id:number){
 const m=library.metrics[id]
 return {context:m.name+'的含义和计算方法',mode:'指标释义',answer:m.meaning,sources:[],concept:id}
}
