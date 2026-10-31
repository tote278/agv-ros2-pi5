"""Synthetic credentials; never reads the Pi PIN/operator key."""
import hashlib,json,secrets
from fastapi.testclient import TestClient
from agv_mobile_api import create_app


def test_coursework_login_wrong_right_and_no_pin_grant(tmp_path,monkeypatch):
    salt=secrets.token_bytes(16);password='fixture-only-password'
    p=tmp_path/'coursework.json'
    p.write_text(json.dumps({'username':'fixture-user','salt':salt.hex(),'iterations':210000,
        'hash':hashlib.pbkdf2_hmac('sha256',password.encode(),salt,210000).hex()}));p.chmod(0o600)
    monkeypatch.setenv('TOTET_COURSEWORK_CONFIG',str(p))
    app=create_app(mock=True,start_runtime=False);c=TestClient(app)
    assert c.post('/api/v1/app/login',json={'username':'fixture-user','password':'wrong'}).status_code==401
    q=c.post('/api/v1/app/login',json={'username':'fixture-user','password':password})
    assert q.status_code==200,q.text
    assert q.json()['grants_motion'] is False and 'token' not in q.json()
    assert app.state.runtime.arm_owner is None


def test_coursework_unconfigured_fails_closed(tmp_path,monkeypatch):
    monkeypatch.setenv('TOTET_COURSEWORK_CONFIG',str(tmp_path/'missing'))
    c=TestClient(create_app(mock=True,start_runtime=False))
    assert c.post('/api/v1/app/login',json={'username':'x','password':'x'}).status_code==503
