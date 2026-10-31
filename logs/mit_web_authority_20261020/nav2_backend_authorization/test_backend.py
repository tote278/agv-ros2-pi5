"""Staged backend only; never production key, identity, ARM or ROS transport."""
import sys,importlib.util,json,hashlib,copy,time
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
ROOT=Path('/home/nhomtote/robot_ws');HERE=Path(__file__).resolve().parent;STAGE=HERE/'stage'
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src/pi_esp32_bridge'),str(ROOT/'src/totet_command_arbiter'),str(ROOT/'mobile_app/backend')]
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m
issuer=load('commissioning_operator_approval',STAGE/'tools/commissioning_operator_approval.py')
ws=load('mit_sessions',STAGE/'mobile_app/backend/mit_sessions.py')
api=load('agv_mobile_api',STAGE/'mobile_app/backend/agv_mobile_api.py')
api.WORKSPACE=ROOT;api.MOBILE_ROOT=ROOT/'mobile_app';api.WEB_ROOT=ROOT/'mobile_app/web_map';api.CONTROL_ROOT=ROOT/'mobile_app/web_control';api.CONTROL_CONFIG_PATH=ROOT/'mobile_app/config/control_center.yaml';api.MAP_SELECTION_FILE=ROOT/'config/final_map_path.txt'
old=ROOT/'logs/mit_web_authority_20261020/web_release_nav2_fix/tests'
fixtures=load('backend_reuse_fixtures',old/'conftest.py');prior=load('backend_reuse_nav_fixture',old/'test_nav_review.py')
rig=fixtures.rig
review=prior.review

@pytest.fixture
def evidence(tmp_path,monkeypatch):
 root=tmp_path/'TEST_ONLY_BASELINE';root.mkdir()
 mapfile=root/'map_accepted.txt';mapfile.write_text('TEST ONLY accepted map witness, not robot evidence')
 cutoff=root/'cutoff.json';cutoff.write_text(json.dumps({'operator':{'name':'TEST_OPERATOR','approved':True,'scope':'MANUAL_SUPERVISED'},'checks':{'physical_cutoff':True}}))
 records={'map_environment_verified':{'path':str(mapfile),'sha256':hashlib.sha256(mapfile.read_bytes()).hexdigest(),'map_sha256':'d'*64},'physical_cutoff_verified':{'path':str(cutoff),'sha256':hashlib.sha256(cutoff.read_bytes()).hexdigest(),'operator':'TEST_OPERATOR'}}
 monkeypatch.setattr(issuer,'NAV_REUSABLE_EVIDENCE',records,raising=False)
 return records

def test_cli_nav_default_does_not_require_speed020_review(capsys):
 assert issuer.main(['--scope','NAVIGATION_SUPERVISED','--template'])==0
 d=json.loads(capsys.readouterr().out);assert d['command_profile']=='NAV2_EXISTING_V1';assert 'speed_020_verified' not in d['checks'];assert 'measurements' not in d

@pytest.mark.parametrize('failure',[None,'map','hash','operator','symlink'])
def test_backend_reuses_only_hash_verified_approved_evidence(evidence,failure):
 context={'map_sha256':'d'*64};operator='TEST_OPERATOR'
 if failure=='map':context['map_sha256']='e'*64
 if failure=='hash':Path(evidence['physical_cutoff_verified']['path']).write_text('TAMPERED')
 if failure=='operator':operator='ANOTHER_OPERATOR'
 if failure=='symlink':
  p=Path(evidence['physical_cutoff_verified']['path']);raw=p.read_bytes();p.unlink();target=p.with_name('target');target.write_bytes(raw);p.symlink_to(target)
 found=issuer.navigation_reusable_evidence(context,operator)
 assert ('map_environment_verified' in found)==(failure!='map')
 assert ('physical_cutoff_verified' in found)==(failure not in ('hash','operator','symlink'))
 assert not any(k in found for k in ('odometry_validated','stop_under_load_verified','costmap_obstacle_verified','supervised_navigation_trial'))

def test_normalization_never_overwrites_rejected_evidence_or_invents_checks(evidence):
 ctx={'map_sha256':'d'*64};doc={'operator':'TEST_OPERATOR','checks':{'odometry_validated':False},'evidence_files':{}}
 fixed=issuer.normalize_navigation_review(doc,ctx)
 assert doc['checks']=={'odometry_validated':False}
 assert fixed['checks']['map_environment_verified'] is True and fixed['checks']['physical_cutoff_verified'] is True
 assert fixed['checks']['odometry_validated'] is False and 'stop_under_load_verified' not in fixed['checks']
 doc['checks']['physical_cutoff_verified']=False
 fixed=issuer.normalize_navigation_review(doc,ctx);assert fixed['checks']['physical_cutoff_verified'] is False
 doc['checks']['map_environment_verified']=True;doc['evidence_files']['map_environment_verified']={'path':'/TEST_BAD','sha256':'f'*64}
 fixed=issuer.normalize_navigation_review(doc,ctx);assert fixed['evidence_files']['map_environment_verified']['path']=='/TEST_BAD'


def test_missing_physical_result_refused_but_reused_checks_need_no_reentry(review,evidence):
 r,g,s,rs,m,calls,proof,private,request=review;h={'X-AGV-Token':'MOCK_PIN'};client=TestClient(r.test_app)
 for k in evidence:
  request['review']['checks'].pop(k);request['review']['evidence_files'].pop(k)
 context=ws.navigation_review_context(r,'MOCK_PIN');assert sorted(context['reusable_evidence'])==sorted(evidence)
 assert set(context['required_operator_checks'])=={'odometry_validated','stop_under_load_verified','costmap_obstacle_verified','supervised_navigation_trial'}
 request['review']['checks']['stop_under_load_verified']=False
 denied=client.post('/api/v1/navigation/review',headers=h,json=request)
 assert denied.status_code==409;assert denied.json()['detail']['pending_checks']==['stop_under_load_verified'];assert not(private/'motion_approval.json').exists()
 request['review']['checks']['stop_under_load_verified']=True # TEST_ONLY evidence and explicit fake operator confirmation
 signed=client.post('/api/v1/navigation/review',headers=h,json=request);assert signed.status_code==200,signed.text
 actual=json.loads((private/'motion_approval.json').read_text());assert actual['payload']['allowed_sources']==['NAV2']
 audit=next(private.glob('navigation_review_*.json'));aud=json.loads(audit.read_text());assert aud['checks']['physical_cutoff_verified'] is True
 assert actual['payload']['evidence_sha256']==hashlib.sha256(__import__('pi_esp32_bridge.commissioning_authorization',fromlist=['canonical']).canonical(aud)).hexdigest()
 chosen=client.post('/api/v1/control/source',headers=h,json={'source':'NAV2','command_epoch':0});assert chosen.status_code==200
 for _ in range(10):time.sleep(.025);proof();ws.advance_web(r)
 assert m['phase']=='SELECTED' and m['active_source']=='NAV2' and m['armed'] is False and r.arm_owner is None


def test_api_nav_gate_has_one_authority_condition_but_keeps_odom_guard(rig):
 r,g,s,rs,m,calls,proof,private=rig;m.update(active_source='NAV2',phase='SELECTED');s['control']={'command_mux':m}
 gate=r.arm_gate(s);ids=[x['code'] for x in gate['checks']]
 assert ids.count('NAVIGATION_AUTHORIZATION')==1 and 'ODOMETRY_UNVERIFIED' not in ids
 rs['manual_approval'].update(scope='NAVIGATION_SUPERVISED',authorized=True,operation_mode='NAVIGATION_AUTO',allowed_sources=['NAV2'],command_profile='NAV2_EXISTING_V1',limits={'linear_m_s':.1,'reverse_m_s':.08,'angular_rad_s':.3},odometry_trusted=False)
 rs['motion_permitted']=True;assert not api.navigation_transport_ready(s)
 rs['manual_approval']['odometry_trusted']=True;assert api.navigation_transport_ready(s)


def test_reused_grant_still_requires_explicit_arm_goal_and_expires(review,evidence):
 request=review[-1]
 for k in evidence:
  request['review']['checks'].pop(k);request['review']['evidence_files'].pop(k)
 # Actual API/issuer/gate followed by fake operator ARM and fake Action boundary.
 prior.test_web_release_nav_review_issuer_select_arm_goal_contract_fake_only(review)


def test_signed_review_never_selects_from_stale_stop_ack(review,evidence):
 r,g,s,rs,m,calls,proof,private,request=review;h={'X-AGV-Token':'MOCK_PIN'};client=TestClient(r.test_app)
 signed=client.post('/api/v1/navigation/review',headers=h,json=request);assert signed.status_code==200
 source=client.post('/api/v1/control/source',headers=h,json={'source':'NAV2','command_epoch':0});assert source.status_code==200
 rs['stop_transaction'].update(last_stop_sent_mono=time.monotonic()-6.1,last_stop_ack_mono=time.monotonic()-6.)
 ws.advance_web(r)
 assert r.web_manual['phase']=='WAIT_STOP' and m['active_source'] is None and m['armed'] is False and r.arm_owner is None
 r.web_manual['deadline']=time.monotonic()-1;ws.advance_web(r)
 assert r.web_manual['reason']=='WEB_HANDSHAKE_TIMEOUT' and m['armed'] is False and r.arm_owner is None


@pytest.mark.parametrize('field',['checks','evidence_files'])
def test_malformed_review_cannot_sign_or_create_owner(review,field):
 r,g,s,rs,m,calls,proof,private,request=review;request['review'][field]='BAD_SHAPE'
 result=TestClient(r.test_app).post('/api/v1/navigation/review',headers={'X-AGV-Token':'MOCK_PIN'},json=request)
 assert result.status_code==409 and result.json()['detail']['code']=='NAVIGATION_EVIDENCE_REJECTED'
 assert r.source_owner is None and not (private/'motion_approval.json').exists()


def test_web020_template_and_explicit020_measurement_gate_stay_unchanged(capsys):
 assert issuer.main(['--scope','WEB_MANUAL_SESSION','--template'])==0
 web=json.loads(capsys.readouterr().out);assert web['command_profile']=='WEB_MAPPING_020_V1' and 'speed_020_verified' in web['checks']
 with pytest.raises(ValueError,match='Actual speed/STOP'):
  issuer.navigation_review_payload({'operator':'TEST_OPERATOR','command_profile':'NAV2_020_V2'}, {'context':{}})
