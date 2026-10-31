const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(__dirname+'/../mobile_app/web_control/app.js','utf8');
const fn=source.match(/^  async function api\([^]*?^  }/m)[0];let budget;
const api=vm.runInNewContext(fn+';api',{demo:false,state:{token:null,ws:null},performance,AbortController,
setTimeout:(_,ms)=>{budget=ms;return 1;},clearTimeout:()=>{},fetch:async()=>({ok:true,json:async()=>({})})});
(async()=>{for(const [path,expected] of [['/api/v1/nav/goal',5000],['/api/v1/control/preview',25000],['/api/v1/nav/mission/preview',35000],['/api/v1/nav/mission/start',25000]]){await api(path,{});assert.equal(budget,expected,path);}console.log('4 HTTP client request budget assertions PASS; authority/safety TTL unchanged.');})().catch(e=>{console.error(e);process.exitCode=1;});
