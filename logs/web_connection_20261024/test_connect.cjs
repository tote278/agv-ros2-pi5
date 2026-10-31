const fs=require('fs'),vm=require('vm'),assert=require('assert');const s=fs.readFileSync(process.argv[2],'utf8');const a=s.indexOf('  function connect() {'),b=s.indexOf('  async function refreshMap()',a);let count=0;
class WS{static OPEN=1;static CONNECTING=0;constructor(){count++;this.readyState=0;}}
const state={ws:null};const box={state,demo:false,WebSocket:WS,clearTimeout:()=>{},location:{protocol:'http:',host:'MOCK'},pageClientId:'TEST',encodeURIComponent};vm.createContext(box);vm.runInContext(s.slice(a,b),box);
box.connect();box.connect();assert.equal(count,1);state.ws.readyState=1;box.connect();assert.equal(count,1);state.ws.readyState=3;box.connect();assert.equal(count,2);console.log('PASS CONNECTING/OPEN/CLOSED singleton connection');
