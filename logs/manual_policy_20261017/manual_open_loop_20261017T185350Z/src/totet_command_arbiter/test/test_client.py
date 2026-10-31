import json
from totet_command_arbiter.client import LeaseInput


def state(source='WEB',armed=False):
    return json.dumps({'version':1,'phase':'SELECTED','active_source':source,'lease_id':'a'*32,
                       'armed':armed,'healthy':True,'issued_at':100.,'armed_at_unix':100.})


def test_passive_client_does_not_acquire_or_drive_other_source():
    values=[];c=LeaseInput('WEB',values.append,lambda:1.,lambda:100.)
    assert not c.send(.1,0)
    assert c.update(state('KEYBOARD',True))
    assert not c.send(.1,0)
    assert not values


def test_selected_without_arm_rejects_motion_and_stale_nav_data():
    values=[];c=LeaseInput('WEB',values.append,lambda:1.,lambda:100.)
    c.update(state());assert not c.send(.1,0)
    c.update(state(armed=True));assert not c.send(.1,0,99.9)
    assert c.send(.1,.3)
    assert json.loads(values[0])['lease_id']=='a'*32
    assert json.loads(values[0])['sequence']==1


def test_missing_status_heartbeat_loses_lease():
    mono=[1.];c=LeaseInput('WEB',lambda raw:None,lambda:mono[0],lambda:100.)
    c.update(state(armed=True));mono[0]=1.31
    assert not c.send(.1,0)
