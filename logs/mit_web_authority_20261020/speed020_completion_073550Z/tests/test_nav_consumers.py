import sys,time,json
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
ROOT=Path('/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/speed020_completion_073550Z/stage');sys.path[:0]=[str(ROOT/'src/pi_esp32_bridge'),str(ROOT/'src/totet_command_arbiter'),str(ROOT/'tools'),str(ROOT/'mobile_app/backend')]
from test_nav_scope import payload
from pi_esp32_bridge import commissioning_authorization as a
from totet_command_arbiter.node import CommandArbiter,manual_trial_metadata
from totet_command_arbiter.client import LeaseInput

def nav_node():
 g=a.AuthorizationGate('BOOT','a'*64,key=b'X'*32);p=payload(g);assert g.accept(a.sign_payload(p,b'X'*32),scope=a.NAV_SCOPE,stationary=True,independent_stop_ready=True)
 n=object.__new__(CommandArbiter);n.key=b'X'*32;n.guard_at=time.monotonic();n.graph=lambda:[];n.mux=NS(source='NAV2',pending=None)
 n.authority_context={**g.context(),**{k:p[k] for k in ('navigation_session_id','client_sha256','map_sha256')}}
 n.guard={'ultrasonic_role':'OPTIONAL_TELEMETRY','context':g.context(),'core_telemetry_fresh':True,'motion_permitted':True,
 'manual_approval':g.manual_snapshot(),'uart':{'command_protocol':'R1','stop_confirmation_pending':False},
 'command_boundary':{'require_arbiter':True,'owner_fault':False},'stop_transaction':{'navigation_start_ready':True,'last_stop_ack_mono':time.monotonic()}}
 return n

def test_nav_mux_admission_and_adapter_limits():
 n=nav_node();assert n.health()[:2]==(True,True);assert manual_trial_metadata(n.guard['manual_approval'])[0]
 c=LeaseInput('NAV2',lambda _:None);c.update(json.dumps({'version':1,'issued_at':time.time(),'lease_id':'f'*32,'active_source':'NAV2','phase':'SELECTED','armed':True,'healthy':True,'motion_authorized':True,'command_profile':a.NAV_PROFILE,'command_limits':a.NAV_LIMITS,'armed_at_unix':0}))
 assert c.send(.10,.30);assert not c.send(.11,0);c.source='WEB';assert not c.send(.05,0)

@pytest.mark.parametrize('fault',['client_sha256','map_sha256','navigation_session_id','source','stale','uart','revoked'])
def test_nav_mux_fails_closed(fault):
 n=nav_node()
 if fault in ('client_sha256','map_sha256','navigation_session_id'):n.authority_context[fault]='wrong'
 if fault=='source':n.mux.source='WEB'
 if fault=='stale':n.guard_at-=1
 if fault=='uart':n.guard['uart']['stop_confirmation_pending']=True
 if fault=='revoked':n.guard['manual_approval']['authorized']=False
 assert n.health()[0] is False

def test_map_identity_changes_invalidate_binding(tmp_path):
 from PIL import Image
 image=tmp_path/'map.pgm';Image.new('L',(10,10),255).save(image);y=tmp_path/'map.yaml';y.write_text('image: map.pgm\nresolution: 0.05\norigin: [0,0,0]\n');selection=tmp_path/'selected';selection.write_text(str(y))
 before=a.selected_navigation_map_sha(selection);assert len(before)==64;Image.new('L',(10,10),0).save(image);assert a.selected_navigation_map_sha(selection)!=before

def test_official_issuer_requires_actual_evidence_files(tmp_path):
 from commissioning_operator_approval import navigation_review_payload
 context={'context':{'host_boot_id':'BOOT'},'navigation_session_id':'b'*32,'client_sha256':'c'*64,'map_sha256':'d'*64}
 review={'operator':'MOCK_OPERATOR','checks':{k:True for k in a.NAV_CHECKS},'evidence_files':{}}
 with pytest.raises(ValueError):navigation_review_payload(review,context)
 import hashlib
 p=tmp_path/'MOCK_ONLY.txt';p.write_text('MOCK software test, not physical evidence');review['evidence_files']={k:{'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for k in a.NAV_CHECKS}
 result=navigation_review_payload(review,context);assert result['scope']==a.NAV_SCOPE and result['allowed_sources']==['NAV2']
 review['checks']['odometry_validated']=False
 with pytest.raises(ValueError):navigation_review_payload(review,context)
