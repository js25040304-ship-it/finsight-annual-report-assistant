import {build} from 'esbuild'
import {readFileSync, writeFileSync} from 'node:fs'
const index=JSON.parse(readFileSync('../data/index/bm25_index.json'))
const corpus=index.documents.map(({chunk:c})=>({year:c.report_year,page:c.pdf_page,text:c.text}))
writeFileSync('corpus.json',JSON.stringify(corpus))
const {outputFiles:[bundle]}=await build({entryPoints:['main.tsx'],bundle:true,minify:true,write:false,jsx:'automatic',define:{'process.env.NODE_ENV':'"production"'}})
writeFileSync('FinSight.html', `<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FinSight · 东方财富年报研读</title><style>${readFileSync('style.css')}</style><div id="root"></div><script>${bundle.text.replaceAll(/<\/script/gi,'<\\/script')}</script></html>`)
