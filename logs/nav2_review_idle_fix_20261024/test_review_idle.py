"""Actual review handler until context boundary only; never signer/ROS/receipt."""
import copy,sys,threading
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'mobile_app/backend'),str(ROOT/'tools'),str(ROOT/'src/pi_esp32_bridge')]
import mit_sessions as handler
from fastapi import HTTPException
class BeforeSigning(Exception):pass
@pytest.fixture
def rig(monkeypatch):
 raw={'mode':'NAVIGATION','nav_state':'IDLE','active_goal':None,'cancel_pending':False}
 enriched={**raw,'navigation_ready':True}
 mux={'available':True,'armed':False,'last_output':[0.,0.],'active_source':None,'requested_source':None,'graph_errors':[]}
 r=NS(auth=NS(valid=lambda token:True),command_lock=threading.RLock(),command_epoch=2,web_manual=None,source_owner=None,arm_owner=None,local_keyboard=None,previews={'existing':{'kind':'goal'}},bridge=NS(snapshot=lambda:copy.deepcopy(raw),command_mux=NS(snapshot=lambda:copy.deepcopy(mux)),teleop=NS(active=False)),status=lambda:copy.deepcopy(enriched))
 monkeypatch.setattr(handler,'navigation_review_context',lambda *args:(_ for _ in ()).throw(BeforeSigning()))
 return r,raw,enriched,mux

def test_actual_review_uses_derived_readiness_before_signing(rig):
 r,raw,_,_=rig;assert 'navigation_ready' not in raw
 with pytest.raises(BeforeSigning):handler.issue_navigation_review(r,'MOCK_ONLY',{'operator_confirmed':True,'command_epoch':2})
@pytest.mark.parametrize('fault',['epoch','web','source','arm_owner','keyboard','mux_armed','nonzero','mux_source','mux_requested','unavailable','graph','not_ready','goal','cancel','teleop'])
def test_all_existing_real_idle_gates_still_deny(rig,fault):
 r,raw,s,m=rig
 if fault=='epoch':r.command_epoch=3
 if fault=='web':r.web_manual={'MOCK_ONLY':True}
 if fault=='source':r.source_owner='MOCK_ONLY'
 if fault=='arm_owner':r.arm_owner='MOCK_ONLY'
 if fault=='keyboard':r.local_keyboard={'MOCK_ONLY':True}
 if fault=='mux_armed':m['armed']=True
 if fault=='nonzero':m['last_output']=[.01,0.]
 if fault=='mux_source':m['active_source']='NAV2'
 if fault=='mux_requested':m['requested_source']='KEYBOARD'
 if fault=='unavailable':m['available']=False
 if fault=='graph':m['graph_errors']=['MOCK duplicatepublisher']
 if fault=='not_ready':s['navigation_ready']=False
 if fault=='goal':s['active_goal']={'x':1}
 if fault=='cancel':s['cancel_pending']=True
 if fault=='teleop':r.bridge.teleop.active=True
 with pytest.raises(HTTPException) as err:handler.issue_navigation_review(r,'MOCK_ONLY',{'operator_confirmed':True,'command_epoch':2})
 assert err.value.status_code==409 and err.value.detail['code']=='NAVIGATION_REVIEW_REQUIRES_IDLE'

def test_operator_confirmation_and_auth_still_required(rig):
 r,*_=rig
 with pytest.raises(HTTPException) as e:handler.issue_navigation_review(r,'MOCK_ONLY',{'command_epoch':2})
 assert e.value.detail['code']=='NAVIGATION_OPERATOR_CONFIRMATION_REQUIRED'
 r.auth.valid=lambda token:False
 with pytest.raises(HTTPException) as e:handler.issue_navigation_review(r,'MOCK_ONLY',{'operator_confirmed':True})
 assert e.value.status_code==401

def test_read_only_gate_ignores_preview_and_missing_authority_stop_proof(rig):
 r,raw,s,m=rig
 raw['stop_status']={'state':'IDLE'};s['control']={'arm_gate':{'ready':False,'reasons':['SOURCE_NOT_SELECTED','START_PROOF_REQUIRED']},'command_state':'STOPPED'}
 s['nav_state']='IDLE';assert r.previews and m['active_source'] is None
 assert handler.navigation_review_idle_reasons(r,r.command_epoch)==[]
 assert r.source_owner is None and r.arm_owner is None and not r.bridge.teleop.active

def test_reasons_distinguish_epoch_from_motion_and_readiness(rig):
 r,raw,s,m=rig
 assert handler.navigation_review_idle_reasons(r,1)==['STALE_COMMAND_EPOCH']
 s['navigation_ready']=False;assert handler.navigation_review_idle_reasons(r,2)==['NAVIGATION_NOT_READY']
 s['navigation_ready']=True;s['active_goal']={'x':1};assert handler.navigation_review_idle_reasons(r,2)==['GOAL_ACTIVE']

def test_frontend_pre_sign_gate_uses_server_reasons():
 s=(ROOT/'mobile_app/web_control/app.js').read_text();part=s[s.index('async function issueNavigationReview()'):s.index("$('navigationIssue').onclick")]
 assert part.index("c.review_idle?.ready===false")<part.index("api('/api/v1/navigation/review'")
 assert 'navigationApprovalConfirmed' in part and 'acceptance_policy' in part

def test_actual_context_get_reports_gate_without_signing(rig,monkeypatch,tmp_path):
 r,raw,s,m=rig
 raw['robot_safety']={'status':{'context':{'MOCK_ONLY':True},'core_telemetry_fresh':True}}
 r.control_connections={'MOCK_LINK':{'token':'MOCK_ONLY'}};r.connection_live=lambda c:True
 from pi_esp32_bridge import commissioning_authorization as auth
 import commissioning_operator_approval as issuer
 monkeypatch.setattr(auth,'selected_navigation_map_sha',lambda:'a'*64)
 monkeypatch.setattr(issuer,'navigation_reusable_evidence',lambda context:{})
 monkeypatch.setattr(Path,'home',classmethod(lambda cls:tmp_path))
 (tmp_path/'.config/totet/ultrasonic_commissioning').mkdir(parents=True)
 # Restore real function intentionally replaced by common fixture.
 import importlib.util
 spec=importlib.util.spec_from_file_location('context_handler',ROOT/'mobile_app/backend/mit_sessions.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 context=module.navigation_review_context(r,'MOCK_ONLY')
 assert context['review_idle']=={'ready':True,'reasons':[]}
 assert context['grants_arm'] is False and context['grants_motion'] is False
 assert r.source_owner is None and r.arm_owner is None
 assert not list(tmp_path.rglob('*receipt*'))
 s['active_goal']={'x':1}
 assert module.navigation_review_context(r,'MOCK_ONLY')['review_idle']=={'ready':False,'reasons':['GOAL_ACTIVE']}
