"""V3.2 generated Blocks only, synthetic HTTP, never connects to production."""
import json,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
import pytest
import test_native_v31 as prev
old=prev.old
BASE=Path(__file__).resolve().parents[1]/'releases/v3_2'

def archive(flavor='coursework'):
 with zipfile.ZipFile(BASE/flavor/('TOTET_AGV_MIT_V3_2_'+flavor.upper()+'.aia')) as z:
  assert z.testzip() is None
  scm=json.loads(z.read(next(n for n in z.namelist() if n.endswith('.scm'))).decode().split('$JSON')[1].rsplit('|#')[0])
  xml=ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith('.bky'))))
 return scm,xml

class B32(prev.Blocks31):
 def run(self,b):
  if b is not None and b.get('type')=='component_method' and self.mutation(b).get('component_type')=='Clock':return 10000
  return super().run(b)

@pytest.fixture
def a(monkeypatch):
 monkeypatch.setattr(old,'archive',archive);x=B32();x.draws=[]
 x.props['PhysicalCheck32','Checked']=False
 return x

def own(a):
 a.g.update(connected=True,token='TEST_ONLY',page='Manual',connection='server-id',webReady=True,armed=True,
 commandEpoch=2,lastTick=10000,lastStateAt=10000,capLinear=.1,capAngular=.15)


def test_start_and_wrong_pin_or_unchecked_cannot_acquire(a):
 a.event('Screen1','Initialize');a.event('Acquire32','Click')
 assert not a.sent and not a.g['armed']
 a.g.update(connected=True,token='TEST_ONLY');a.event('Acquire32','Click');assert not a.sent


def test_explicit_acquire_not_startup_arm(a):
 a.g.update(connected=True,token='TEST_ONLY',base='http://mock.invalid')
 a.props['PhysicalCheck32','Checked']=True;a.event('Acquire32','Click')
 assert len(a.sent)==1 and '/control/connection' in a.sent[0][1]
 assert not a.g['armed']


def test_nonowner_no_nonzero(a):
 a.g.update(connected=True,page='Manual');a.event('Forward','TouchDown');a.event('DriveClock','Timer')
 assert not a.sent


def test_touchup_zero_and_stale_command_sequence(a):
 own(a);a.event('Forward','TouchDown');a.event('DriveClock','Timer')
 assert a.sent[-1][2]['linear']==.1
 first=a.sent[-1][2]['sequence']
 a.event('Forward','TouchUp');assert a.sent[-1][2]['linear']==0 and a.sent[-1][2]['angular']==0
 assert a.sent[-1][2]['sequence']>first and not a.g['held']


def test_background_timer_gap_releases_not_replays(a):
 own(a);a.g.update(held=True,linear=.1,lastTick=9000)
 a.event('LeaseClock32','Timer')
 assert not a.g['held'] and not a.g['armed']
 assert any('/web_authority' in x[1] and x[2]['action']=='release' for x in a.sent)
 assert not any(x[2].get('linear',0) for x in a.sent)


def test_map_navigation_releases(a):
 own(a);a.event('TabMap','Click')
 assert a.g['page']=='Map' and not a.g['held'] and not a.g['webReady']
 assert any('/web_authority' in x[1] for x in a.sent)


def test_network_timeout_no_arm_retry(a):
 own(a);a.g.update(held=True,armIntent=True);a.event('WebPing32','TimedOut')
 a.event('DriveClock','Timer')
 assert not a.g['held'] and not a.g['armIntent'] and not a.sent


def test_unique_globals_components_and_no_public_credential():
 for flavor in ('coursework','public'):
  scm,xml=archive(flavor)
  names=[old.Blocks.field(None,x,'NAME') for x in xml if x.get('type')=='global_declaration']
  assert len(names)==len(set(names))
  declared=set(names)
  for n in xml.iter():
   if n.get('type') in ('lexical_variable_get','lexical_variable_set'):
    name=old.Blocks.field(None,n,'VAR')
    if name.startswith('global '):assert name[7:] in declared,name
   assert len(n.findall('b:next',old.NS))<=1
  assert 'WebViewer' not in json.dumps(scm)
  if flavor=='public':assert '2386300006' not in ET.tostring(xml).decode()


def test_arm_transition_once_waits_server_mux_confirmation(a):
 own(a);a.g.update(armed=False,webReady=False,armIntent=True,armSent=False)
 a.props['PhysicalCheck32','Checked']=True;a.props['WebState','Url']='http://mock.invalid/state'
 response={'session_valid':True,'arm_owned':False,'command_epoch':2,'web_authority':{'phase':'READY','ready':True,'armed':False}}
 for _ in range(2):a.event('WebState','GotText',url='http://mock.invalid/state',responseCode=200,responseContent=json.dumps(response))
 assert sum('/control/arm' in x[1] for x in a.sent)==1
 assert a.g['armed'] is False
 a.props['WebArm32','Url']='http://mock.invalid/arm'
 a.event('WebArm32','GotText',url='http://mock.invalid/arm',responseCode=200,responseContent='{"armed":true}')
 assert a.g['armed'] is False
 response['arm_owned']=True;response['web_authority']['armed']=True
 a.event('WebState','GotText',url='http://mock.invalid/state',responseCode=200,responseContent=json.dumps(response))
 assert a.g['armed'] is True


def test_drive_timer_cannot_replay_before_lease_timer_after_pause(a):
 own(a);a.g.update(held=True,linear=.1,lastTick=9600)
 a.event('DriveClock','Timer')
 assert not a.g['held']
 assert all(x[2].get('linear',0)==0 and x[2].get('angular',0)==0 for x in a.sent)


def test_reconnect_invalidates_old_callbacks_and_acquire_pending(a):
 own(a);a.g.update(uiUnlocked=True,acquiring=True,armIntent=True)
 a.props['Host','Text']='http://new.invalid'
 a.props['WebLink32','Url']='http://old.invalid/link'
 a.event('Connect','Click')
 assert not a.g['acquiring'] and not a.g['armIntent'] and a.g['connection']==''
 count=len(a.sent)
 a.event('WebLink32','GotText',url='http://old.invalid/link',responseCode=200,responseContent='{"connection_id":"old"}')
 assert a.g['connection']=='' and len(a.sent)==count
