#!/usr/bin/env python3
"""V3.3 WEB020 operator-reviewed source; backend enforces signed evidence and limits."""
import json,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
import build_native_v31 as b
v=b.v;h=b.h;T=b.T;N=b.N;B=b.B;G=b.G;S=b.S;C=b.C;I=b.I;M=b.M;cs=b.cs;cg=b.cg;get=b.get;eq=b.eq;ne=b.ne;both=b.both;call=b.call;NS=b.NS
HERE=Path(__file__).resolve().parent

def build(flavor):
 name='TOTET_AGV_MIT_V3_3_'+flavor
 with zipfile.ZipFile(HERE/'releases/v3_1'/flavor.lower()/('TOTET_AGV_MIT_V3_1_'+flavor+'.aia')) as z:
  scm=json.loads(z.read(next(n for n in z.namelist() if n.endswith('.scm'))).decode().split('$JSON')[1].rsplit('|#',1)[0]);tree=ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith('.bky'))))
 h.counter=70000;v._u=70000
 def walk(items):
  for c in items:yield c;yield from walk(c.get('$Components',[]))
 props=scm['Properties'];comps={c['$Name']:c for c in walk(props['$Components'])}
 for x in tree:
  if x.get('type')=='global_declaration' and (x.find('b:field[@name="NAME"]',NS) is not None) and x.find('b:field[@name="NAME"]',NS).text in ('v','capLinear'):
   q=x.find('.//b:field[@name="NUM"]',NS)
   if q is not None:q.text='0.10' if x.find('b:field[@name="NAME"]',NS).text=='v' else '0.20'
 for x in tree:
  m=next((c for c in x if c.tag.endswith('}mutation')),None)
  if x.get('type')=='component_event' and m is not None and m.get('instance_name') in ('WebCaps','Faster'):
   for q in x.findall('.//b:field[@name="NUM"]',NS):
    if q.text in ('0.1','0.10'):q.text='0.20'
 def add(raw):tree.append(ET.fromstring('<xml xmlns="'+NS['b']+'">'+raw+'</xml>')[0])
 def mut(x):return next((c for c in x if c.tag.endswith('}mutation')),None)
 def event(inst,kind,ev,body):
  for x in list(tree):
   m=mut(x)
   if x.get('type')=='component_event' and m.get('instance_name')==inst and m.get('event_name')==ev:tree.remove(x)
  add(v.event(inst,kind,ev,body))
 def proc(name,body,args=()):
  for x in list(tree):
   f=x.find('b:field[@name="NAME"]',NS)
   if x.get('type','').startswith('procedures_def') and f is not None and f.text==name:tree.remove(x)
  h.PROC_ARGS[name]=args;add(h.proc(name,body,args=args))
 def glob(name,val):
  for x in list(tree):
   f=x.find('b:field[@name="NAME"]',NS)
   if x.get('type')=='global_declaration' and f is not None and f.text==name:tree.remove(x)
  add(h.block('global_declaration',h.field('NAME',name)+h.val('VALUE',val)))
 def label(n,t):return v.textlabel(n,t)
 def req(web,path,body):return C([cs(web,'Web','Url',h.join(G('base'),T(path),T('?app_epoch='),G('netEpoch'))),cs(web,'Web','RequestHeaders',v.headers()),M(web,'Web','PostText',(v.encode(body),))])
 def nextseq():return S('motionSeq',b.add(G('motionSeq'),N(1)))
 def motion(web,lin,ang):return C([nextseq(),req(web,'/api/v1/teleop',v.D(linear=lin,angular=ang,ttl_ms=N(350),connection_id=G('connection'),sequence=G('motionSeq'),command_epoch=G('commandEpoch')))])
 def zero():return I(ne(G('connection'),T('')),motion('WebZero',N(0),N(0)))
 def ready():return both(G('connected'),both(eq(G('page'),T('Manual')),both(G('webReady'),both(G('armed'),ne(G('connection'),T(''))))))
 for n,val in {'commandEpoch':N(0),'releasePending':B(False),'webReady':B(False),'armIntent':B(False),'armSent':B(False),'acquiring':B(False),'motionSeq':N(0),'pingSeq':N(0),'lastTick':N(0),'lastStateAt':N(0),'busyDrive':B(False),'busyPing':B(False)}.items():glob(n,val)
 for nameweb in ('WebLink32','WebAuthority32','WebArm32','WebDrive32','WebZero','WebPing32'):
  props['$Components'].append(h.component(nameweb,'Web',v.uid(),version=8,Timeout='1000'))
 props['$Components'].append(h.component('LeaseClock32','Clock',v.uid(),version=4,TimerInterval='150',TimerAlwaysFires='False',TimerEnabled='True'))
 comps['DriveClock'].update(TimerInterval='100',TimerAlwaysFires='False')
 comps['ReadClock']['TimerAlwaysFires']='False'
 comps['PageManual']['$Components'].insert(0,h.component('PhysicalCheck32','CheckBox',v.uid(),version=2,Text='Tôi đã kiểm tra STOP/cutoff và vùng thử; chủ động nhận quyền và ARM',Checked='False',Width='-2'))
 comps['PageManual']['$Components'].insert(1,v.button('Acquire32','NHẬN QUYỀN LÁI'))
 comps['PageManual']['$Components'].append(v.button('Release32','DỪNG & TRẢ QUYỀN',color='&HFFD64545'))
 comps['ManualHint']['Text']='Mặc định WEB010 0,10 m/s; WEB020 cần nghiệm thu STOP dưới tải có chữ ký. Chỉ giữ nút khi server xác nhận owner, ARM và safety. Thả nút gửi ZERO. Rời trang trả quyền.'
 comps['Authority']['Text']='CHƯA CÓ QUYỀN — cần backend V3.2 đã deploy'
 for n in ('Forward','Reverse','Left','Right'):comps[n]['Enabled']='False'
 proc('Release',C([S('held',B(False)),S('linear',N(0)),S('angular',N(0)),zero()]))
 proc('ReleaseAuthority32',C([S('releasePending',B(True)),S('armIntent',B(False)),S('armed',B(False)),S('webReady',B(False)),call('Release'),I(ne(G('connection'),T('')),req('WebAuthority32','/api/v1/control/web_authority',v.D(action=T('release'),connection_id=G('connection'),command_epoch=G('commandEpoch')))),label('Authority',T('ĐANG STOP / TRẢ QUYỀN — chờ server NONE'))]))
 proc('RefreshSpeed',label('Speed',h.join(T('Chọn: '),G('v'),T(' / '),G('capLinear'),T(' m/s | quay tối đa '),G('capAngular'))))
 proc('Drive',I(ready(),C([S('linear',h.local_get('linear')),S('angular',h.local_get('angular')),S('held',B(True))])),('linear','angular'))
 proc('EmergencyStop',C([call('ReleaseAuthority32'),I(G('connected'),req('WebZero','/api/v1/stop',v.D()))]))
 event('Acquire32','Button','Click',I(both(G('connected'),both(ne(G('token'),T('')),cg('PhysicalCheck32','CheckBox','Checked'))),I(eq(G('acquiring'),B(False)),C([S('acquiring',B(True)),S('releasePending',B(False)),S('busyPing',B(False)),S('busyDrive',B(False)),S('armIntent',B(True)),S('armSent',B(False)),S('held',B(False)),S('webReady',B(False)),S('armed',B(False)),I(eq(G('connection'),T('')),req('WebLink32','/api/v1/control/connection',v.D(action=T('open'),client_id=T('MIT_V3_2'))),req('WebAuthority32','/api/v1/control/web_authority',v.D(action=T('acquire'),connection_id=G('connection'),command_epoch=G('commandEpoch'),command_profile=h.block('controls_choose',h.val('TEST',b.gt(G('v'),N(.10)))+h.val('THENRETURN',T('WEB_MAPPING_020_V1'))+h.val('ELSERETURN',T('WEB_MAPPING_010_V1'))))))])),label('Authority',T('Cần PIN và xác nhận STOP; trên 0,10 m/s cần review WEB020 đã ký'))))
 event('Release32','Button','Click',call('ReleaseAuthority32'))
 def callback(web,body):
  valid=both(G('connected'),eq(h.local_get('url',True),cg(web,'Web','Url')))
  good=eq(h.local_get('responseCode',True),N(200))
  event(web,'Web','GotText',I(valid,I(good,C([S('response',M(web,'Web','JsonTextDecodeWithDictionaries',(h.local_get('responseContent',True),))),body]),C([S('held',B(False)),S('armed',B(False)),S('webReady',B(False)),S('armIntent',B(False)),S('acquiring',B(False)),label('Authority',h.join(T('HTTP '),h.local_get('responseCode',True),T(' — quyền bị từ chối; không tự thử ARM lại')))]))))
  event(web,'Web','TimedOut',C([S('held',B(False)),S('armed',B(False)),S('webReady',B(False)),S('armIntent',B(False)),S('acquiring',B(False)),S('connection',T('')),label('Authority',T('TIMEOUT — ngừng lệnh; server lease/STOP bảo vệ'))]))
 callback('WebLink32',C([S('connection',get(G('response'),'connection_id')),S('commandEpoch',get(G('response'),'command_epoch',N(0))),S('pingSeq',N(0)),S('motionSeq',N(0)),S('lastTick',M('LeaseClock32','Clock','SystemTime')),req('WebAuthority32','/api/v1/control/web_authority',v.D(action=T('acquire'),connection_id=G('connection'),command_epoch=G('commandEpoch'),command_profile=h.block('controls_choose',h.val('TEST',b.gt(G('v'),N(.10)))+h.val('THENRETURN',T('WEB_MAPPING_020_V1'))+h.val('ELSERETURN',T('WEB_MAPPING_010_V1')))))]))
 callback('WebAuthority32',C([label('Authority',h.join(T('QUYỀN: '),get(G('response'),'phase'))),I(eq(get(G('response'),'phase'),T('NONE')),C([S('connection',T('')),S('acquiring',B(False)),S('armed',B(False)),S('webReady',B(False))]))]))
 callback('WebArm32',C([S('armIntent',B(False)),label('Authority',T('Đã trả lời yêu cầu ARM; chờ trạng thái server xác nhận'))]))
 callback('WebPing32',S('busyPing',B(False)))
 callback('WebDrive32',S('busyDrive',B(False)))
 callback('WebZero',label('Message',T('Đã gửi yêu cầu ZERO/STOP; chờ telemetry xác nhận')))
 # Extend existing state handler; never trust a local armed flag or ARM HTTP alone.
 for x in tree:
  m=mut(x)
  if x.get('type')=='component_event' and m.get('instance_name')=='WebState' and m.get('event_name')=='GotText':
   statement=x.find('b:statement/b:block',NS)
   # append after guarded existing decode, with same URL and valid session conditions
   extra=C([I(eq(get(get(G('response'),'web_authority',v.D()),'phase'),T('READY')),S('acquiring',B(False))),I(both(G('releasePending'),eq(get(get(G('response'),'web_authority',v.D()),'phase'),T('NONE'))),C([S('connection',T('')),S('releasePending',B(False)),S('acquiring',B(False))])),S('lastStateAt',M('LeaseClock32','Clock','SystemTime')),S('webReady',both(eq(get(G('response'),'session_valid',B(False)),B(True)),eq(get(get(G('response'),'web_authority',v.D()),'ready',B(False)),B(True)))),S('armed',both(eq(get(G('response'),'arm_owned',B(False)),B(True)),eq(get(get(G('response'),'web_authority',v.D()),'armed',B(False)),B(True)))),S('commandEpoch',get(G('response'),'command_epoch',N(0))),
    label('Authority',h.join(T('QUYỀN: '),get(get(G('response'),'web_authority',v.D()),'phase',T('NONE')),T(' | ARM: '),G('armed'))),
    *[cs(n,'Button','Enabled',ready()) for n in ('Forward','Reverse','Left','Right')],
    I(both(G('webReady'),both(G('armIntent'),eq(G('armSent'),B(False)))),C([S('armSent',B(True)),req('WebArm32','/api/v1/control/arm',v.D(confirmed=B(True),physical_stop_released=cg('PhysicalCheck32','CheckBox','Checked'),connection_id=G('connection'),command_epoch=G('commandEpoch')))]))])
   guard=both(G('connected'),both(eq(h.local_get('url',True),cg('WebState','Web','Url')),eq(h.local_get('responseCode',True),N(200))))
   tail=statement
   while tail.find('b:next/b:block',NS) is not None:tail=tail.find('b:next/b:block',NS)
   nxt=ET.SubElement(tail,'{'+NS['b']+'}next');nxt.append(ET.fromstring('<xml xmlns="'+NS['b']+'">'+I(guard,extra)+'</xml>')[0])
 now=M('LeaseClock32','Clock','SystemTime');gap=b.sub(now,G('lastTick'))
 event('LeaseClock32','Clock','Timer',I(ne(G('connection'),T('')),C([I(b.gt(gap,N(300)),call('ReleaseAuthority32')),S('lastTick',now),I(eq(G('busyPing'),B(False)),C([S('busyPing',B(True)),S('pingSeq',b.add(G('pingSeq'),N(1))),req('WebPing32','/api/v1/control/connection',v.D(action=T('ping'),connection_id=G('connection'),sequence=G('pingSeq')))]))])))
 event('DriveClock','Clock','Timer',I(both(ready(),G('held')),I(both(b.gt(N(300),b.sub(now,G('lastTick'))),both(eq(G('busyDrive'),B(False)),b.gt(N(1500),b.sub(now,G('lastStateAt'))))),C([S('busyDrive',B(True)),motion('WebDrive32',G('linear'),G('angular'))]),call('Release'))))
 # Native navigation first releases; no synthetic Android lifecycle event.
 for x in list(tree):
  m=mut(x)
  if x.get('type')=='component_event' and ((m.get('instance_name','').startswith('Tab') and m.get('instance_name')!='TabManual') or m.get('instance_name') in ('Disconnect','Connect') or m.get('event_name')=='BackPressed'):
   st=x.find('b:statement',NS)
   if st is not None:
    old=list(st)[0];st.remove(old);prefix=ET.fromstring('<xml xmlns="'+NS['b']+'">'+I(eq(G('page'),T('Manual')),call('ReleaseAuthority32'))+'</xml>')[0];st.append(prefix)
    ET.SubElement(prefix,'{'+NS['b']+'}next').append(old)
 for x in list(tree):
  m=mut(x)
  if x.get('type')=='component_event' and m.get('instance_name') in ('Connect','Disconnect'):
   tail=x.find('b:statement/b:block',NS)
   while tail.find('b:next/b:block',NS) is not None:tail=tail.find('b:next/b:block',NS)
   reset=C([S('acquiring',B(False)),S('armSent',B(False)),S('armIntent',B(False)),S('webReady',B(False)),S('busyPing',B(False)),S('busyDrive',B(False)),*[cs(w,'Web','Url',T('')) for w in ('WebLink32','WebAuthority32','WebArm32','WebDrive32','WebZero','WebPing32')]])
   ET.SubElement(tail,'{'+NS['b']+'}next').append(ET.fromstring('<xml xmlns="'+NS['b']+'">'+reset+'</xml>')[0])
 # Each build remains native XML and deterministic.
 for i,n in enumerate(tree.iter()):
  n.tag='{'+NS['b']+'}'+n.tag.split('}')[-1]
  if n.tag.endswith('}block'):n.set('id','v32_'+str(i))
 ET.register_namespace('',NS['b'])
 root=HERE/'releases/v3_3'/flavor.lower();src=root/'source';pkg=src/'src/appinventor/ai_nhomtote'/name;pkg.mkdir(parents=True,exist_ok=True)
 (pkg/'Screen1.scm').write_text('#|\n$JSON\n'+json.dumps(scm,ensure_ascii=False,indent=2)+'\n|#\n');(pkg/'Screen1.bky').write_text(ET.tostring(tree,encoding='unicode'))
 (src/'youngandroidproject').mkdir(exist_ok=True)
 (src/'youngandroidproject/project.properties').write_text(f'main=appinventor.ai_nhomtote.{name}.Screen1\nname={name}\nassets=../assets\nsource=../src\nbuild=../build\nversioncode=33\nversionname=3.3-SPEED020\nuseslocation=False\nandroidminsdk=21\nactionbar=false\nsizing=Responsive\nshowlistsasjson=True\ntheme=AppTheme\n')
 with zipfile.ZipFile(root/(name+'.aia'),'w',zipfile.ZIP_DEFLATED) as z:
  for f in sorted(src.rglob('*')):
   if f.is_file():
    info=zipfile.ZipInfo(str(f.relative_to(src)),(2026,10,20,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,f.read_bytes())
 print(root/(name+'.aia'))
if __name__=='__main__':
 for flavor in ('COURSEWORK','PUBLIC'):build(flavor)
