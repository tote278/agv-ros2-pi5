#!/usr/bin/env python3
"""APP-ONLY V3.1: transform preserved native V3 archives; never call backend/build V3.
Coursework login is deliberately a local classroom UI lock, NOT robot authentication.
"""
import copy,importlib.util,json,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('v3_helpers',HERE/'build_native_v3.py');v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
h=v.h;T=v.T;N=v.N;B=v.B;G=v.G;S=v.S;C=v.C;I=v.I;M=v.M;cs=v.cs;cg=v.cg;get=v.get;eq=v.eq;ne=v.ne;both=v.both;add=v.add;sub=v.sub;gt=v.gt;call=v.call
NS={'b':'https://developers.google.com/blockly/xml'}
def C(items):
 # Append to the end of an existing statement chain, never add a second <next>.
 # V3 helper assumed each input was a single statement; reuse here can nest chains.
 first=ET.fromstring(items[0]);tail=first
 for item in items[1:]:
  while tail.find('next/block') is not None:tail=tail.find('next/block')
  tail_next=ET.SubElement(tail,'next');node=ET.fromstring(item);tail_next.append(node);tail=node
 return ET.tostring(first,encoding='unicode')

PAGES=('Dashboard','Manual','Map','Navigation','Settings')
BLOCKED='CHƯA ĐƯỢC CẤP QUYỀN ĐIỀU KHIỂN — policy hiện hành không cấp phiên WEB cho app HTTP.'

def mul(a,b):return h.block('math_multiply',h.mutation('items="2"')+h.val('NUM0',a)+h.val('NUM1',b))
def div(a,b):return h.block('math_division',h.val('A',a)+h.val('B',b))
def trig(op,a):return h.block('math_trig',h.field('OP',op)+h.val('NUM',a))
def field(b,k):return b.find(f'b:field[@name="{k}"]',NS).text

def build(flavor):
 name='TOTET_AGV_MIT_V3_1_'+flavor
 baseline=HERE/'releases'/flavor.lower()/('TOTET_AGV_MIT_V3_'+flavor+'.aia')
 with zipfile.ZipFile(baseline) as z:
  scm=json.loads(z.read(next(n for n in z.namelist() if n.endswith('.scm'))).decode().split('$JSON',1)[1].rsplit('|#',1)[0])
  tree=ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith('.bky'))))
 h.counter=50000;v._u=50000
 def walk(c):
  for x in c:
   yield x;yield from walk(x.get('$Components',[]))
 props=scm['Properties'];comps={c['$Name']:c for c in walk(props['$Components'])}
 def addblock(raw):tree.append(ET.fromstring('<xml xmlns="'+NS['b']+'">'+raw+'</xml>')[0])
 def remove_event(inst,event=None):
  for b in list(tree):
   if b.get('type')=='component_event':
    m=next(x for x in b if x.tag.endswith('mutation'))
    if m.get('instance_name')==inst and (event is None or m.get('event_name')==event):tree.remove(b)
 def ev(inst,kind,event,body):remove_event(inst,event);addblock(v.event(inst,kind,event,body))
 def proc(name,body,args=(),returns=False):
  for b in list(tree):
   if b.get('type','').startswith('procedures_def') and field(b,'NAME')==name:tree.remove(b)
  h.PROC_ARGS[name]=args;addblock(h.proc(name,body,args=args,returns=returns))
 def global_(name,value):
  for b in list(tree):
   if b.get('type')=='global_declaration' and field(b,'NAME')==name:tree.remove(b)
  addblock(h.block('global_declaration',h.field('NAME',name)+h.val('VALUE',value)))
 def text(name,value):return v.textlabel(name,value)
 def show(p):return C([S('page',T(p)),*[cs('Page'+n,'VerticalScrollArrangement','Visible',B(n==p)) for n in PAGES]])
 def request(web,path,body=None):
  url=h.join(G('base'),T(path),T('?app_epoch='),G('netEpoch'))
  return C([cs(web,'Web','Url',url),cs(web,'Web','RequestHeaders',v.headers()),M(web,'Web','Get') if body is None else M(web,'Web','PostText',(v.encode(body),))])
 def poll(web,path,extra=None):return I(eq(G('busy'+web),B(False)),C([S('busy'+web,B(True)),request(web,path)]+(extra or [])))
 def clear_session():return C([S('token',T('')),S('armed',B(False)),S('held',B(False)),S('connection',T('')),S('owned',B(False)),text('PinState',T('PIN: chưa xác thực'))])
 # Strip all requests to undeployed HTTP sessions and all source/ARM acquisition.
 for inst in ('WebLink','WebMotion','WebRelease','SelectWeb','Monitor','Arm','PhysicalCheck'):
  remove_event(inst)
 def prune(items):
  out=[]
  for x in items:
   if x['$Name'] in ('WebLink','WebMotion','WebRelease','SelectWeb','Monitor','Arm','PhysicalCheck','Tabs'):continue
   if '$Components' in x:x['$Components']=prune(x['$Components'])
   out.append(x)
  return out
 props['$Components']=prune(props['$Components'])
 comps={c['$Name']:c for c in walk(props['$Components'])}
 comps['Host'].update(Hint='Địa chỉ API Pi',Text='http://tote-pi.local:8765')
 comps['Authority'].update(Text=BLOCKED,TextColor='&HFFD64545',FontBold='True')
 comps['Speed']['Text']='Chọn 0.10 m/s; quyền motion: NOT AUTHORIZED'
 comps['ManualHint']['Text']='Các nút giữ nguyên thao tác nhưng không gửi vận tốc khi chưa có đường authority production hợp lệ.'
 comps['Brand'].update(FontSize='24',FontBold='True',TextColor='&HFF10243A')
 comps['Subtitle'].update(FontSize='12',TextColor='&HFF0F9D92')
 comps['Message'].update(FontSize='14',Text='APP-ONLY — kết nối để đọc dữ liệu thật')
 # Native content sections and navigation rows; pages scroll independently.
 nav=[v.row('TabsMain',[v.button('TabDashboard','ROBOT','-1033'),v.button('TabManual','LÁI XE','-1034'),v.button('TabMap','BẢN ĐỒ','-1033')]),
      v.row('TabsMore',[v.button('TabNavigation','ĐIỀU HƯỚNG','-1050'),v.button('TabSettings','CÀI ĐẶT','-1050')])]
 comps['Main']['$Components']=nav+comps['Main']['$Components']
 comps['PageDashboard']['$Components']=[v.label('DashboardTitle','GIÁM SÁT AGV'),v.label('ConnectionState','OFFLINE'),
   *[v.label(n,t) for n,t in [('RosState','ROS: N/A'),('MuxState','MUX: N/A'),('ModeState','Chế độ: N/A'),('OwnerState','Nguồn / owner: N/A'),('ArmState','ARM: N/A'),('StopState','STOP: N/A'),('VelocityState','Vận tốc lệnh: N/A'),('LidarState','LiDAR: N/A'),('MapState','Mapping: N/A'),('NavState','Nav2: N/A'),('BatteryState','Pin: N/A'),('Quality','Odometry: UNTRUSTED / chưa nghiệm thu')]]]
 radar=h.component('Radar','Canvas',v.uid(),version=15,Width='-2',Height='260',BackgroundColor='&HFFFFFFFF',PaintColor='&HFF0F9D92',FontSize='13',LineWidth='2')
 mapcanvas=h.component('MapCanvas','Canvas',v.uid(),version=15,Width='280',Height='280',BackgroundColor='&HFFFFFFFF',PaintColor='&HFF2563EB',FontSize='13',LineWidth='2')
 mappage=v.col('PageMap',[v.label('MapTitle','MAP & LIDAR'),v.label('MapInfo','CHƯA CÓ DỮ LIỆU LIDAR/MAP TỪ API'),v.button('RefreshMap','TẢI BẢN ĐỒ'),mapcanvas,
   v.label('PoseInfo','Pose thật: chưa có dữ liệu'),v.label('ScanInfo','CHƯA CÓ DỮ LIỆU LIDAR TỪ HTTP API'),radar,
   v.row('RadarZoom',[v.button('ZoomOut','THU RADAR','-1050'),v.button('ZoomIn','PHÓNG RADAR','-1050')]),v.button('CenterRadar','VỀ GỐC RADAR'),v.label('RadarInfo','Khung tham chiếu base_link; FRONT +X. Vòng tròn là thước đo, không phải scan.')],False)
 navpage=v.col('PageNavigation',[v.label('NavigationTitle','ĐIỀU HƯỚNG NAV2'),v.label('NavReady','NAV2: NOT READY'),v.label('NavWhy','Chưa có quyền gửi Goal từ phiên app'),
   v.box('GoalX','X (m)','0'),v.box('GoalY','Y (m)','0'),v.box('GoalYaw','Yaw (độ)','0'),v.button('PreviewGoal','XEM TỌA ĐỘ ĐÃ CHỌN'),v.label('GoalPreview','Chạm bản đồ để chọn; chưa gửi Goal'),
   v.button('SendGoal','GỬI GOAL — CHƯA CÓ QUYỀN'),v.button('CancelGoal','HỦY GOAL',color='&HFFD64545'),v.label('GoalStatus','Goal: N/A'),v.label('PathStatus','Path: chưa có HTTP endpoint')],False)
 comps['Main']['$Components'].extend([mappage,navpage])
 comps['PageSettings']['$Components'].extend([v.label('PinState','PIN: chưa xác thực'),v.label('ApiState','API: N/A'),v.label('PermissionInfo',BLOCKED)])
 # Connect is explicit; host edits never redirect an existing token to a different host.
 props['$Components'].insert(3,v.button('Connect','KẾT NỐI / KIỂM TRA API'))
 for web in ('WebHealth','WebMeta','WebImage','WebNav','WebCancel'):
  props['$Components'].append(h.component(web,'Web',v.uid(),version=8,Timeout='2500',**({'SaveResponse':'True'} if web=='WebImage' else {})))
 for c in walk(props['$Components']):
  if c['$Type']=='Button' and c['$Name']=='SendGoal':c['Enabled']='False'
  if c['$Type']=='Clock' and c['$Name']=='ReadClock':c['TimerInterval']='1000'
 # Label spacers are native; no icons/assets/HTML.
 def space(items):
  out=[]
  for x in items:
   if '$Components' in x:
    x['$Components']=space(x['$Components'])
   out.append(x)
   if x['$Type'] in ('Button','TextBox','PasswordTextBox') and x['$Name'] not in ('Emergency',):
    out.append(h.component('Gap'+str(v.uid()),'Label',v.uid(),version=5,Text='',Height='6',Width='6'))
  return out
 # Horizontal percentage widths already occupy100%; use95% to leave breathing room.
 for c in walk(props['$Components']):
  if c['$Type']=='Button' and c.get('Width','').startswith('-10'):
   c['Width']=str(int(c['Width'])+2)
 props['$Components']=space(props['$Components'])
 for k,val in {'base':T(''),'netEpoch':N(0),'connected':B(False),'uiUnlocked':B(flavor=='PUBLIC'),'page':T('Dashboard'),'v':N(.1),'mapReady':B(False),'meta':v.D(),'mapImageMeta':v.D(),
     'radarScale':N(30),'panX':N(0),'panY':N(0),'mapX':N(0),'mapY':N(0),'localX':N(0),'localY':N(0),'scanCount':N(0),'pinValid':B(False),'poseCompatible':B(False)}.items():global_(k,val)
 webs=['WebAuth','WebState','WebTelemetry','WebStop','WebCaps','WebHealth','WebMeta','WebImage','WebNav','WebCancel']
 for web in webs:global_('busy'+web,B(False))
 proc('Release',C([S('held',B(False)),S('linear',N(0)),S('angular',N(0))]))
 proc('Drive',C([call('Release'),text('Authority',T(BLOCKED))]),args=('linear','angular'))
 proc('RefreshSpeed',text('Speed',h.join(T('Chọn: '),G('v'),T(' m/s | WEB tối đa: '),v.minimum(N(.1),G('capLinear')),T(' | NOT AUTHORIZED'))))
 proc('EmergencyStop',C([call('Release'),S('armed',B(False)),I(G('connected'),request('WebStop','/api/v1/stop',v.D())),text('Message',T('Đã yêu cầu STOP; chờ status/ACK, không tự coi đã dừng'))]))
 proc('FailClosed',C([call('Release'),clear_session(),text('Authority',T(BLOCKED)),text('Message',T('Mất kết nối hoặc phiên hết hạn — điều khiển vẫn khóa'))]))
 # Local UI-only coursework check; absolutely no credential in Public artifact.
 remove_event('Login');remove_event('ShowPassword')
 if flavor=='COURSEWORK':
  ev('Login','Button','Click',I(both(eq(cg('User','TextBox','Text'),T('2386300006')),eq(cg('Password','PasswordTextBox','Text'),T('2386300006'))),
    C([S('uiUnlocked',B(True)),cs('Password','PasswordTextBox','Text',T('')),cs('PageLogin','VerticalScrollArrangement','Visible',B(False)),cs('Main','VerticalArrangement','Visible',B(True)),show('Settings'),text('Message',T('Login học phần thành công; không cấp quyền robot'))]),text('Message',T('Tên đăng nhập hoặc mật khẩu học phần không đúng'))))
  ev('ShowPassword','Button','Click',cs('Password','PasswordTextBox','PasswordVisible',h.block('logic_negate',h.val('BOOL',cg('Password','PasswordTextBox','PasswordVisible')))))
 else:props['$Components']=[c for c in props['$Components'] if c['$Name']!='PageLogin']
 ev('Connect','Button','Click',I(G('uiUnlocked'),C([clear_session(),S('netEpoch',add(G('netEpoch'),N(1))),S('base',cg('Host','TextBox','Text')),S('connected',B(True)),S('mapReady',B(False)),cs('MapCanvas','Canvas','BackgroundImage',T('')),
   *[cs(w,'Web','Url',T('')) for w in webs],*[S('busy'+w,B(False)) for w in webs],poll('WebHealth','/api/v1/health'),poll('WebCaps','/api/v1/control/capabilities')]),text('Message',T('Đăng nhập học phần trước khi kết nối'))))
 ev('PinLogin','Button','Click',I(both(G('connected'),eq(G('busyWebAuth'),B(False))),C([S('busyWebAuth',B(True)),S('authAction',T('pin')),request('WebAuth','/api/v1/control/session',v.D(pin=cg('Pin','PasswordTextBox','Text'))),cs('Pin','PasswordTextBox','Text',T(''))])))
 logout=[I(both(G('connected'),ne(G('token'),T(''))),request('WebAuth','/api/v1/control/session/logout',v.D())),clear_session(),S('connected',B(False)),S('mapReady',B(False)),cs('MapCanvas','Canvas','BackgroundImage',T('')),text('ConnectionState',T('OFFLINE — đã ngắt kết nối'))]
 if flavor=='COURSEWORK':logout.extend([S('uiUnlocked',B(False)),cs('Main','VerticalArrangement','Visible',B(False)),cs('PageLogin','VerticalScrollArrangement','Visible',B(True))])
 ev('Disconnect','Button','Click',C(logout))
 for p in PAGES:ev('Tab'+p,'Button','Click',show(p))
 for btn,step in [('Slower',-.02),('Faster',.02)]:
  bound=v.minimum(v.minimum(N(.1),G('capLinear')),add(G('v'),N(step))) if step>0 else h.block('math_on_list',h.field('OP','MAX')+h.val('NUM0',N(0))+h.val('NUM1',add(G('v'),N(step))))
  ev(btn,'Button','Click',C([S('v',bound),call('RefreshSpeed')]))
 ev('DriveClock','Clock','Timer',call('Release'))
 ev('ReadClock','Clock','Timer',I(G('connected'),C([poll('WebTelemetry','/api/v1/status'),I(ne(G('token'),T('')),poll('WebState','/api/v1/control/state')),I(eq(G('page'),T('Navigation')),poll('WebNav','/api/v1/nav/readiness'))])))
 def resp(web,body,error=None):
  remove_event(web)
  code=h.local_get('responseCode',event=True);content=h.local_get('responseContent',event=True)
  valid=both(G('connected'),eq(h.local_get('url',event=True),cg(web,'Web','Url')))
  good=both(gt(code,N(199)),h.block('logic_negate',h.val('BOOL',gt(code,N(299)))))
  err=error or C([call('FailClosed'),text('Message',h.join(T('HTTP '),code,T(' — yêu cầu bị từ chối / phiên không hợp lệ')))])
  ev(web,'Web','GotText',I(valid,C([S('busy'+web,B(False)),I(good,C([S('response',M(web,'Web','JsonTextDecodeWithDictionaries',(content,))),body]),err)])))
  ev(web,'Web','TimedOut',I(valid,C([S('busy'+web,B(False)),call('FailClosed'),text('Message',T('TIMEOUT — không có yêu cầu điều khiển nào được gửi lại'))])))
 resp('WebAuth',I(eq(G('authAction'),T('pin')),C([S('token',get(G('response'),'token')),S('pinValid',ne(get(G('response'),'token'),T(''))),I(G('pinValid'),text('PinState',T('PIN đã xác thực; chưa có quyền lái')),text('PinState',T('PIN chưa hợp lệ — API không trả token'))),text('Authority',T(BLOCKED))])))
 resp('WebHealth',C([text('ApiState',h.join(get(G('response'),'api'),T(' / '),get(G('response'),'version'))),text('ConnectionState',h.join(T('HTTP ONLINE | ROS ready: '),get(G('response'),'ros_ready',B(False))))]))
 resp('WebCaps',C([S('capLinear',v.minimum(N(.1),get(get(G('response'),'limits',v.D()),'linear_mps',N(0)))),S('capAngular',v.minimum(N(.15),get(get(G('response'),'limits',v.D()),'angular_radps',N(0)))),S('v',v.minimum(G('v'),G('capLinear'))),call('RefreshSpeed')]))
 resp('WebState',C([S('state',G('response')),I(eq(get(G('response'),'session_valid',B(False)),B(False)),clear_session()),text('Authority',h.join(T(BLOCKED),T('\nAPI: '),get(G('response'),'reason')))]))
 control=get(G('response'),'control',v.D());mux=get(control,'command_mux',v.D());health=get(G('response'),'health',v.D())
 resp('WebTelemetry',C([text('ConnectionState',T('HTTP ONLINE — dữ liệu API, không đồng nghĩa ROS sẵn sàng')),
  *[text(n,val) for n,val in [('RosState',h.join(T('ROS ready: '),get(G('response'),'ros_ready',B(False)))),('MuxState',h.join(T('MUX: '),get(mux,'available',B(False)),T(' / '),get(mux,'phase',T('N/A')))),('ModeState',h.join(T('Chế độ: '),get(G('response'),'mode',T('N/A')))),('OwnerState',h.join(T('Nguồn: '),get(mux,'active_source',T('N/A')),T(' / owner: '),get(control,'source_owner',T('không được API công bố')))),('ArmState',h.join(T('ARM: '),get(control,'armed',B(False)))),('StopState',h.join(T('STOP: '),get(get(G('response'),'stop_status',v.D()),'state',T('N/A')),T(' | confirmed: '),get(get(G('response'),'stop_status',v.D()),'confirmed',B(False)))),('VelocityState',h.join(T('Lệnh MUX: '),v.encode(get(mux,'last_output',T('N/A'))),T(' | vận tốc đo chưa được kiểm chứng'))),('LidarState',h.join(T('LiDAR: '),v.encode(get(health,'lidar',T('N/A'))))),('MapState',h.join(T('Map: '),get(G('response'),'map_state',T('N/A')))),('NavState',h.join(T('Nav2 ready: '),get(G('response'),'navigation_ready',B(False)))),('BatteryState',h.join(T('Pin: '),get(G('response'),'battery_text',T('N/A')))),('GoalStatus',h.join(T('Goal: '),get(G('response'),'nav_state',T('N/A'))))]],
  S('robotPose',get(G('response'),'pose',v.D())),S('poseCompatible',both(eq(get(G('response'),'backend_id'),get(G('meta'),'backend_id')),both(eq(get(G('response'),'map_revision',N(-1)),get(G('meta'),'revision',N(-2))),eq(get(G('meta'),'source'),T('live'))))),call('DrawPose')]))
 global_('robotPose',v.D())
 resp('WebNav',C([text('NavReady',h.join(T('NAV2 READY: '),get(G('response'),'ready',B(False)))),text('NavWhy',h.join(T('Quyền gửi Goal của app chưa có; gate API: '),v.encode(get(G('response'),'reasons',v.L()))))]))
 resp('WebStop',text('Message',T('API đã nhận STOP; xem STOP confirmed trong dashboard')))
 resp('WebCancel',text('Message',T('API đã nhận yêu cầu hủy; theo dõi trạng thái Goal')))
 ev('CancelGoal','Button','Click',I(G('connected'),request('WebCancel','/api/v1/nav/cancel',v.D())))
 ev('SendGoal','Button','Click',text('NavWhy',T('BLOCKED_BY_EXISTING_POLICY — không gửi Goal')))
 ev('PreviewGoal','Button','Click',text('GoalPreview',h.join(T('Chỉ chọn cục bộ: X='),cg('GoalX','TextBox','Text'),T(' m; Y='),cg('GoalY','TextBox','Text'),T(' m; yaw='),cg('GoalYaw','TextBox','Text'),T(' độ. CHƯA GỬI.'))))
 # Radar uses base_link convention +X right/+Y up; no synthetic obstacles.
 cx=add(div(cg('Radar','Canvas','Width'),N(2)),G('panX'));cy=add(N(130),G('panY'))
 proc('DrawRadar',C([M('Radar','Canvas','Clear'),cs('Radar','Canvas','PaintColor',N(-15127253)),
   *[M('Radar','Canvas','DrawCircle',(cx,cy,mul(G('radarScale'),N(rad)),B(False))) for rad in (1,2,3)],
   M('Radar','Canvas','DrawLine',(N(0),cy,cg('Radar','Canvas','Width'),cy)),M('Radar','Canvas','DrawLine',(cx,N(0),cx,N(260))),M('Radar','Canvas','DrawText',(T('FRONT +X'),add(cx,N(12)),sub(cy,N(8)))),M('Radar','Canvas','DrawText',(T('+Y'),add(cx,N(4)),N(18))),text('RadarInfo',h.join(T('Thước đo: '),G('radarScale'),T(' px/m; chưa có scan HTTP.')))]))
 for btn,factor in [('ZoomIn',1.25),('ZoomOut',.8)]:ev(btn,'Button','Click',C([S('radarScale',v.minimum(N(80),h.block('math_on_list',h.field('OP','MAX')+h.val('NUM0',N(10))+h.val('NUM1',mul(G('radarScale'),N(factor)))))),call('DrawRadar')]))
 ev('CenterRadar','Button','Click',C([S('panX',N(0)),S('panY',N(0)),call('DrawRadar')]))
 ev('Radar','Canvas','Dragged',C([S('panX',add(G('panX'),sub(h.local_get('currentX',True),h.local_get('prevX',True)))),S('panY',add(G('panY'),sub(h.local_get('currentY',True),h.local_get('prevY',True)))),call('DrawRadar')]))
 # Bounded parser ready for future HTTP scan data; no endpoint/fixture feeds it live.
 item=h.local_get('point');x=h.block('lists_select_item',h.val('LIST',item)+h.val('NUM',N(1)));y=h.block('lists_select_item',h.val('LIST',item)+h.val('NUM',N(2)))
 loop=h.block('controls_forEach',h.field('VAR','point')+h.val('LIST',h.local_get('points'))+h.stmt('DO',I(gt(N(180),G('scanCount')),C([M('Radar','Canvas','DrawPoint',(add(cx,mul(x,G('radarScale'))),sub(cy,mul(y,G('radarScale'))))),S('scanCount',add(G('scanCount'),N(1)))]))))
 proc('DrawScan',I(eq(h.local_get('frame'),T('base_link')),C([call('DrawRadar'),S('scanCount',N(0)),loop])),('points','frame'))
 # Map fetched only on explicit refresh, separate Web component and revision binding.
 ev('RefreshMap','Button','Click',I(both(G('connected'),eq(G('busyWebImage'),B(False))),poll('WebMeta','/api/v1/map/meta')))
 def map_invalid():return C([S('busyWebImage',B(False)),S('mapReady',B(False)),cs('MapCanvas','Canvas','BackgroundImage',T('')),M('MapCanvas','Canvas','Clear'),text('MapInfo',T('CHƯA CÓ DỮ LIỆU MAP HỢP LỆ TỪ API'))])
 meta=G('meta');w=get(meta,'width',N(0));height=get(meta,'height',N(0));res=get(meta,'resolution',N(0))
 resp('WebMeta',C([S('meta',G('response')),S('mapReady',B(False)),I(both(gt(w,N(0)),both(gt(height,N(0)),gt(res,N(0)))),C([
    S('mapImageMeta',meta),S('busyWebImage',B(True)),cs('MapCanvas','Canvas','Width',v.minimum(N(280),mul(N(280),div(w,height)))),cs('MapCanvas','Canvas','Height',v.minimum(N(280),mul(N(280),div(height,w)))),
    cs('WebImage','Web','Url',h.join(G('base'),T('/api/v1/map/image.png?r='),get(meta,'revision'),T('&e='),get(meta,'backend_id'),T('&app_epoch='),G('netEpoch'))),M('WebImage','Web','Get'),
    text('MapInfo',h.join(T('Nguồn map: '),get(meta,'source'),T(' | '),w,T(' × '),height,T(' | m/ô: '),res))]),map_invalid())]),map_invalid())
 remove_event('WebImage')
 ev('WebImage','Web','GotFile',I(both(G('connected'),eq(h.local_get('url',True),cg('WebImage','Web','Url'))),I(eq(h.local_get('responseCode',True),N(200)),C([S('busyWebImage',B(False)),S('meta',G('mapImageMeta')),cs('MapCanvas','Canvas','BackgroundImage',h.local_get('fileName',True)),S('mapReady',B(True)),call('DrawPose')]),map_invalid())))
 ev('WebImage','Web','TimedOut',map_invalid())
 # Shared coordinate math is generated as Blocks, using origin yaw (MIT trig degrees).
 yaw=mul(get(meta,'origin_yaw',N(0)),N(180/3.141592653589793));co=trig('COS',yaw);si=trig('SIN',yaw)
 u=mul(div(h.local_get('x',True),cg('MapCanvas','Canvas','Width')),w);vv=mul(div(h.local_get('y',True),cg('MapCanvas','Canvas','Height')),height)
 ev('MapCanvas','Canvas','Touched',I(G('mapReady'),C([S('localX',mul(add(u,N(.5)),res)),S('localY',mul(sub(sub(height,vv),N(.5)),res)),
   cs('GoalX','TextBox','Text',add(get(meta,'origin_x',N(0)),sub(mul(co,G('localX')),mul(si,G('localY'))))),
   cs('GoalY','TextBox','Text',add(get(meta,'origin_y',N(0)),add(mul(si,G('localX')),mul(co,G('localY'))))),show('Navigation'),text('GoalPreview',T('Đã chọn tọa độ map; chưa gửi Goal'))])))
 pose=G('robotPose');dx=sub(get(pose,'x',N(0)),get(meta,'origin_x',N(0)));dy=sub(get(pose,'y',N(0)),get(meta,'origin_y',N(0)))
 px=mul(div(sub(div(add(mul(co,dx),mul(si,dy)),res),N(.5)),w),cg('MapCanvas','Canvas','Width'))
 py=mul(div(sub(sub(height,div(sub(mul(co,dy),mul(si,dx)),res)),N(.5)),height),cg('MapCanvas','Canvas','Height'))
 heading=sub(get(pose,'yaw_deg',N(0)),yaw)
 proc('DrawPose',C([M('MapCanvas','Canvas','Clear'),I(both(both(G('mapReady'),G('poseCompatible')),both(eq(get(pose,'available',B(False)),B(True)),eq(get(pose,'frame'),T('map')))),C([
    S('mapX',px),S('mapY',py),M('MapCanvas','Canvas','DrawCircle',(G('mapX'),G('mapY'),N(5),B(True))),M('MapCanvas','Canvas','DrawLine',(G('mapX'),G('mapY'),add(G('mapX'),mul(N(18),trig('COS',heading))),sub(G('mapY'),mul(N(18),trig('SIN',heading))))),text('PoseInfo',h.join(T('Pose map: '),get(pose,'x'),T(', '),get(pose,'y'),T(' | yaw='),get(pose,'yaw_deg'),T(' | odometry UNTRUSTED')))]),text('PoseInfo',T('CHƯA CÓ POSE MAP HỢP LỆ')))]))
 ev('Screen1','Form','Initialize',C([call('Release'),call('RefreshSpeed'),call('DrawRadar')]))
 ev('Screen1','Form','BackPressed',show('Dashboard'))
 ev('Screen1','Form','ErrorOccurred',C([call('FailClosed'),text('Message',T('LỖI APP / DỮ LIỆU — không gửi lại lệnh'))]))
 # Reject stale response callbacks after reconnect; all URLs carry app_epoch.
 # Public has no login component or shared credential; it still requires genuine Pi PIN.
 for i,b in enumerate(tree):b.set('x',str((i%5)*600));b.set('y',str((i//5)*260))
 for i,node in enumerate(tree.iter()):
  # Blockly dispatches child tag names; avoid prefixed html:mutation tags.
  node.tag='{'+NS['b']+'}'+node.tag.split('}')[-1]
  if node.tag.endswith('}block'):node.set('id',f'v31_{i}')
 ET.register_namespace('',NS['b'])
 root=HERE/'releases/v3_1'/flavor.lower();src=root/'source';pkg=src/'src/appinventor/ai_nhomtote'/name;pkg.mkdir(parents=True,exist_ok=True)
 (pkg/'Screen1.scm').write_text('#|\n$JSON\n'+json.dumps(scm,ensure_ascii=False,indent=2)+'\n|#\n')
 (pkg/'Screen1.bky').write_text(ET.tostring(tree,encoding='unicode'))
 (src/'youngandroidproject').mkdir(exist_ok=True)
 (src/'youngandroidproject/project.properties').write_text(f'main=appinventor.ai_nhomtote.{name}.Screen1\nname={name}\nassets=../assets\nsource=../src\nbuild=../build\nversioncode=31\nversionname=3.1-APP-ONLY\nuseslocation=False\nandroidminsdk=21\nactionbar=false\nsizing=Responsive\nshowlistsasjson=True\ntheme=AppTheme\n')
 with zipfile.ZipFile(root/(name+'.aia'),'w',zipfile.ZIP_DEFLATED) as z:
  for f in sorted(src.rglob('*')):
   if f.is_file():
    entry=zipfile.ZipInfo(str(f.relative_to(src)),date_time=(2026,10,19,0,0,0));entry.compress_type=zipfile.ZIP_DEFLATED;entry.external_attr=0o100644<<16
    z.writestr(entry,f.read_bytes())
 print(root/(name+'.aia'))
if __name__=='__main__':
 for flavor in ('COURSEWORK','PUBLIC'):build(flavor)
