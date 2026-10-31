"""Source integration fences, independent of production runtime/lifespan."""
import ast,hashlib,json,sys,threading,os
from pathlib import Path
import pytest
S=Path(__file__).parents[1];REPORT=S.parent
sys.path.insert(0,str(S/'mobile_app/backend'))

def test_all_frozen_production_files_unchanged():
    root=REPORT.parents[1]
    reference=Path(os.environ.get('TOTET_PRODUCTION_SHA_REFERENCE',str(REPORT/'baseline_sha.json')))
    for name,h in json.loads(reference.read_text()).items():
        assert hashlib.sha256((root/name).read_bytes()).hexdigest()==h,name


def test_no_added_ros_motor_or_action_client_or_publisher():
    before=ast.parse((REPORT/'baseline/mobile_app/backend/agv_mobile_api.py').read_text())
    after=ast.parse((S/'mobile_app/backend/agv_mobile_api.py').read_text())
    def interfaces(tree):return [ast.dump(n,include_attributes=False) for n in ast.walk(tree) if isinstance(n,ast.Call) and (isinstance(n.func,ast.Attribute) and n.func.attr in ('create_publisher','create_subscription','create_client') or isinstance(n.func,ast.Name) and n.func.id=='ActionClient')]
    assert interfaces(before)==interfaces(after)


def test_rviz_admission_and_authority_methods_byte_equivalent_ast():
    before=ast.parse((REPORT/'baseline/mobile_app/backend/agv_mobile_api.py').read_text())
    after=ast.parse((S/'mobile_app/backend/agv_mobile_api.py').read_text())
    names=['admit_rviz_goal','require_navigation_client','require_motion','navigation_motion_ready','navigation_session_continuation','arm_gate','invalidate_for_relocalization']
    def found(tree,name):return ast.dump(next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name==name),include_attributes=False)
    for name in names:assert found(before,name)==found(after,name),name


def test_shadow_production_gates_closed():
    gate=json.loads((S/'hybrid_ai/SHADOW_GATES.json').read_text())
    for k in ['operator_shadow_approved','quality_qualified','ray_contract_verified','timing_tf_verified','production_execution_allowed']:assert gate[k] is False


def test_mission_worker_never_awaits_planner_in_safety_tick():
    t=ast.parse((S/'mobile_app/backend/agv_mobile_api.py').read_text())
    worker=next(n for n in ast.walk(t) if isinstance(n,ast.FunctionDef) and n.name=='_command_worker')
    calls=[ast.unparse(n) for n in ast.walk(worker) if isinstance(n,ast.Call)]
    assert 'self.mission_pulse.pulse()' in calls and 'self.mission.tick()' not in calls


def test_history_has_no_pin_token_or_receipt(tmp_path):
    from test_mission import Ports,prep,start
    from mission_core import Mission
    p=Ports();m=Mission(p,history_dir=tmp_path);start(m,prep(m))
    assert m.flush_history(1.) # Atomic writer is intentionally outside command_lock.
    data=json.loads(next(tmp_path.glob('*.json')).read_text())
    assert not any(k in json.dumps(data) for k in ['TEST_PIN','"token"','"receipt"','"pin"'])


def test_copied_encoder_exact_hash_and_config_limits():
    root=REPORT.parents[1]
    assert (S/'hybrid_ai/observation.py').read_bytes()==(root/'totet_nav_ai_v1/environments/observation.py').read_bytes()
    cfg=json.loads((S/'hybrid_ai/model_config.json').read_text())
    assert cfg['beams']==36 and cfg['limits']=={'linear':.1,'angular':.3,'accel_linear':.25,'accel_angular':.5,'decel_linear':.3,'decel_angular':.6}
