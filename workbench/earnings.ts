import corpus from './corpus.json'
import reports from './report.json'

type Year=2024|2025
const yi=(n:number)=>(n/1e8).toFixed(2)
const num=(s:string)=>Number(s.replaceAll(',',''))

// Both reports place the consolidated income statement on PDF pages 74–75.
// Read the current and comparative columns together; reject unexpected layouts.
function statement(year:Year){
 const page=(p:number)=>corpus.filter(c=>c.year===year&&c.page===p).map(c=>c.text).join('\n')
 const income=page(74),profit=page(75)
 function row(source:string,label:string){
  const pair=source.match(new RegExp(label+'[^0-9]{0,25}([0-9,]+[.][0-9]{2}) +([0-9,]+[.][0-9]{2})'))
  if(!pair)return
  return {value:num(pair[1]),delta:num(pair[1])-num(pair[2]),text:pair[0]}
 }
 const revenue=row(income,'一、营业总收入'), fees=row(income,'手续费及佣金净收入')
 const interest=row(income,'利息净收入'),cost=row(income,'二、营业总成本')
 const before=row(profit,'四、利润总额'), tax=row(profit,'所得税费用')
 const net=row(profit,'归属于母公司股东的净利润')
 if(!revenue||!fees||!interest||!cost||!before||!tax||!net)return
 if(net.value!==num(reports[year].annual[1].values[0])||
    revenue.value!==num(reports[year].annual[0].values[0])||
    Math.abs(before.value-tax.value-net.value)>.01)return
 return {revenue,fees,interest,cost,before,tax,net}
}

export function earnings(question:string,context='',now=new Date().getFullYear()){
 const clean=(s:string)=>s.normalize('NFKC').replace(/&#(?:x20|32);|&nbsp;|[\s*?！!。,，]/gi,'')
 let q=clean(question).replace(/^(请问一下|请问|那)/,'').replace(/[呀啊呢]$/,'')
 const prior=clean(context)
 if(/^(为什么|为啥|怎么回事|原因是什么|为什么会这样)$/.test(q)&&/^202[45]年归母净利润$/.test(prior))q+=prior
 if(!/为什么|为啥|怎么|靠什么|原因|如何/.test(q))return
 const dates=q.match(/20\d\d年?|\d{2}年|去年|前年/g)||[]
 const token=dates[0]||prior.match(/^202[45](?=年归母净利润)/)?.[0]
 if(!token||dates.length>1)return
 const y=token==='去年'?now-1:token==='前年'?now-2:Number(token.replace('年',''))
 const year=y<100?2000+y:y
 if(year!==2024&&year!==2025)return
 const subject=q.replace(token,'').replace(/东方财富公司|东方财富|公司/,'')
  .replace(/为什么|为啥|怎么|靠什么|原因是什么|原因|如何/,'')
 if(!/^(到底|主要|是|的|会|能|可以|能够|能实现|实现|能够实现|能靠|靠)?(归母净利润|净利润|利润|盈利|赚钱|赚|亏损|亏|赔钱|净赚)(了|钱|了钱|这么多钱|这么多|增长|增加|上涨|同比增长|比去年多|多了|更多|了更多钱)?(的|的呢)?$/.test(subject))return
 const data=statement(year)
 if(!data)return
 const {revenue,fees,interest,cost,before,tax,net}=data
 const growth=/增长|增加|上涨|更多|比去年多|多了/.test(subject)
 const summary=year+' 年，东方财富'+(/亏|赔/.test(subject)?'实际实现盈利，':'')+'归母净利润为 '+yi(net.value)+' 亿元。'
 const explanation=growth
  ? '与上年相比，归母净利润增加 '+yi(net.delta)+' 亿元。营业总收入增加 '+yi(revenue.delta)+' 亿元，其中手续费及佣金净收入增加 '+yi(fees.delta)+' 亿元。营业总成本'+(cost.delta>0?'增加 ':'减少 ')+yi(Math.abs(cost.delta))+' 亿元。计入投资收益等其他项目后，税前利润增加 '+yi(before.delta)+' 亿元，所得税费用增加 '+yi(tax.delta)+' 亿元。'
  : '最大的收入来源是手续费及佣金净收入，为 '+yi(fees.value)+' 亿元，占营业总收入的 '+(fees.value/revenue.value*100).toFixed(1)+'%。利息净收入另有 '+yi(interest.value)+' 亿元。\n营业总收入 '+yi(revenue.value)+' 亿元，扣除营业总成本 '+yi(cost.value)+' 亿元后，差额为 '+yi(revenue.value-cost.value)+' 亿元。计入投资收益、公允价值变动等其他损益后，税前利润为 '+yi(before.value)+' 亿元，再扣除所得税费用 '+yi(tax.value)+' 亿元，得到净利润 '+yi(net.value)+' 亿元。'
 const sources=[{year,page:74,text:[revenue,fees,interest,cost].map(x=>x.text).join('\n')},
  {year,page:75,text:[before,tax,net].map(x=>x.text).join('\n')}]
 return {question,answer:summary+explanation,mode:'合并利润表 · 单位为亿元，保留两位小数',context:year+'年归母净利润',sources}
}
