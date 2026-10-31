"""V345 regression on actual MUX/teleop and shipped BKY; no physical IO."""
import json
from pathlib import Path
import pytest
import test_v344_cadence as prior
from test_v344_cadence import CadenceRig

# Re-run existing deadman/revoke/epoch/30-tap contracts against the selected AIA.
for name in dir(prior):
    if name.startswith('test_'):globals()[name]=getattr(prior,name)

OUT=Path(__file__).resolve().parents[3]/'logs/mit_v345_20261022'
@pytest.fixture
def cadence(monkeypatch,request):
    r=CadenceRig(monkeypatch)
    try:
        r.own();yield r
    finally:
        path=OUT/'cadence_results.json'
        results=json.loads(path.read_text()) if path.exists() else {}
        results[request.node.name]={'first_loss':r.first_loss,'accepted_inputs':r.accepted,
            'outputs':r.outputs,'mux':r.core.snapshot(),'connection_id':r.state.get('connection'),
            'client':r.state,'arm_count':sum(w['web']=='WebArm' for w in r.wire),
            'release_count':sum((w['body'] or {}).get('action')=='release' for w in r.wire),
            'scope':'Real JS/BKY interpreter/teleop+sequence/MUX core+node methods; synthetic proof/health/IO; NOT_ANDROID'}
        path.write_text(json.dumps(results,indent=2)+'\n');r.close()

def test_hold_60sec_with_jitter_and_telemetry_preserves_lease_and_zero(cadence):
    r=cadence;conn=r.state['connection'];r.press()
    for second in range(60):
        r.callback_delay=(110,150,200,210)[second%4]
        r.elapse(1000)
        assert not r.first_loss and r.core.armed and r.core.source=='WEB'
        assert r.state['connection']==conn and r.state['held']=='forward'
    r.up();r.elapse(300)
    assert r.output==[0.,0.] and r.outputs[-1]['linear']==r.outputs[-1]['angular']==0.
    assert r.core.armed and r.core.lease_id=='a'*32 and r.state['connection']==conn
    assert sum(w['web']=='WebArm' for w in r.wire)==1
    assert not any((w['body'] or {}).get('action') in ('prepare','release','close') for w in r.wire)
    assert max(b['at']-a['at'] for a,b in zip(r.accepted,r.accepted[1:]))<250
