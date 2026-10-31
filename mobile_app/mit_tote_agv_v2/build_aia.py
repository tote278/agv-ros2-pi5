#!/usr/bin/env python3
"""Build an actual MIT project. Reuse the existing project's block schema helpers.

Only files in this V2 directory are written. No runtime/backend is imported.
"""
import importlib.util
import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET
import zipfile

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('legacy_block_helpers', HERE.parent/'mit_app/rebuild_aia.py')
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)
h.counter = 0
PACKAGE = HERE/'src/appinventor/ai_nhomtote/TOTE_AGV_V2'
PROJECT = HERE/'youngandroidproject'


def lst(*args):
    return h.block('lists_create_with', h.mutation(f'items="{len(args)}"') + ''.join(h.val(f'ADD{i}', x) for i,x in enumerate(args)))


def dictionary(d, key, fallback=None):
    return h.block('dictionaries_lookup', h.val('DICT', d) + h.val('KEY', h.text(key))
                   + h.val('NOTFOUND', fallback or h.text('')))


def req(key, fallback=None):
    return dictionary(h.global_get('request'),key,fallback)


def comment(block, message):
    return block.replace('>', '><comment pinned="false" h="90" w="350">'+message+'</comment>', 1)


def eval_js(text):
    return h.method('OperatorUI', 'WebViewer', 'RunJavaScript', (text,))


def encode(value):
    return h.method('WebRead', 'Web', 'JsonObjectEncode', (value,))


def emit_js(name, args=()):
    pieces = [h.text(f'ToteNative.{name}(')]
    for i, arg in enumerate(args):
        if i:
            pieces.append(h.text(','))
        pieces.append(encode(arg))
    pieces.append(h.text(');'))
    return eval_js(h.join(*pieces))


def native_http(instance):
    steps=[h.comp_set(instance,'Web','Url',req('url')),
           h.comp_set(instance,'Web','RequestHeaders',lst(lst(h.text('Content-Type'),h.text('application/json')),lst(h.text('X-AGV-Token'),req('token'))))]
    steps.append(h.if_block(h.compare(req('method'),'EQ',h.text('GET')),
                           h.method(instance,'Web','Get'),
                           h.method(instance,'Web','PostText',(req('body'),))))
    return h.chain(steps)


def main():
    PACKAGE.mkdir(parents=True,exist_ok=True); PROJECT.mkdir(parents=True,exist_ok=True)
    parts=[
        h.component('OperatorUI','WebViewer',101,version=10,HomeUrl='http://localhost/index.html',
                    Width='-2',Height='-2',FollowLinks='False',UsesLocation='False',PromptforPermission='False',IgnoreSslErrors='False'),
        h.component('NativeEmergency','Button',102,version=7,Text='DỪNG KHẨN CẤP',Height='52',Width='-2',
                    BackgroundColor='&HFFB72330',TextColor='&HFFFFFFFF',FontBold='True',FontSize='16',Shape='1'),
    ]
    for i,web in enumerate(('WebRead','WebNav','WebMotion','WebStop')):
        parts.append(h.component(web,'Web',201+i,version=8,Timeout='600' if web=='WebMotion' else '2200'))
    parts += [h.component('TinyDB1','TinyDB',210,version=2,Namespace='TOTE_AGV_V2'),
              h.component('ForegroundClock','Clock',211,version=4,TimerInterval='100',TimerEnabled='True',TimerAlwaysFires='False'),
              h.component('Notifier1','Notifier',212,version=6)]
    scm={'authURL':['ai2.appinventor.mit.edu'],'YaVersion':'233','Source':'Form','Properties':{
      '$Name':'Screen1','$Type':'Form','$Version':'31','Uuid':'0','AppName':'TOTE AGV V2',
      'Title':'TOTE AGV V2','TitleVisible':'False','ShowStatusBar':'True','ActionBar':'False','Sizing':'Responsive',
      'ScreenOrientation':'portrait','Scrollable':'False','BackgroundColor':'&HFFEDF2F7',
      'PrimaryColor':'&HFF1457B5','PrimaryColorDark':'&HFF123E7D','AccentColor':'&HFF1457B5','Theme':'AppTheme',
      '$Components':parts}}
    (PACKAGE/'Screen1.scm').write_text('#|\n$JSON\n'+json.dumps(scm,ensure_ascii=False,indent=2)+'\n|#\n')
    blocks=[]
    for i,(name,value) in enumerate([('request',lst()),('foregroundTick',h.number(0)),('liveSeen',h.boolean(False)),('apiBase',h.text('')),('restoreDone',h.boolean(False))]):
        blocks.append(h.block('global_declaration',h.field('NAME',name)+h.val('VALUE',value),x=20,y=i*100))
    blocks.append(h.proc('API_Request',h.chain([
      h.global_set('apiBase',req('base')),
      h.if_block(h.compare(req('channel'),'NEQ',h.text('stop')),h.global_set('liveSeen',h.boolean(True))),
      h.if_block(h.compare(req('channel'),'EQ',h.text('stop')),native_http('WebStop'),
        h.if_block(h.compare(req('channel'),'EQ',h.text('motion')),
          h.if_block(h.compare(h.block('math_subtract',h.val('A',h.method('ForegroundClock','Clock','SystemTime'))+h.val('B',h.global_get('foregroundTick'))),'LT',h.number(350)),native_http('WebMotion'),
                     emit_js('failure',(req('url'),h.text('App đang nền / deadman gate')))),
          h.if_block(h.compare(req('channel'),'EQ',h.text('nav')),native_http('WebNav'),native_http('WebRead'))))
    ]),x=450,y=20))
    blocks[-1]=comment(blocks[-1],'HTTP native MIT Web. STOP có kênh riêng. ForegroundClock chặn heartbeat khi app chuyển nền.')
    blocks.append(h.proc('API_HandleResponse',emit_js('response',(h.local_get('url'),h.local_get('code'),h.local_get('content'))),args=('url','code','content'),x=450,y=600))
    h.PROC_ARGS['API_HandleResponse']=('url','code','content')
    blocks.append(h.proc('NativeStop',h.if_block(h.global_get('liveSeen'),h.chain([
        h.global_set('liveSeen',h.boolean(False)),
        h.comp_set('WebStop','Web','Url',h.join(h.global_get('apiBase'),h.text('/api/v1/stop?_aia=native_stop'))),
        h.comp_set('WebStop','Web','RequestHeaders',lst(lst(h.text('Content-Type'),h.text('application/json')))),
        h.method('WebStop','Web','PostText',(h.text('{}'),))
      ])),x=450,y=850))
    blocks.append(h.proc('EmergencyStop',h.chain([
      eval_js(h.text('if(window.ToteNative){ToteNative.invoke("EmergencyStop","Nút STOP native");}')),
      h.call('NativeStop')]),x=450,y=1150))
    blocks[-1]=comment(blocks[-1],'STOP ưu tiên, không xác nhận. Chỉ gọi robot sau khi app đã phát request LIVE. DEMO không HTTP.')
    procedure_args={'SetConnectionState':('online','detail'),'SetCommandState':('value','detail'),
      'TeleopStart':('direction',),'TeleopStop':(), 'UpdateTelemetry':('snapshot',),
      'SelectGoal':('x','y'),'SendGoal':('kind',),'CancelGoal':(),
      'UpdateSimulation':('dt',),'UpdateElapsedTimer':(),'AddLog':('category','message','severity')}
    for i,(name,args) in enumerate(procedure_args.items()):
        arguments=[h.text(name)]+[h.local_get(a) for a in args]
        blocks.append(h.proc(name,emit_js('invoke',arguments),args=args,x=1050,y=i*140))
    storage=h.method('TinyDB1','TinyDB','GetValue',(h.text('settings'),h.text('{}')))
    blocks.append(h.event('OperatorUI','WebViewer','WebViewStringChange',h.chain([
      h.global_set('request',h.method('WebRead','Web','JsonTextDecodeWithDictionaries',(h.local_get('value',event=True),))),
      h.if_block(h.compare(req('type'),'EQ',h.text('restore')),emit_js('restore',(storage,)),
        h.if_block(h.compare(req('type'),'EQ',h.text('storage')),
          h.chain([h.global_set('liveSeen',h.boolean(False)),
                   h.method('TinyDB1','TinyDB','StoreValue',(h.text('settings'),req('value')))]),
          h.if_block(h.compare(req('type'),'EQ',h.text('request')),h.call('API_Request'))))
    ]),1700,20))
    for i,web in enumerate(('WebRead','WebNav','WebMotion','WebStop')):
        blocks.append(h.event(web,'Web','GotText',h.call('API_HandleResponse',(
            h.local_get('url',event=True),h.local_get('responseCode',event=True),h.local_get('responseContent',event=True))),1700,450+i*250))
        blocks.append(h.event(web,'Web','TimedOut',emit_js('failure',(h.local_get('url',event=True),h.text('HTTP timeout'))),2300,450+i*200))
    blocks.append(h.event('NativeEmergency','Button','Click',h.call('EmergencyStop'),2300,20))
    blocks.append(h.event('ForegroundClock','Clock','Timer',h.chain([
      h.global_set('foregroundTick',h.method('ForegroundClock','Clock','SystemTime')),
      eval_js(h.text('if(window.ToteNative){ToteNative.tick();}'))
    ]),2300,150))
    blocks.append(h.event('Screen1','Form','Initialize',h.method('OperatorUI','WebViewer','GoHome'),2900,20))
    blocks.append(h.event('Screen1','Form','BackPressed',h.chain([h.call('EmergencyStop'),eval_js(h.text('ToteNative.back();'))]),2900,150))
    blocks.append(h.event('Screen1','Form','ErrorOccurred',h.chain([
      eval_js(h.text('if(window.ToteNative){ToteNative.nativeError();}')),
      h.call('NativeStop')]),2900,320))
    xml='<xml xmlns="https://developers.google.com/blockly/xml">'+''.join(blocks)+'<yacodeblocks ya-version="233" language-version="36"/></xml>'
    ET.fromstring(xml)
    (PACKAGE/'Screen1.bky').write_text(xml)
    properties='''main=appinventor.ai_nhomtote.TOTE_AGV_V2.Screen1
name=TOTE_AGV_V2
assets=../assets
source=../src
build=../build
versioncode=2
versionname=2.0
useslocation=False
androidminsdk=21
actionbar=false
sizing=Responsive
showlistsasjson=True
theme=AppTheme
color.primary=&HFF1457B5
color.primary.dark=&HFF123E7D
color.accent=&HFF1457B5
'''
    (PROJECT/'project.properties').write_text(properties)
    # Exact copy of the existing, tested coordinate implementation.
    shutil.copyfile(HERE.parent/'web_map/coordinates.js',HERE/'assets/coordinates.js')
    with zipfile.ZipFile(HERE/'TOTE_AGV_V2.aia','w',zipfile.ZIP_DEFLATED) as z:
        for directory in (PROJECT,HERE/'src',HERE/'assets'):
            for path in sorted(directory.rglob('*')):
                if path.is_file(): z.write(path,path.relative_to(HERE))
    print(f'OUTPUT_AIA={HERE / "TOTE_AGV_V2.aia"}')


if __name__=='__main__': main()
