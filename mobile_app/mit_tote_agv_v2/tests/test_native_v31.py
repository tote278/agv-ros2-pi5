"""App-only generated Blocks checks; no production requests or ROS imports."""
import json,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
import pytest,math
import test_native_v3 as old
BASE=Path(__file__).resolve().parents[1]/'releases/v3_1'

def archive(flavor='coursework'):
 p=BASE/flavor/('TOTET_AGV_MIT_V3_1_'+flavor.upper()+'.aia')
 with zipfile.ZipFile(p) as z:
  assert z.testzip() is None
  scm=json.loads(z.read(next(n for n in z.namelist() if n.endswith('.scm'))).decode().split('$JSON',1)[1].rsplit('|#',1)[0])
  xml=ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith('.bky'))))
 return scm,xml

class Blocks31(old.Blocks):
 def run(self,b):
  if b is not None:
   t=b.get('type');v=lambda k:self.value(b,k)
   if t=='math_division':return v('A')/v('B')
   if t=='math_trig':return getattr(math,self.field(b,'OP').lower())(math.radians(v('NUM')))
   if t=='component_method' and self.mutation(b).get('component_type')=='Canvas':
    method=self.mutation(b).get('method_name')
    args=[self.run(c.find('b:block',old.NS)) for c in b if c.tag.endswith('}value')]
    self.draws.append((method,args));self.run(b.find('b:next/b:block',old.NS));return None
  return super().run(b)

def rig(monkeypatch):
 monkeypatch.setattr(old,'archive',archive);a=Blocks31();a.draws=[];a.props['Host','Text']='http://mock.invalid';return a

@pytest.mark.parametrize('flavor',['coursework','public'])
def test_native_archive_no_undeployed_routes(flavor):
 scm,xml=archive(flavor);raw=ET.tostring(xml).decode()
 assert '/control/connection' not in raw and '/app/login' not in raw
 assert '/control/local_keyboard' not in raw and '/control/arm' not in raw
 assert 'WebViewer' not in json.dumps(scm)
 if flavor=='public':assert '2386300006' not in raw
 assert 'Canvas' in json.dumps(scm)


def test_coursework_wrong_right_without_http(monkeypatch):
 a=rig(monkeypatch);a.props['User','Text']='2386300006';a.props['Password','Text']='wrong'
 a.event('Login','Click');assert a.g['uiUnlocked'] is False and not a.sent
 a.props['Password','Text']='2386300006';a.event('Login','Click')
 assert a.g['uiUnlocked'] is True and not a.sent and a.g['token']==''


def test_manual_no_requests_even_with_forged_ui_state(monkeypatch):
 a=rig(monkeypatch);a.grant_fixture()
 for name in ('Forward','Reverse','Left','Right'):a.event(name,'TouchDown');a.event(name,'TouchUp')
 a.event('DriveClock','Timer');assert a.sent==[]


def test_no_auto_requests_on_start(monkeypatch):
 a=rig(monkeypatch);a.event('Screen1','Initialize');a.event('ReadClock','Timer')
 assert not a.sent


def test_pin_success_does_not_open_undeployed_connection(monkeypatch):
 a=rig(monkeypatch);a.g.update(connected=True,base='http://mock.invalid',netEpoch=1)
 a.props['Pin','Text']='SYNTHETIC_PIN'
 a.event('PinLogin','Click');assert a.sent[-1][1].split('?')[0].endswith('/control/session')
 url=a.props['WebAuth','Url'];a.event('WebAuth','GotText',url=url,responseCode=200,responseContent='{"token":"synthetic-token"}')
 assert a.g['token']=='synthetic-token' and not a.g['armed']
 assert len(a.sent)==1


def test_pin_rejection_expiry_and_old_callback_fail_closed(monkeypatch):
 a=rig(monkeypatch);a.g.update(connected=True,base='http://mock.invalid',token='old',netEpoch=1)
 a.props['WebAuth','Url']='http://mock.invalid/pin';a.g['authAction']='pin'
 a.event('WebAuth','GotText',url='http://mock.invalid/pin',responseCode=401,responseContent='{}')
 assert a.g['token']=='' and not a.sent
 a.g['connected']=False
 a.event('WebAuth','GotText',url='http://mock.invalid/pin',responseCode=200,responseContent='{"token":"expired"}')
 assert a.g['token']==''


def test_reconnect_never_sends_old_token_to_new_host(monkeypatch):
 a=rig(monkeypatch);a.g.update(uiUnlocked=True,token='old-sensitive',base='http://old.invalid',connected=True)
 a.props['Host','Text']='http://new.invalid';a.event('Connect','Click')
 assert a.g['token']==''
 assert all(x[1].startswith('http://new.invalid/') for x in a.sent)
 assert a.props['WebHealth','RequestHeaders'][-1]==['X-AGV-Token','']


def test_status_expiry_without_control_requests(monkeypatch):
 a=rig(monkeypatch);a.g.update(connected=True,token='SYNTHETIC')
 a.props['WebState','Url']='http://mock.invalid/state'
 a.event('WebState','GotText',url='http://mock.invalid/state',responseCode=200,responseContent='{"session_valid":false}')
 assert a.g['token']=='' and not a.sent


def test_map_touch_uses_origin_resolution_and_rotation(monkeypatch):
 a=rig(monkeypatch)
 a.g.update(mapReady=True,meta={'width':100,'height':100,'resolution':.1,'origin_x':2,'origin_y':3,'origin_yaw':math.pi/2})
 a.props['MapCanvas','Width']=200;a.props['MapCanvas','Height']=200
 a.event('MapCanvas','Touched',x=0,y=0,touchedAnySprite=False)
 assert a.props['GoalX','Text']==pytest.approx(2-9.95)
 assert a.props['GoalY','Text']==pytest.approx(3+.05)
 assert a.sent==[]


def test_radar_no_fake_obstacles_and_pan_zoom(monkeypatch):
 a=rig(monkeypatch);a.props['Radar','Width']=300
 a.event('Screen1','Initialize');assert not any(m=='DrawPoint' for m,_ in a.draws)
 scale=a.g['radarScale'];a.event('ZoomIn','Click');assert a.g['radarScale']>scale
 a.event('Radar','Dragged',currentX=25,prevX=5,currentY=30,prevY=15)
 assert a.g['panX']==20 and a.g['panY']==15
 assert not a.sent


def test_map_error_clears_image(monkeypatch):
 a=rig(monkeypatch);a.g.update(connected=True,mapReady=True)
 a.props['WebMeta','Url']='http://mock.invalid/map'
 a.event('WebMeta','GotText',url='http://mock.invalid/map',responseCode=404,responseContent='{}')
 assert not a.g['mapReady'] and a.props['MapCanvas','BackgroundImage']==''
 assert not a.sent


def test_components_procedures_and_public_have_no_dangling_references():
 for flavor in ('coursework','public'):
  scm,xml=archive(flavor);components={'Screen1':'Form'}
  def walk(items):
   for c in items:
    assert c['$Name'] not in components
    components[c['$Name']]=c['$Type'];walk(c.get('$Components',[]))
  walk(scm['Properties']['$Components'])
  ids=[n.get('id') for n in xml.iter() if n.tag.endswith('}block')]
  assert len(ids)==len(set(ids))
  for n in xml.iter():
   if n.tag.endswith('mutation') and n.get('instance_name'):assert components[n.get('instance_name')]==n.get('component_type')
  definitions={old.Blocks.field(None,b,'NAME') for b in xml if b.get('type','').startswith('procedures_def')}
  for b in xml.iter():
   if b.get('type','').startswith('procedures_call'):assert old.Blocks.mutation(None,b).get('name') in definitions


def test_serialization_has_no_prefixed_mutations_or_split_next_chains():
 for flavor in ('coursework','public'):
  _,xml=archive(flavor)
  for node in xml.iter():
   assert node.tag.startswith('{'+old.NS['b']+'}')
   assert len(node.findall('b:next',old.NS))<=1


def test_saved_map_never_gets_unrelated_live_pose(monkeypatch):
 a=rig(monkeypatch);a.g.update(mapReady=True,poseCompatible=False,
 robotPose={'available':True,'frame':'map','x':1,'y':2,'yaw_deg':0})
 a.run(a.procs['DrawPose'].find('b:statement/b:block',old.NS))
 assert not any(method in ('DrawCircle','DrawLine') for method,_ in a.draws)
 assert not a.sent
