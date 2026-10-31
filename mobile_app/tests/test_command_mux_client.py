import json
from command_mux_client import MuxAuthority


def authority(tmp_path):
    p=tmp_path/'MOCK.key';p.write_bytes(b'T'*32);p.chmod(0o600)
    controls=[];inputs=[];stops=[];clock=[10.];wall=[100.]
    c=MuxAuthority(str(p),controls.append,inputs.append,lambda:stops.append(True),lambda:clock[0],lambda:wall[0])
    c.observe(json.dumps({'version':1,'issued_at':100.,'phase':'IDLE','generation':'c'*32,'key_available':True}))
    return c,controls,inputs,stops,clock,wall


def test_missing_key_dashboard_cannot_select_source(tmp_path):
    c=MuxAuthority('',lambda x:None,lambda x:None,lambda:None)
    assert not c.select('WEB')[0]


def test_status_loss_never_reissues_select_after_prior_ack(tmp_path):
    c,controls,inputs,stops,clock,wall=authority(tmp_path)
    assert c.select('WEB')[0]
    c.heartbeat(False,{})
    c.observe(json.dumps({'version':1,'issued_at':100.,'phase':'SELECTED','active_source':'WEB',
                          'lease_id':c.lease,'armed':False,'healthy':False,'generation':'c'*32,'key_available':True}))
    c.heartbeat(False,{})
    clock[0]+=.31;wall[0]+=.31
    c.heartbeat(True,{})
    assert c.source is None and stops==[True]
    count=len(controls)
    c.heartbeat(True,{})
    assert len(controls)==count


def test_stop_revokes_local_web_sender_before_ros_status_arrives(tmp_path):
    c,controls,inputs,stops,clock,wall=authority(tmp_path)
    c.select('WEB')
    c.observe(json.dumps({'version':1,'issued_at':100.,'phase':'SELECTED','active_source':'WEB',
                          'lease_id':c.lease,'armed':True,'healthy':True,'armed_at_unix':100.,'generation':'c'*32,'key_available':True}))
    c.stop()
    assert not c.send(.1,0.)
    assert not inputs


def test_pending_selection_cannot_be_resigned_across_priority_stop_generation(tmp_path):
    c,controls,inputs,stops,clock,wall=authority(tmp_path)
    assert c.select('WEB')[0]
    c.heartbeat(False,{})
    count=len(controls)
    c.observe(json.dumps({'version':1,'issued_at':100.,'phase':'STOPPED',
                          'generation':'d'*32,'key_available':True,'armed':False}))
    c.heartbeat(False,{})
    assert c.source is None and len(controls)==count and stops==[True]
