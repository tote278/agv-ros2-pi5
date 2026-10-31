#!/usr/bin/env python3
"""Native MIT Designer/Blocks P0 successor. Keeps the V2 archive and assets intact.
No WebViewer, extensions, credentials, robot commands or build-server requests.
"""
import importlib.util,json,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('mit_block_helpers',HERE.parent/'mit_app/rebuild_aia.py')
h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
T=h.text;N=h.number;B=h.boolean;G=h.global_get;S=h.global_set;C=h.chain;I=h.if_block
cg=h.comp_get;cs=h.comp_set;M=h.method

def L(*a):return h.block('lists_create_with',h.mutation(f'items="{len(a)}"')+''.join(h.val(f'ADD{i}',x) for i,x in enumerate(a)))
def D(**kw):return h.block('dictionaries_create_with',h.mutation(f'items="{len(kw)}"')+''.join(h.val(f'ADD{i}',h.block('pair',h.val('KEY',T(k))+h.val('VALUE',v))) for i,(k,v) in enumerate(kw.items())))
def get(d,k,default=None):return h.block('dictionaries_lookup',h.val('DICT',d)+h.val('KEY',T(k))+h.val('NOTFOUND',default if default is not None else T('')))
def eq(a,b):return h.compare(a,'EQ',b)
def ne(a,b):return h.compare(a,'NEQ',b)
def both(a,b):return h.logic(a,'AND',b)
def add(a,b):return h.block('math_add',h.mutation('items="2"')+h.val('NUM0',a)+h.val('NUM1',b))
def sub(a,b):return h.block('math_subtract',h.val('A',a)+h.val('B',b))
def neg(a):return h.arithmetic(N(-1),'MULTIPLY',a)
def minimum(a,b):return h.block('math_on_list',h.mutation('items="2"')+h.field('OP','MIN')+h.val('NUM0',a)+h.val('NUM1',b))
def gt(a,b):return h.block('math_compare',h.field('OP','GT')+h.val('A',a)+h.val('B',b))
def now():return M('DriveClock','Clock','SystemTime')
def label(name,text):return h.label(name,uid(),text,color='&HFF1E293B',size=16)
_u=100

def uid():
 global _u;_u+=1;return _u

def button(name,text,width='-2',color='&HFF2563EB'):
 return h.button(name,uid(),text,bg=color,color='&HFFFFFFFF',size=16,width=width,height=52)
def box(name,hint,text='',secret=False):
 return h.component(name,'PasswordTextBox' if secret else 'TextBox',uid(),version=5 if secret else 14,
     Width='-2',Height='48',Hint=hint,Text=text,FontSize='16',BackgroundColor='&HFFFFFFFF',TextColor='&HFF1E293B')
def col(name,children,visible=True):return h.column(name,uid(),children,bg='&HFFF4F7FB',visible=visible,scroll=True)
def row(name,children):return h.row(name,uid(),children,bg='&HFFF4F7FB')
def textlabel(name,value):return cs(name,'Label','Text',value)
def proc(name,body,args=()):
 h.PROC_ARGS[name]=args;return h.proc(name,body,args=args,x=20,y=50)
def call(name,*args):return h.call(name,args)
def event(inst,kind,event,body):return h.event(inst,kind,event,body,450,50)
def encode(d):return M('WebAuth','Web','JsonObjectEncode',(d,))
def headers():return L(L(T('Content-Type'),T('application/json')),L(T('X-AGV-Token'),G('token')))
def req(web,path,data=None,raw=False):
 return C([cs(web,'Web','Url',h.join(cg('Host','TextBox','Text'),T(path))),cs(web,'Web','RequestHeaders',headers()),
     M(web,'Web','Get') if data is None else M(web,'Web','PostText',((data if raw else encode(data)),))])
def motion(web,linear,angular):
 return C([S('motionSeq',add(G('motionSeq'),N(1))),req(web,'/api/v1/teleop',D(linear=linear,angular=angular,ttl_ms=N(250),
     connection_id=G('connection'),command_epoch=G('epoch'),sequence=G('motionSeq')))])
def page(p):
 return C([call('Release'),*[cs('Page'+n,'VerticalScrollArrangement','Visible',B(n==p)) for n in ('Dashboard','Manual','Settings')]])

def build(flavor):
 h.counter=0;h.PROC_ARGS.update(Drive=('linear','angular'))
 name='TOTET_AGV_MIT_V3_'+flavor
 root=HERE/'releases'/('coursework' if flavor=='COURSEWORK' else 'public')
 src=root/'source';pkg=src/'src/appinventor/ai_nhomtote'/name;pkg.mkdir(parents=True,exist_ok=True)
 login=col('PageLogin',[label('LoginTitle','ĐĂNG NHẬP HỌC PHẦN'),box('User','Tên đăng nhập'),box('Password','Mật khẩu',secret=True),
    button('ShowPassword','HIỆN / ẨN MẬT KHẨU'),button('Login','ĐĂNG NHẬP')],flavor=='COURSEWORK')
 dashboard=col('PageDashboard',[label('DashboardTitle','TRẠNG THÁI ROBOT'),label('ConnectionState','OFFLINE — chưa có dữ liệu'),
    label('Telemetry','Chưa nhận telemetry từ Pi'),label('Quality','Odometry UNTRUSTED khi encoder chưa nghiệm thu')],flavor=='PUBLIC')
 manual=col('PageManual',[label('ManualTitle','ĐIỀU KHIỂN THỦ CÔNG'),label('Authority','Chưa có phiên PIN / quyền WEB'),
    button('SelectWeb','NHẬN QUYỀN WEB — STOP TRƯỚC'),button('Monitor','CHỈ GIÁM SÁT'),
    h.component('PhysicalCheck','CheckBox',uid(),version=2,Text='Tôi đã kiểm tra STOP vật lý và khu vực thử',FontSize='16',Width='-2'),
    button('Arm','ARM — XÁC NHẬN CỦA OPERATOR'),
    button('Forward','TIẾN'),row('Directions',[button('Left','TRÁI','-1030'),button('PadStop','DỪNG','-1040','&HFFD64545'),button('Right','PHẢI','-1030')]),
    button('Reverse','LÙI'),row('SpeedButtons',[button('Slower','GIẢM TỐC','-1050'),button('Faster','TĂNG TỐC','-1050')]),
    label('Speed','0.20 / 0.20 m/s; quay 0.15 rad/s'),label('ManualHint','Nhả nút: ZERO. Thiếu approval: không ARM, không chuyển động.')],False)
 settings=col('PageSettings',[label('SettingsTitle','KẾT NỐI & PHIÊN PI'),label('Flavor',flavor),box('Pin','PIN Raspberry Pi',secret=True),
    button('PinLogin','XÁC THỰC PIN PI'),button('Disconnect','NGẮT KẾT NỐI / ĐĂNG XUẤT'),
    label('SettingsHint','PIN và token chỉ giữ trong RAM. Dùng Wi-Fi tin cậy; API HTTP hiện chưa mã hóa.')],False)
 main=h.column('Main',uid(),[row('Tabs',[button('TabDashboard','ROBOT','-1033'),button('TabManual','LÁI XE','-1034'),button('TabSettings','CÀI ĐẶT','-1033')]),
     dashboard,manual,settings],height='-2',bg='&HFFF4F7FB',visible=flavor=='PUBLIC')
 components=[label('Brand','TOTET AGV'),label('Subtitle','ROBOTICS & ARTIFICIAL INTELLIGENCE'),box('Host','Địa chỉ Pi','http://tote-pi.local:8765'),
    label('Message','Chỉ giám sát khi mở ứng dụng'),login,main,button('Emergency','DỪNG KHẨN CẤP',color='&HFFD64545')]
 for web in ('WebAuth','WebLink','WebState','WebTelemetry','WebMotion','WebRelease','WebStop','WebCaps'):
    components.append(h.component(web,'Web',uid(),version=8,Timeout='200' if web in ('WebLink','WebMotion','WebRelease') else '2500'))
 components.extend([h.component('DriveClock','Clock',uid(),version=4,TimerInterval='100',TimerAlwaysFires='False',TimerEnabled='True'),
    h.component('ReadClock','Clock',uid(),version=4,TimerInterval='500',TimerAlwaysFires='False',TimerEnabled='True')])
 scm={'authURL':['ai2.appinventor.mit.edu'],'YaVersion':'233','Source':'Form','Properties':{'$Name':'Screen1','$Type':'Form','$Version':'31','Uuid':'0',
     'AppName':'TOTET AGV','Title':'TOTET AGV','TitleVisible':'False','Sizing':'Responsive','ScreenOrientation':'portrait','Scrollable':'False',
     'BackgroundColor':'&HFFF4F7FB','Theme':'AppTheme','PrimaryColor':'&HFF10243A','AccentColor':'&HFF0F9D92','$Components':components}}
 blocks=[]
 defaults={'token':T(''),'connection':T(''),'epoch':N(0),'linkSeq':N(0),'motionSeq':N(0),'v':N(.2),'linear':N(0),'angular':N(0),
    'owned':B(False),'held':B(False),'armed':B(False),'armRequested':B(False),'busyMotion':B(False),'busyLink':B(False),'busyAuth':B(False),
    'busyState':B(False),'busyTelemetry':B(False),'lastTick':N(0),'lastState':N(0),'motionAt':N(0),'linkAt':N(0),
    'capLinear':N(0),'capAngular':N(0),'capsReady':B(False),'busyCaps':B(False),'authAction':T(''),'response':D(),'state':D()}
 for k,v in defaults.items():blocks.append(h.block('global_declaration',h.field('NAME',k)+h.val('VALUE',v),x=20,y=20))
 blocks.append(proc('Release',C([S('held',B(False)),S('linear',N(0)),S('angular',N(0)),
    I(both(G('owned'),ne(G('connection'),T(''))),motion('WebRelease',N(0),N(0)))])))
 blocks.append(proc('EmergencyStop',C([call('Release'),S('armed',B(False)),S('armRequested',B(False)),
    req('WebStop','/api/v1/stop',D()),textlabel('Message',T('STOP — cần xác nhận ARM mới'))])))
 blocks.append(proc('FailClosed',C([I(G('owned'),call('EmergencyStop')),S('held',B(False)),S('armed',B(False)),S('owned',B(False)),S('armRequested',B(False)),S('token',T('')),S('connection',T('')),
    textlabel('Message',T('MẤT KẾT NỐI / TIMEOUT — dừng; đăng nhập phiên mới'))])))
 blocks.append(proc('Drive',I(both(G('armed'),both(ne(G('connection'),T('')),ne(G('token'),T('')))),
    C([S('linear',h.local_get('linear')),S('angular',h.local_get('angular')),S('held',B(True))]),
    textlabel('Message',T('CHƯA CÓ QUYỀN CHUYỂN ĐỘNG — xem trạng thái ARM/approval'))),('linear','angular')))
 blocks.append(proc('RefreshSpeed',textlabel('Speed',h.join(G('v'),T(' / 0.20 m/s; API max: '),G('capLinear'),T('; quay API max: '),G('capAngular')))))
 # LOGIN is server verified; personal credentials are never embedded in either archive.
 blocks.append(event('ShowPassword','Button','Click',cs('Password','PasswordTextBox','PasswordVisible',h.block('logic_negate',h.val('BOOL',cg('Password','PasswordTextBox','PasswordVisible'))))))
 def auth(action,path,body,raw=False):return I(eq(G('busyAuth'),B(False)),C([S('busyAuth',B(True)),S('authAction',T(action)),req('WebAuth',path,body,raw=raw)]))
 blocks.append(event('Login','Button','Click',auth('course','/api/v1/app/login',D(username=cg('User','TextBox','Text'),password=cg('Password','PasswordTextBox','Text')))))
 blocks.append(event('PinLogin','Button','Click',I(eq(G('connection'),T('')),auth('pin','/api/v1/control/session',D(pin=cg('Pin','PasswordTextBox','Text'))),textlabel('Message',T('Đã có phiên. Ngắt kết nối trước khi đăng nhập lại.')))))
 for btn,source in [('SelectWeb','WEB'),('Monitor',None)]:
    blocks.append(event(btn,'Button','Click',C([call('Release'),auth('source','/api/v1/control/source',D(source=T(source),command_epoch=G('epoch')) if source else h.join(T('{"source":null,"command_epoch":'),G('epoch'),T('}')),raw=source is None)])))
 blocks.append(event('Arm','Button','Click',I(cg('PhysicalCheck','CheckBox','Checked'),C([call('Release'),S('armRequested',B(True)),auth('arm','/api/v1/control/arm',D(confirmed=B(True),physical_stop_released=B(True),connection_id=G('connection'),command_epoch=G('epoch')))]),textlabel('Message',T('Operator cần xác nhận STOP vật lý trước ARM')))))
 blocks.append(event('Disconnect','Button','Click',C([I(G('owned'),call('EmergencyStop')),auth('logout','/api/v1/control/session/logout',D()),S('connection',T('')),S('token',T('')),
    cs('Main','VerticalArrangement','Visible',B(flavor=='PUBLIC')),cs('PageLogin','VerticalScrollArrangement','Visible',B(flavor=='COURSEWORK'))])))
 for btn,lin,ang in [('Forward',minimum(G('v'),G('capLinear')),N(0)),('Reverse',neg(minimum(N(.03),G('capLinear'))),N(0)),('Left',N(0),minimum(N(.15),G('capAngular'))),('Right',N(0),neg(minimum(N(.15),G('capAngular'))))]:
    blocks.append(event(btn,'Button','TouchDown',call('Drive',lin,ang)))
    blocks.append(event(btn,'Button','TouchUp',call('Release')))
    blocks.append(event(btn,'Button','LostFocus',call('Release')))
 for btn in ('PadStop','Emergency'):blocks.append(event(btn,'Button','Click',call('EmergencyStop')))
 for btn,op in [('Slower',-1),('Faster',1)]:
    value=add(G('v'),N(op*.02))
    bounded=h.block('math_on_list',h.mutation('items="2"')+h.field('OP','MIN' if op==1 else 'MAX')+h.val('NUM0',N(.2 if op==1 else 0))+h.val('NUM1',value))
    blocks.append(event(btn,'Button','Click',C([call('Release'),S('v',bounded),call('RefreshSpeed')])))
 for p in ('Dashboard','Manual','Settings'):blocks.append(event('Tab'+p,'Button','Click',page(p)))
 # Foreground Clock pauses in background; a resumed/stalled clock discards held intent.
 tick=C([I(gt(sub(now(),G('lastTick')),N(250)),call('Release')),I(both(G('held'),gt(sub(now(),G('lastState')),N(1000))),call('Release')),S('lastTick',now()),
   I(ne(G('connection'),T('')),C([
    I(both(G('busyLink'),gt(sub(now(),G('linkAt')),N(250))),call('FailClosed')),
    I(eq(G('busyLink'),B(False)),C([S('busyLink',B(True)),S('linkAt',now()),S('linkSeq',add(G('linkSeq'),N(1))),req('WebLink','/api/v1/control/connection',D(action=T('ping'),connection_id=G('connection'),sequence=G('linkSeq')))])),
    I(both(G('busyMotion'),gt(sub(now(),G('motionAt')),N(250))),call('FailClosed')),
    I(both(G('held'),both(G('armed'),both(eq(G('busyMotion'),B(False)),h.block('logic_negate',h.val('BOOL',gt(sub(now(),G('lastState')),N(1000))))))),C([
      S('busyMotion',B(True)),S('motionAt',now()),motion('WebMotion',G('linear'),G('angular'))]))]))])
 blocks.append(event('DriveClock','Clock','Timer',tick))
 blocks.append(event('ReadClock','Clock','Timer',C([I(both(eq(G('capsReady'),B(False)),eq(G('busyCaps'),B(False))),C([S('busyCaps',B(True)),req('WebCaps','/api/v1/control/capabilities')])),
   I(eq(G('busyTelemetry'),B(False)),C([S('busyTelemetry',B(True)),req('WebTelemetry','/api/v1/status')])),
   I(both(ne(G('token'),T('')),eq(G('busyState'),B(False))),C([S('busyState',B(True)),req('WebState','/api/v1/control/state')]))])))
 code=h.local_get('responseCode',event=True);content=h.local_get('responseContent',event=True)
 good=both(gt(code,N(199)),h.block('logic_negate',h.val('BOOL',gt(code,N(299)))))
 decode=S('response',M('WebAuth','Web','JsonTextDecodeWithDictionaries',(content,)))
 def response(web,body,fail=None):
    resets={'WebAuth':'busyAuth','WebState':'busyState','WebTelemetry':'busyTelemetry','WebLink':'busyLink','WebMotion':'busyMotion','WebCaps':'busyCaps'}
    pre=[S(resets[web],B(False))] if web in resets else []
    err=C([I(G('owned'),call('FailClosed')),textlabel('Message',h.join(T('HTTP '),code,T(': '),content))]) if fail is None else fail
    blocks.append(event(web,'Web','GotText',C(pre+[I(good,C([decode,body]),err)])))
    blocks.append(event(web,'Web','TimedOut',C(pre+[call('FailClosed')]) if web not in ('WebTelemetry','WebState') else C(pre+[call('FailClosed'),textlabel('ConnectionState',T('OFFLINE / telemetry timeout'))])))
 loginok=C([cs('Password','PasswordTextBox','Text',T('')),cs('PageLogin','VerticalScrollArrangement','Visible',B(False)),cs('Main','VerticalArrangement','Visible',B(True)),page('Settings')])
 pinok=C([cs('Pin','PasswordTextBox','Text',T('')),S('token',get(G('response'),'token')),S('linkSeq',N(0)),S('motionSeq',N(0)),
    S('busyLink',B(True)),S('linkAt',now()),req('WebLink','/api/v1/control/connection',D(action=T('open'),client_id=T('MIT_'+flavor)))])
 response('WebAuth',I(eq(G('authAction'),T('course')),loginok,I(eq(G('authAction'),T('pin')),pinok,textlabel('Message',T('Yêu cầu đã được API xử lý; chờ trạng thái mới')))))
 response('WebLink',C([S('connection',get(G('response'),'connection_id')),S('epoch',get(G('response'),'command_epoch',N(0))),S('owned',get(G('response'),'source_owner_self',B(False)))]),call('FailClosed'))
 response('WebState',C([S('state',G('response')),S('lastState',now()),S('epoch',get(G('response'),'command_epoch',N(0))),
    S('armed',both(G('armRequested'),get(G('response'),'arm_owned',B(False)))),
    textlabel('Authority',h.join(T('ARM: '),G('armed'),T(' | '),get(G('response'),'reason'),T('\n'),encode(get(G('response'),'arm_gate',D()))))]))
 response('WebTelemetry',C([textlabel('ConnectionState',h.join(T('ROS: '),get(G('response'),'ros_ready',B(False)),T(' | '),get(G('response'),'mode'))),
    textlabel('Telemetry',h.join(T('Owner/MUX: '),encode(get(get(G('response'),'control',D()),'command_mux',D())),T('\nSTOP: '),encode(get(G('response'),'stop_status',D()))))]))
 response('WebCaps',C([S('capLinear',minimum(N(.20),get(get(G('response'),'limits',D()),'linear_mps',N(0)))),S('capAngular',minimum(N(.15),get(get(G('response'),'limits',D()),'angular_radps',N(0)))),S('capsReady',B(True)),call('RefreshSpeed')]))
 response('WebMotion',textlabel('Message',T('Lệnh được API tiếp nhận; không đồng nghĩa vận tốc đo được')))
 response('WebRelease',textlabel('Message',T('ZERO — đã nhả nút')))
 response('WebStop',C([S('armed',B(False)),S('armRequested',B(False)),textlabel('Message',T('STOP — kiểm tra ACK trong trạng thái robot'))]))
 blocks.append(event('Screen1','Form','BackPressed',C([I(G('owned'),call('EmergencyStop')),page('Dashboard')])))
 blocks.append(event('Screen1','Form','ErrorOccurred',C([call('FailClosed'),textlabel('Message',T('LỖI APP — STOP; không tự tiếp tục'))])))
 blocks.append(event('Screen1','Form','Initialize',C([S('lastTick',now()),call('RefreshSpeed')])))
 xml='<xml xmlns="https://developers.google.com/blockly/xml">'+''.join(blocks)+'<yacodeblocks ya-version="233" language-version="36"/></xml>'
 tree=ET.fromstring(xml)
 for i,node in enumerate(tree.iter()):
    if node.tag.endswith('}block'):node.set('id',f'v3_{i}')
 ET.register_namespace('', 'https://developers.google.com/blockly/xml')
 xml=ET.tostring(tree,encoding='unicode')
 (pkg/'Screen1.scm').write_text('#|\n$JSON\n'+json.dumps(scm,ensure_ascii=False,indent=2)+'\n|#\n')
 (pkg/'Screen1.bky').write_text(xml)
 (src/'youngandroidproject').mkdir(exist_ok=True)
 (src/'youngandroidproject/project.properties').write_text(f'main=appinventor.ai_nhomtote.{name}.Screen1\nname={name}\nassets=../assets\nsource=../src\nbuild=../build\nversioncode=30\nversionname=3.0-P0\nuseslocation=False\nandroidminsdk=21\nactionbar=false\nsizing=Responsive\nshowlistsasjson=True\ntheme=AppTheme\n')
 (src/'assets').mkdir(exist_ok=True)
 with zipfile.ZipFile(root/(name+'.aia'),'w',zipfile.ZIP_DEFLATED) as z:
    for p in sorted(src.rglob('*')):
        if p.is_file():z.write(p,p.relative_to(src))
 print(root/(name+'.aia'))

if __name__=='__main__':
 for f in ('COURSEWORK','PUBLIC'):build(f)
