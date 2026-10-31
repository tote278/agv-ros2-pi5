"""Archive/schema checks; not an official MIT import, Android or APK build."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

OUT=Path(__file__).resolve().parents[1]/'releases/v3_4_4'
NS={'b':'https://developers.google.com/blockly/xml'}


def check_archive(out, project_name, version):
    OUT = out
    with zipfile.ZipFile(OUT/(project_name+'.aia')) as z:
        assert z.testzip() is None
        for name in z.namelist():
            assert not Path(name).is_absolute() and '..' not in Path(name).parts
            assert z.read(name)==(OUT/'source'/name).read_bytes()
        props=z.read('youngandroidproject/project.properties').decode()
        assert f'name={project_name}\n' in props and f'versionname={version}\n' in props
        scm=json.loads(z.read(next(n for n in z.namelist() if n.endswith('.scm'))).decode().split('$JSON')[1].rsplit('|#',1)[0])
        tree=ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith('.bky'))))
    components={'Screen1':{'$Type':'Form'}}
    def walk(items):
        for c in items:
            assert c['$Name'] not in components
            components[c['$Name']]=c;walk(c.get('$Components',[]))
    walk(scm['Properties']['$Components'])
    clocks=[c for c in components.values() if c['$Type']=='Clock']
    assert len(clocks)==1 and clocks[0]['TimerInterval']=='100' and clocks[0]['TimerAlwaysFires']=='False'
    assert components['TinyDB1']['Namespace']=='TOTET_AGV_MIT_V3_4'
    blocks=tree.findall('.//b:block',NS)
    assert len(blocks)==len({b.get('id') for b in blocks})
    globals_={b.find('b:field[@name="NAME"]',NS).text for b in tree if b.get('type')=='global_declaration'}
    procs={b.find('b:field[@name="NAME"]',NS).text for b in tree if b.get('type','').startswith('procedures_def')}
    events=set()
    for b in blocks:
        if b.get('type') in ('lexical_variable_get','lexical_variable_set'):
            name=b.find('b:field[@name="VAR"]',NS).text
            if name.startswith('global '):assert name[7:] in globals_
        for m in b.findall('b:mutation',NS):
            if m.get('instance_name'):assert components[m.get('instance_name')]['$Type']==m.get('component_type')
            if b.get('type','').startswith('procedures_call'):assert m.get('name') in procs
            if b.get('type')=='component_event':
                key=m.get('instance_name'),m.get('event_name');assert key not in events;events.add(key)
    for name,c in components.items():
        if c['$Type']=='Web':assert (name,'GotText') in events and (name,'TimedOut') in events
    assert ('ForegroundClock','Timer') in events and ('NativeEmergency','Click') in events


def test_components_blocks_events_preferences_and_asset_contents():
    check_archive(OUT, "TOTET_AGV_MIT_V3_4_4", "3.4.4")
