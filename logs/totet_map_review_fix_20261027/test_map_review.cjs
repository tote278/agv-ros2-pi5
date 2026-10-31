// OFFLINE: execute the served production review functions in a VM with fake DOM/API.
// No browser, socket, real fetch, issuer, receipt, ARM, Goal or production write.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'../..');
const source=fs.readFileSync(path.join(root,'mobile_app/web_control/app.js'),'utf8');
const capture=JSON.parse(fs.readFileSync(path.join(__dirname,'readonly_runtime.json'),'utf8'));
const actual=capture['navigation/evidence'].data;
const clone=x=>JSON.parse(JSON.stringify(x));
const keys=Object.keys(actual.entries);
function fn(name){const result=source.match(new RegExp('^  (?:async )?function '+name+'\\([^]*?^  }','m'));assert.ok(result,name);return result[0];}
function harness(manifest=actual){
  const elements=new Map();
  function element(id){if(!elements.has(id))elements.set(id,{id,value:'',checked:false,disabled:false,textContent:'',parentElement:{append(node){if(node.id)elements.set(node.id,node);}}});return elements.get(id);}
  for(const k of keys)for(const prefix of ['navPath_','navSha_','navCheck_'])element(prefix+k);
  element('navigationOperator').value='TEST_ONLY_OPERATOR';element('navigationTtl').value='300';
  const h={data:clone(manifest),requests:[],reviewBodies:[],element,contextMap:manifest.map_sha256,invalidated:0};
  const sandbox={console,Map,Number,Error,document:{createElement:()=>({})},$:element,
    fetch:async url=>{assert.equal(url,'/api/v1/navigation/evidence');h.requests.push({method:'GET',url});return {ok:true,json:async()=>h.response?await h.response():clone(h.data)};},
    api:async(url,body)=>{
      h.requests.push({method:body?'POST':'GET',url});
      if(url==='/api/v1/control/state')return {web_authority:{phase:'NONE'}};
      if(url==='/api/v1/navigation/review'&&!body)return {map_sha256:h.contextMap,context:{TEST_ONLY:true},navigation_session_id:'TEST_ONLY_NOT_A_REAL_SESSION',client_sha256:'TEST_ONLY_NOT_A_CREDENTIAL',review_idle:{ready:true,reasons:[]}};
      if(url==='/api/v1/navigation/review'&&body){h.reviewBodies.push(body);throw new Error('TEST_ONLY_REVIEW_PREPARED_NO_SIGNING');}
      throw new Error('FORBIDDEN_ENDPOINT '+url);
    },
    number:id=>Number(element(id).value),message:()=>{},switchMode:()=>{throw new Error('Unexpected mode/source action');},
    selectCommandSource:()=>{throw new Error('FORBIDDEN_AUTHORITY_ACTION');},invalidate:()=>h.invalidated++};
  const ctx=vm.createContext(sandbox);
  const declarations=`let navigationReviewContext=null,navigationReviewPending=false;
    const navigationCheckLabels=${JSON.stringify(Object.fromEntries(keys.map(k=>[k,k])))};
    let evidenceRequest=0,evidenceRevision='',evidenceMap=null;
    const evidenceFilled=new Map();let webClaimed=false;
    const state={armAcknowledged:false,status:{control:{command_epoch:7}}};`;
  vm.runInContext(declarations+'\n'+['loadNavigationEvidence','loadNavigationContext','issueNavigationReview','reconcileNavigationSession'].map(fn).join('\n')+
    '\nglobalThis.testHooks={loadNavigationEvidence,loadNavigationContext,issueNavigationReview,reconcileNavigationSession,record:k=>evidenceFilled.get(k)};',ctx);
  h.hooks=ctx.testHooks;
  h.confirm=()=>{for(const k of keys)element('navCheck_'+k).checked=true;element('navigationApprovalConfirmed').checked=true;};
  return h;
}
function testValid(){const d=clone(actual);d.TEST_ONLY=true;d.revision='TEST_ONLY_VALID_MANIFEST';for(const r of Object.values(d.entries)){r.status='VALID';r.missing_required_facts=[];}return d;}
let count=0;
async function check(name,work){await work();count++;console.log('PASS '+name);}
(async()=>{
  await check('real PARTIAL record clears checkbox and blocks review before POST',async()=>{
    const h=harness();await h.hooks.loadNavigationEvidence();h.confirm();
    await assert.rejects(h.hooks.issueNavigationReview(),/Evidence còn PARTIAL\/MISSING: map_environment_verified/);
    assert.equal(h.element('navCheck_map_environment_verified').checked,false);assert.equal(h.reviewBodies.length,0);
  });
  await check('VALID map without explicit checkbox is denied',async()=>{
    const h=harness(testValid());await h.hooks.loadNavigationEvidence();h.confirm();h.element('navCheck_map_environment_verified').checked=false;
    await assert.rejects(h.hooks.issueNavigationReview(),/PENDING: map_environment_verified/);assert.equal(h.reviewBodies.length,0);
  });
  await check('VALID evidence + operator checks can prepare review, no issuer is invoked',async()=>{
    const h=harness(testValid());await h.hooks.loadNavigationEvidence();h.confirm();
    await assert.rejects(h.hooks.issueNavigationReview(),/TEST_ONLY_REVIEW_PREPARED_NO_SIGNING/);
    assert.equal(h.reviewBodies.length,1);const body=h.reviewBodies[0];
    assert.equal(body.context.map_sha256,actual.map_sha256);assert.equal(body.review.checks.map_environment_verified,true);
    assert.equal(body.review.evidence_files.map_environment_verified.path,actual.entries.map_environment_verified.path);
    assert.equal(h.requests.some(r=>/arm|goal|source|stop/.test(r.url)),false);
  });
  await check('PARTIAL cannot be bypassed by editing path and SHA fields',async()=>{
    const h=harness();await h.hooks.loadNavigationEvidence();h.element('navPath_map_environment_verified').value='/TEST_ONLY/manual.json';h.confirm();
    await assert.rejects(h.hooks.issueNavigationReview(),/PARTIAL\/MISSING/);assert.equal(h.reviewBodies.length,0);
  });
  await check('context fingerprint different from evidence is denied',async()=>{
    const h=harness(testValid());await h.hooks.loadNavigationEvidence();h.confirm();h.contextMap='OTHER_TEST_MAP';
    await assert.rejects(h.hooks.issueNavigationReview(),/Map vừa đổi/);assert.equal(h.reviewBodies.length,0);
  });
  await check('map change replaces old map evidence and clears confirmations',async()=>{
    const d=testValid();d.map_sha256='OLD_TEST_MAP';const h=harness(d);await h.hooks.loadNavigationEvidence();h.confirm();
    h.data=clone(actual);await h.hooks.loadNavigationEvidence();assert.equal(h.element('navCheck_map_environment_verified').checked,false);
    assert.equal(h.element('navigationApprovalConfirmed').checked,false);assert.equal(h.hooks.record('map_environment_verified').status,'PARTIAL');
  });
  await check('F5/new page retains evidence but never checks operator approval',async()=>{
    for(let n=0;n<2;n++){const h=harness(testValid());await h.hooks.loadNavigationEvidence();assert.equal(h.element('navCheck_map_environment_verified').checked,false);assert.equal(h.element('navigationApprovalConfirmed').checked,false);assert.ok(h.element('navPath_map_environment_verified').value);}
  });
  await check('new connection/session invalidates approval before signing',async()=>{
    const h=harness(testValid());await h.hooks.loadNavigationEvidence();h.confirm();
    h.hooks.reconcileNavigationSession({control:{connection_id:'OLD_TEST',session_authenticated:true}},{control:{connection_id:'NEW_TEST',session_authenticated:true}});
    assert.equal(h.element('navigationApprovalConfirmed').checked,false);assert.equal(h.invalidated,1);
    await assert.rejects(h.hooks.issueNavigationReview(),/Chưa có xác nhận ký review/);assert.equal(h.reviewBodies.length,0);
  });
  await check('late manifest cannot overwrite more recent PARTIAL result',async()=>{
    const h=harness(),callbacks=[];
    h.response=()=>new Promise(resolve=>callbacks.push(resolve));
    assert.match(fn('loadNavigationEvidence'),/if\(request!==evidenceRequest\)return/);
    const older=h.hooks.loadNavigationEvidence(),newer=h.hooks.loadNavigationEvidence();
    await new Promise(resolve=>setImmediate(resolve));assert.equal(callbacks.length,2);
    callbacks[1](clone(actual));await newer;callbacks[0](testValid());await older;
    assert.equal(h.hooks.record('map_environment_verified').status,'PARTIAL');
  });
  await check('both approval layers and all six evidence checks remain required',async()=>{
    const h=harness(testValid());await h.hooks.loadNavigationEvidence();h.confirm();h.element('navigationApprovalConfirmed').checked=false;
    await assert.rejects(h.hooks.issueNavigationReview(),/Chưa có xác nhận ký review/);assert.equal(h.reviewBodies.length,0);
    assert.match(fn('issueNavigationReview'),/for\(const key of Object.keys\(navigationCheckLabels\)\)/);
  });
  console.log(`${count} offline production-JS review cases PASS. No real HTTP/ROS/sign/ARM/Goal.`);
})().catch(error=>{console.error(error);process.exitCode=1;});
