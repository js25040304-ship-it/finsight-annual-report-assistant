import reports from './report.json'
import {knowledgeAnswer} from './knowledge'
import {lookup} from './facts'
import {earnings} from './earnings'

type Turn={question:string,context?:string,metric?:number}

export function currentTurns<T extends Turn & {topic?:string}>(notes:T[],topic:string){
 const end=notes.findIndex(n=>n.topic!==topic)
 return end<0?notes:notes.slice(0,end)
}

// Never send report passages or generated answers back as conversational facts.
export function historyFor(notes:Turn[]){
 return notes.slice(0,6).reverse().map(n=>(n.context||n.question).slice(0,300))
}

export function localAnswer(question:string,notes:Turn[]){
 const last=notes[0]
 const explanation=knowledgeAnswer(question,last?.context||last?.question)
 if(explanation)return explanation
 const short=question.normalize('NFKC').replace(/[\s?。！!]/g,'')
 if(last?.context==='2025年与2024年归母净利润增长原因'&&
    /^(那)?(如果)?(不算|剔除|扣除|去掉|不考虑)投资收益(后)?(呢|的话)?$/.test(short)){
   const result=reports[2025].example
   if(result.status!=='answered')return {...result,mode:'核验未通过'}
   return {...result,mode:'本地测算 · 税前情景',
     answer:'上轮比较的是归母净利润。缺少投资收益对应的税费及归属明细，这里只能比较税前利润。\n'+result.answer}
 }
 const growth=/^(那)?(为什么|为啥|怎么)(会)?(比(去年|上年))?(多了|赚得更多|赚得多|增加了|增长了|涨了)(这么多|那么多)?(呢|呀)?$/
 const years=notes.slice(0,2).map(n=>n.context)
 if(growth.test(short)&&years[0]==='2025年归母净利润'&&
    (years[1]==='2024年归母净利润'||/去年|上年/.test(short))){
   const result=earnings('2025年净利润为什么增长')
   if(result)return {...result,context:'2025年与2024年归母净利润增长原因'}
 }
 return earnings(question,last?.context)||lookup(question,last?.metric)
}
