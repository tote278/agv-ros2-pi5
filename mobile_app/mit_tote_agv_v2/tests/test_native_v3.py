"""Offline structural checks and small Blocks interpreter, NOT MIT import/Android proof.
HTTP methods are recorded only; no network, ROS or robot transport.
"""
import json,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1]/'releases'
NS={'b':'https://developers.google.com/blockly/xml'}


def archive(flavor='coursework'):
    p=next((ROOT/flavor).glob('*.aia'))
    with zipfile.ZipFile(p) as z:
        assert z.testzip() is None
        scm=json.loads(z.read(next(n for n in z.namelist() if n.endswith('.scm'))).decode().split('$JSON',1)[1].rsplit('|#',1)[0])
        xml=ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith('.bky'))))
    return scm,xml


class Blocks:
    def __init__(self):
        self.scm,self.xml=archive();self.g={};self.local={};self.props={};self.sent=[];self.time=1000
        self.procs={self.field(b,'NAME'):b for b in self.xml if b.get('type','').startswith('procedures_def')}
        for b in self.xml:
            if b.get('type')=='global_declaration':self.g[self.field(b,'NAME')]=self.value(b,'VALUE')
        self.props[('Host','Text')]='http://test.invalid';self.g['lastTick']=self.g['lastState']=self.time
    def field(self,b,n):return b.find(f'b:field[@name="{n}"]',NS).text
    def child(self,b,kind,name):
        e=b.find(f'b:{kind}[@name="{name}"]/b:block',NS);return e
    def value(self,b,n):return self.run(self.child(b,'value',n))
    def mutation(self,b):return next(c for c in b if c.tag.endswith('mutation'))
    def run(self,b):
        if b is None:return None
        t=b.get('type');v=lambda n:self.value(b,n);result=None
        if t=='text':return self.field(b,'TEXT') or ''
        if t=='math_number':return float(self.field(b,'NUM'))
        if t=='logic_boolean':return self.field(b,'BOOL')=='TRUE'
        if t=='lexical_variable_get':
            name=self.field(b,'VAR');return self.g[name[7:]] if name.startswith('global ') else self.local[name]
        if t=='logic_negate':return not v('BOOL')
        if t in ('logic_compare','math_compare'):
            a,c=v('A'),v('B');return {'EQ':lambda:a==c,'NEQ':lambda:a!=c,'GT':lambda:a>c,'LT':lambda:a<c}[self.field(b,'OP')]()
        if t=='logic_operation':return (v('A') and v('B')) if self.field(b,'OP')=='AND' else (v('A') or v('B'))
        if t=='math_add':return v('NUM0')+v('NUM1')
        if t=='math_subtract':return v('A')-v('B')
        if t=='math_multiply':return v('NUM0')*v('NUM1')
        if t=='math_on_list':return (min if self.field(b,'OP')=='MIN' else max)(v('NUM0'),v('NUM1'))
        if t=='text_join':return ''.join(str(v('ADD'+str(i))) for i in range(int(self.mutation(b).get('items'))))
        if t=='lists_create_with':return [v('ADD'+str(i)) for i in range(int(self.mutation(b).get('items')))]
        if t=='pair':return v('KEY'),v('VALUE')
        if t=='dictionaries_create_with':return dict(v('ADD'+str(i)) for i in range(int(self.mutation(b).get('items'))))
        if t=='dictionaries_lookup':return v('DICT').get(v('KEY'),v('NOTFOUND'))
        if t=='lexical_variable_set':self.g[self.field(b,'VAR')[7:]]=v('VALUE')
        elif t=='controls_if':self.run(self.child(b,'statement','DO0' if v('IF0') else 'ELSE'))
        elif t=='procedures_callnoreturn':
            m=self.mutation(b);old=self.local.copy()
            self.local.update({a.get('name'):v('ARG'+str(i)) for i,a in enumerate(m)})
            self.run(self.child(self.procs[m.get('name')],'statement','STACK'));self.local=old
        elif t=='component_set_get':
            m=self.mutation(b);key=(m.get('instance_name'),m.get('property_name'))
            if m.get('set_or_get')=='get':return self.props.get(key,False)
            self.props[key]=v('VALUE')
        elif t=='component_method':
            m=self.mutation(b);inst=m.get('instance_name');method=m.get('method_name')
            if method=='SystemTime':return self.time
            if method=='JsonObjectEncode':return json.dumps(v('ARG0'))
            if method=='JsonTextDecodeWithDictionaries':return json.loads(v('ARG0'))
            if method in ('PostText','Get'):
                self.sent.append((inst,self.props[inst,'Url'],json.loads(v('ARG0')) if method=='PostText' else None))
            else:raise AssertionError(method)
        else:raise AssertionError(t)
        self.run(b.find('b:next/b:block',NS));return result
    def event(self,inst,name,**kw):
        self.local=kw
        b=next(b for b in self.xml if b.get('type')=='component_event' and self.mutation(b).get('instance_name')==inst and self.mutation(b).get('event_name')==name)
        self.run(self.child(b,'statement','DO'))
    def grant_fixture(self):
        self.g.update(token='SYNTHETIC',connection='SYNTHETIC',owned=True,armed=True,armRequested=True,capLinear=.20,capAngular=.15)


@pytest.mark.parametrize('flavor',['coursework','public'])
def test_archive_references_native_only_no_secrets(flavor):
    scm,xml=archive(flavor);components={'Screen1':'Form'}
    def walk(c):
        for x in c:
            assert x['$Name'] not in components;components[x['$Name']]=x['$Type'];walk(x.get('$Components',[]))
    walk(scm['Properties']['$Components'])
    assert 'WebViewer' not in components.values()
    ids=[b.get('id') for b in xml.iter() if b.tag.endswith('}block')]
    assert len(ids)==len(set(ids))
    for m in xml.iter():
        if m.tag.endswith('mutation') and m.get('instance_name'):
            assert components[m.get('instance_name')]==m.get('component_type')
    assert not any(s in ' '.join(n.text or '' for n in xml.iter() if n.tag.endswith('}field') and n.get('name')=='TEXT') for s in ('1234','2386300006','operator.key','192.168.137.137'))


@pytest.mark.parametrize('button,linear,angular',[('Forward',.2,0),('Reverse',-.03,0),('Left',0,.15),('Right',0,-.15)])
def test_press_intent_and_release_order(button,linear,angular):
    a=Blocks();a.grant_fixture();a.event(button,'TouchDown');a.event('DriveClock','Timer')
    motion=next(x for x in a.sent if x[0]=='WebMotion')[2]
    assert motion['linear']==linear and motion['angular']==angular
    a.event(button,'TouchUp');zero=a.sent[-1][2]
    assert zero['linear']==zero['angular']==0 and zero['sequence']>motion['sequence']
    assert a.g['held'] is False


def test_open_and_unarmed_touch_never_commands_motion():
    a=Blocks();a.event('Screen1','Initialize');a.event('Forward','TouchDown');a.event('DriveClock','Timer')
    assert a.sent==[]


def test_background_gap_discards_old_touch_and_no_auto_arm():
    a=Blocks();a.grant_fixture();a.event('Forward','TouchDown');a.time+=300;a.event('DriveClock','Timer')
    assert not a.g['held']
    assert not any(body and body.get('linear',0)!=0 for _,_,body in a.sent)
    assert not any('/arm' in url for _,url,_ in a.sent)


def test_observer_timeout_cannot_stop_another_owner():
    a=Blocks();a.g.update(token='SYNTHETIC',connection='SYNTHETIC',owned=False)
    a.event('WebTelemetry','TimedOut');assert a.sent==[] and not a.g['token']


def test_emergency_and_back_clear_held_input():
    for inst,event in [('Emergency','Click'),('Screen1','BackPressed')]:
        a=Blocks();a.grant_fixture();a.event('Forward','TouchDown');a.event(inst,event)
        assert not a.g['held'] and not a.g['armRequested']
        assert any(url.endswith('/stop') for _,url,_ in a.sent)


def test_speed_controls_clamp_without_creating_motion():
    a=Blocks()
    for _ in range(20):a.event('Faster','Click')
    assert a.g['v']==.2
    for _ in range(20):a.event('Slower','Click')
    assert a.g['v']==0 and a.sent==[]


def test_backend_lower_cap_is_obeyed_without_raising_profile():
    a=Blocks();a.grant_fixture();a.g['capLinear']=.10
    a.event('Forward','TouchDown');a.event('DriveClock','Timer')
    assert next(x for x in a.sent if x[0]=='WebMotion')[2]['linear']==.10


def test_explicit_stop_is_available_without_pin_and_observer_back_is_passive():
    a=Blocks();a.event('Emergency','Click')
    assert any(url.endswith('/stop') for _,url,_ in a.sent)
    a=Blocks();a.event('Screen1','BackPressed');assert a.sent==[]
