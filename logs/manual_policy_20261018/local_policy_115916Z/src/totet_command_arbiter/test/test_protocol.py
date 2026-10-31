import json
import pytest
from totet_command_arbiter.protocol import decode_control, sign_control, decode_input


def payload():
    return {'version':1,'action':'select','source':'WEB','lease_id':'a'*32,
            'sequence':1,'issued_at':100.,'armed':False,'context':{},'generation':'c'*32}


def test_without_private_key_no_authority():
    assert decode_control('{}',None,100.) is None


def test_signed_scope_timestamp_and_tamper_are_validated():
    raw=sign_control(payload(),b'T'*32)
    assert decode_control(raw,b'T'*32,100.)==payload()
    assert decode_control(raw,b'T'*32,100.31) is None
    assert decode_control(raw,b'T'*32,99.9) is None
    assert decode_control(raw,b'X'*32,100.) is None
    d=json.loads(raw);d['payload']['armed']=True
    assert decode_control(json.dumps(d),b'T'*32,100.) is None


@pytest.mark.parametrize('raw',['{"linear":NaN}','{"version":1,"version":1}', 'x'*4097])
def test_malformed_or_unbounded_input_is_not_a_command(raw):
    assert decode_input(raw,100.) is None


def test_input_rejects_old_stamps_and_wrong_dimensions():
    d={'version':1,'source':'KEYBOARD','lease_id':'b'*32,'sequence':2,'issued_at':100.,'linear':-.08,'angular':.30}
    assert decode_input(json.dumps(d),100.)==d
    assert decode_input(json.dumps(d),100.26) is None
    d['extra_axis']=.1
    assert decode_input(json.dumps(d),100.) is None
