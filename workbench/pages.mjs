// Run after python extract.py. Publish only the two allowlisted static files.
import {mkdirSync,readFileSync,writeFileSync} from 'node:fs'
import {build} from 'esbuild'
import './build.mjs'
const {outputFiles:[bundle]}=await build({entryPoints:['main.tsx'],bundle:true,charset:'utf8',minify:true,write:false,jsx:'automatic',define:{'process.env.NODE_ENV':'"production"'}})
const html=readFileSync('FinSight.html','utf8')
const script=bundle.text.replaceAll(/<\/script/gi,'<\\/script')
const page=html.slice(0,html.indexOf('<script>')+8)+script+html.slice(html.lastIndexOf('</script>'))
const output=page.replace('离线模式 · 使用 FinSight.command 启动并配置 DeepSeek 后可自由提问','公开演示 · 可查财务指标、连续追问盈利变化或搜索年报原文。未连接外部大模型。')
 .replace('尚未采集。通过 FinSight.command 启动后，在研究助手提交自由问题。','公开演示在浏览器内处理问题，不产生模型调用费用。')
if(!output.includes('公开演示')||/sk-[a-zA-Z0-9]{20,}|Bearer |\/Users\/|DEEPSEEK_API_KEY|BEGIN PRIVATE KEY/.test(output))throw Error('Review public build')
mkdirSync('../tmp/cf-public',{recursive:true})
writeFileSync('../tmp/cf-public/index.html',output)
writeFileSync('../tmp/cf-public/_headers',`/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: no-referrer
  X-Frame-Options: DENY
  Content-Security-Policy: default-src 'none'; img-src data:; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'
`)
