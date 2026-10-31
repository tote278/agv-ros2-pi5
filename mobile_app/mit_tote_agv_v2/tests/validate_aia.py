#!/usr/bin/env python3
"""Offline archive/schema/endpoint validation, never imports or contacts ROS."""
import ast
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

HERE=Path(__file__).resolve().parents[1]
bundle=HERE/'TOTE_AGV_V2.aia'
with zipfile.ZipFile(bundle) as z:
    assert z.testzip() is None
    paths=set(z.namelist())
    required={'youngandroidproject/project.properties','src/appinventor/ai_nhomtote/TOTE_AGV_V2/Screen1.scm','src/appinventor/ai_nhomtote/TOTE_AGV_V2/Screen1.bky','assets/index.html','assets/app.js','assets/engine.js','assets/style.css','assets/coordinates.js'}
    assert required<=paths
    assert all(not x.startswith('/') and '..' not in Path(x).parts for x in paths)
    props=z.read('youngandroidproject/project.properties').decode()
    assert 'main=appinventor.ai_nhomtote.TOTE_AGV_V2.Screen1' in props
    scm=json.loads(re.search(r'\$JSON\s*(\{.*\})\s*\|#',z.read(next(x for x in paths if x.endswith('.scm'))).decode(),re.S)[1])
    bky=ET.fromstring(z.read(next(x for x in paths if x.endswith('.bky'))))
    components={'Screen1':'Form'}
    def walk(cs):
        for c in cs:
            assert c['$Name'] not in components
            components[c['$Name']]=c['$Type'];walk(c.get('$Components',[]))
    walk(scm['Properties']['$Components'])
    ids=[e.get('id') for e in bky.iter() if e.tag.endswith('block')]
    assert len(ids)==len(set(ids))
    for e in bky.iter():
        if e.tag.endswith('mutation') and e.get('instance_name'):
            assert components[e.get('instance_name')]==e.get('component_type')
    defs={e.text for b in bky.iter() if b.get('type','').startswith('procedures_def') for e in b if e.tag.endswith('field') and e.get('name')=='NAME'}
    calls={e.get('name') for b in bky.iter() if b.get('type','').startswith('procedures_call') for e in b if e.tag.endswith('mutation')}
    assert calls<=defs
    assert {'API_Request','API_HandleResponse','EmergencyStop','TeleopStart','TeleopStop','SendGoal','CancelGoal','UpdateSimulation','UpdateElapsedTimer','AddLog'}<=defs
    clocks=[c for c in scm['Properties']['$Components'] if c['$Type']=='Clock']
    assert clocks[0]['TimerAlwaysFires']=='False'
    assert len([c for c in components.values() if c=='Web'])==4
    assert z.read('assets/coordinates.js')==(HERE.parent/'web_map/coordinates.js').read_bytes()
source=(HERE.parent/'backend/agv_mobile_api.py').read_text()
tree=ast.parse(source)
routes=set()
for n in ast.walk(tree):
    if isinstance(n,ast.FunctionDef) or isinstance(n,ast.AsyncFunctionDef):
        for d in n.decorator_list:
            if isinstance(d,ast.Call) and isinstance(d.func,ast.Attribute) and d.args and isinstance(d.args[0],ast.Constant):
                routes.add(d.args[0].value)
used=set(re.findall(r"['\"](/api/v1/[a-zA-Z0-9_/\.]+)['\"]",(HERE/'assets/app.js').read_text()))
assert used<=routes,used-routes
html=(HERE/'assets/index.html').read_text()
assert all(f'data-page="{x}"' in html for x in ['home','manual','map','nav','sensors','logs','settings'])
assert not re.search(r'<svg|font-awesome|material-icons',html,re.I)
assert 'type="password"' in html and 'DỪNG KHẨN CẤP' in html
print(f'MIT_PROJECT_STRUCTURE=PASS components={len(components)} blocks={len(ids)} procedures={len(defs)} endpoints={len(used)}')
print('IMPORT_ON_MIT_SERVICE=NOT_EXECUTED (requires operator account/browser import)')
