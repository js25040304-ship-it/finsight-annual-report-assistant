import reports from './report.json'

const metrics = [
  ['营业总收入', /^(营收|营业收入|营业总收入|总营收|收入|总收入)$/],
  ['归母净利润', /^(归母净利润|净利润|归属于上市公司股东的净利润|盈利|利润|净?赚(了|到|到了)?(钱)?)$/],
  ['扣非归母净利润', /^(扣非(归母)?净利润|扣非后净利润|扣非后赚了?)$/],
  ['经营现金流净额', /^(经营现金流(净额)?|经营活动产生的现金流量净额)$/],
  ['基本每股收益', /^(基本每股收益|每股收益|EPS)$/i],
  ['稀释每股收益', /^稀释每股收益$/],
  ['加权平均净资产收益率', /^(ROE|(加权平均)?净资产收益率)$/i],
  ['资产总额', /^(资产总额|总资产)$/],
  ['归母净资产', /^(归母净资产|归属于上市公司股东的净资产)$/]
] as const

// Interpret the question independently of the sign of the reported profit.
function profitMetric(text:string){
  const base=text.replace(/^(归母净利润|净利润|扣非归母净利润|扣非净利润|扣非后|扣非)/,'')
    .replace(/^(到底|究竟)?(是不是|是否|有没有|有没|是|有)?/,'')
    .replace(/(了吗|了没|没有|吗|没|情况如何|怎么样|如何|情况)$/,'')
  const parts=base.replace(/^(赚|亏|赔)没\1$/, '$1').split(/还是|或者|或/)
  if(parts.length>2||!parts.every(part=>/^(是)?(净赚|赚到|赚|净亏|亏损|亏|赔|盈利|赢利|盈利了|盈亏|盈|赚钱|亏钱|赔钱|为正|为负|正的|负的)(了)?(钱)?$/.test(part)))return
  return text.startsWith('扣非')?2:1
}

export function profitDirection(value:number){
  return value>0?'盈利':value<0?'亏损':'盈亏平衡'
}

// Only accept whole, simple lookups. Keep causal and multi-company questions in RAG.
export function lookup(input:string,previous?:number,now=new Date().getFullYear()){
  let text=input.normalize('NFKC').replace(/&#(?:x20|32);|&nbsp;|[\s*?！!。,，]/gi,'')
    .replace(/^(请问一下|请问|帮我查一下|帮我看看|告诉我|那)/,'')
    .replace(/(呢|呀|啊|吧)$/,'')
  const years:number[]=[]
  text=text.replace(/(20\d\d年?|\d{2}年|去年|前年)/g,token=>{
    const year=token==='去年'?now-1:token==='前年'?now-2:Number(token.replace('年',''))
    years.push(year<100?2000+year:year)
    return '@'
  })
  if(years.some(y=>y!==2024&&y!==2025)||years.length>2)return
  const follow=/^@(?:的)?$/.test(text)
  text=text.replace(/@(?:[和与、至到-]@)?/,'').replace(/^(东方财富公司|东方财富|公司)/,'')
    .replace(/^的/,'').replace(/^(一共|总共|到底|全年|总计|实际)/,'')
    .replace(/(是|有|为|了)?(多少钱|多少元|多少亿|多少|几个亿|几亿|几块钱)$/,'')
  const id=follow?previous:profitMetric(text)??metrics.findIndex(([,pattern])=>pattern.test(text))
  if(id===undefined||id<0||id>=metrics.length)return
  const selected=(years.length?years:[2024,2025]) as (2024|2025)[]
  const name=metrics[id][0]
  const sources=selected.map(year=>{
    const raw=reports[year].annual[id].values[0]
    const suffix=id===6?'':id===4||id===5?' 元/股':' 元'
    return {year,page:7,text:name+'　'+raw+suffix}
  })
  const answer=selected.map(year=>{
    const raw=reports[year].annual[id].values[0]
    const formatted=id===6?raw:id===4||id===5?raw+' 元/股':(Number(raw.replaceAll(',',''))/1e8).toFixed(2)+' 亿元'
    if(id===1||id===2){
      const direction=profitDirection(Number(raw.replaceAll(',','')))
      return year+' 年，东方财富'+(id===2?'按扣非口径':'')+direction+'，'+name+'为 '+formatted+'。'
    }
    return year+' 年'+(id>=7?'末':'')+'，东方财富的'+name+'为 '+formatted+'。'
  }).join(' ')
  return {answer,sources,metric:id,mode:'年报数据 · 第 7 页',context:selected.join('、')+'年'+name}
}
