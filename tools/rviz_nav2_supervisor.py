#!/usr/bin/env python3
"""Activate one supervised NAV2 session; then use native RViz 2D Goal Pose.

No ROS publisher, private key, receipt generator or per-goal terminal confirmation.
Run on Pi through an interactive SSH terminal; PIN and token stay in memory.
"""
import argparse
import getpass
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse


class Session:
    def __init__(self,url):
        self.url=url.rstrip('/');self.token=None;self.connected=False
        self.latest={};self.lock=threading.Lock();self.stop_event=threading.Event();self.worker=None;self.socket=None

    def api(self,path,body=None):
        headers={'Content-Type':'application/json'}
        if self.token:headers['X-AGV-Token']=self.token
        req=urllib.request.Request(self.url+path,data=None if body is None else json.dumps(body).encode(),headers=headers)
        try:
            with urllib.request.urlopen(req,timeout=25) as response:return json.load(response)
        except urllib.error.HTTPError as error:
            try:d=json.load(error).get('detail',{})
            except (ValueError,TypeError):d={}
            raise RuntimeError('HTTP '+str(error.code)+' '+(str(d.get('code',''))+' '+str(d.get('message') or d.get('reasons') or d.get('hint') or '') if isinstance(d,dict) else str(d))) from None
        except (OSError,TimeoutError):raise RuntimeError('HTTP transport không xác nhận; không retry lệnh cũ.') from None

    def open(self,pin):
        value=self.api('/api/v1/control/session',{'pin':pin});self.token=value['token']
        self.worker=threading.Thread(target=self._socket,daemon=True);self.worker.start()
        deadline=time.monotonic()+5
        while not self.connected and self.worker.is_alive() and time.monotonic()<deadline:time.sleep(.05)
        if not self.connected:raise RuntimeError('Chưa có đúng một WebSocket PIN; không nhận quyền/ARM.')

    def _socket(self):
        target=urlparse(self.url);url=('wss' if target.scheme=='https' else 'ws')+'://'+target.netloc+'/ws/realtime?client_id=rviz-terminal'
        try:
            from websockets.sync.client import connect
            with connect(url,open_timeout=5,close_timeout=1,max_size=8*1024*1024) as socket:
                self.socket=socket
                socket.send(json.dumps({'type':'authenticate','token':self.token}));ping=0.
                while not self.stop_event.is_set():
                    if time.monotonic()-ping>=.2:
                        socket.send(json.dumps({'type':'ping','client_time_ms':int(time.time()*1000)}));ping=time.monotonic()
                    try:data=json.loads(socket.recv(timeout=.05))
                    except TimeoutError:continue
                    if data.get('type')=='telemetry':
                        s=data.get('status') or {}
                        with self.lock:self.latest=s
                        self.connected=bool(s.get('control',{}).get('session_authenticated'))
        except Exception:
            if not self.stop_event.is_set():print('\nMẤT KẾT NỐI: không tự nhận quyền/ARM/Goal lại. Mở phiên mới chủ động.',flush=True)
        finally:self.connected=False

    def close(self):
        # Closing THIS owner socket invokes the existing server connection_lost
        # STOP/cancel/revoke policy immediately. Never wait on HTTP or stop others.
        self.stop_event.set();self.connected=False
        if self.socket:
            try:self.socket.close()
            except Exception:pass
        if self.worker:self.worker.join(timeout=2)
        self.token=None


class Supervisor:
    def __init__(self,transport,ask=input,emit=print,operator='totet',ttl=120):
        self.transport=transport;self.ask=ask;self.emit=emit;self.operator=operator;self.ttl=ttl
        self.prepared=None;self.arm_ack=False;self.activity_sequence=0

    def require_connection(self):
        if not self.transport.connected:
            self.prepared=None;self.arm_ack=False
            raise RuntimeError('Kết nối PIN đã mất; không phát lại proposal/ARM/Goal.')

    def activity(self):
        self.require_connection();c=self.transport.api('/api/v1/control/state')
        if c.get('web_authority',{}).get('owned') and c['web_authority'].get('ready'):
            self.activity_sequence+=1
            self.transport.api('/api/v1/navigation/activity',{'connection_id':c['connection_id'],
                'command_epoch':c['command_epoch'],'sequence':self.activity_sequence,'kind':'CONFIRMATION'})

    def review(self):
        self.require_connection();c=self.transport.api('/api/v1/control/state');a=c.get('web_authority') or {}
        if a.get('phase')!='NONE':
            self.emit('Nguồn đang '+str(a.get('phase'))+'; không ký chồng.');return
        manifest=self.transport.api('/api/v1/navigation/evidence');entries=manifest['entries']
        if len(entries)!=6 or any(v['status']!='VALID' for v in entries.values()):raise RuntimeError('Evidence chưa đủ6VALID.')
        for key,v in entries.items():self.emit(key+' VALID\n  '+v['path']+'\n  '+v['sha256'])
        context=self.transport.api('/api/v1/navigation/review')
        if not context.get('review_idle',{}).get('ready'):raise RuntimeError('Review chưa rảnh: '+str(context.get('review_idle',{}).get('reasons')))
        if self.ask('Đã đọc và xác nhận sáu evidence, map/pose và giám sát/cutoff? Gõ REVIEW để ký: ').strip()!='REVIEW':return False
        result=self.transport.api('/api/v1/navigation/review',{'command_epoch':c['command_epoch'],'operator_confirmed':True,
            'context':{k:context[k] for k in ('context','navigation_session_id','client_sha256','map_sha256')},
            'review':{'operator':self.operator,'ttl_sec':self.ttl,'command_profile':'NAV2_EXISTING_V1',
                'acceptance_policy':'NAV2_010_FUNCTIONAL_STOP_20261024','checks':{k:True for k in entries},
                'evidence_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in entries.items()}}})
        self.emit(result.get('message','Review đã ký; chưa lease/ARM.'))
        return True

    def activate_direct(self):
        """One operator activation, using only the existing review/source/ARM API.

        Native BT receives RViz clicks. This client never sends a Goal, restores
        lost authority, refreshes expired receipts or manufactures idle activity.
        """
        self.require_connection()
        if not self.transport.api('/api/v1/nav/rviz/proposal').get('direct_route_available'):
            raise RuntimeError('BT chưa nhận /goal_pose trực tiếp; không kích hoạt phiên.')
        state=self.transport.api('/api/v1/control/state')
        if state.get('web_authority',{}).get('phase')!='NONE':
            raise RuntimeError('Đã có owner/pending; không giành hoặc ký chồng phiên.')
        if not self.review():raise RuntimeError('Operator chưa xác nhận REVIEW; không nhận quyền/ARM.')
        self.select()
        deadline=time.monotonic()+15
        while True:
            self.require_connection();state=self.transport.api('/api/v1/control/state')
            authority=state.get('web_authority') or {}
            if authority.get('source')=='NAV2' and authority.get('owned') and authority.get('ready'):break
            if time.monotonic()>=deadline or authority.get('phase') in ('NONE','RELEASING','WAIT_REVOKE'):
                raise RuntimeError('NAV2 chưa SELECTED: '+str(authority))
            time.sleep(.1)
        self.emit('Mỗi click 2D Goal Pose sẽ chạy/preempt Goal khi phiên còn quyền và ARM. STOP/quit để dừng; không tự khôi phục phiên.')
        if self.ask('Map/pose đúng, STOP/cutoff sẵn sàng và trực tiếp giám sát? Gõ ARM để kích hoạt phiên RViz: ').strip()!='ARM':
            raise RuntimeError('Operator chưa xác nhận ARM; không kích hoạt.')
        gate=self.transport.api('/api/v1/nav/readiness?preflight=true')
        if not gate.get('ready'):raise RuntimeError(str(gate.get('code'))+' '+str(gate.get('reasons')))
        self.require_connection();state=self.transport.api('/api/v1/control/state')
        result=self.transport.api('/api/v1/control/arm',{'confirmed':True,'physical_stop_released':True,
            'connection_id':state['connection_id'],'command_epoch':state['command_epoch']})
        self.require_connection()
        if not result.get('armed'):raise RuntimeError('Backend không xác nhận ARM.')
        deadline=time.monotonic()+2
        while True:
            self.require_connection();state=self.transport.api('/api/v1/control/state')
            authority=state.get('web_authority') or {}
            if (state.get('arm_owned') and authority.get('armed') and authority.get('ready')
                    and authority.get('source')=='NAV2'):break
            if not state.get('arm_owned') or not authority.get('ready') or time.monotonic()>=deadline:
                raise RuntimeError('Quyền/MUX ARM chưa xác nhận; không báo sẵn sàng từ response cũ: '+str(authority))
            time.sleep(.05)
        self.emit('NAV2 SELECTED / ARM xác nhận. Chọn 2D Goal Pose trên RViz; không nhập lệnh cho từng đích. Giữ Terminal này mở.')

    def select(self):
        self.require_connection();c=self.transport.api('/api/v1/control/state')
        a=c.get('web_authority') or {}
        if a.get('phase')!='NONE':self.emit('Nguồn đang '+a.get('phase','UNKNOWN')+'; chờ, không gửi acquire lặp.');return
        self.emit(self.transport.api('/api/v1/control/source',{'source':'NAV2','command_epoch':c['command_epoch']}))

    def target(self):
        value=self.transport.api('/api/v1/nav/rviz/proposal')
        if not value.get('direct_route_isolated'):raise RuntimeError('/goal_pose còn nối BT hoặc chưa có graph; chưa cho dùng RViz.')
        p=value.get('proposal')
        if not p:raise RuntimeError('Chưa có proposal RViz mới hợp lệ; chọn đích/hướng trênRViz.')
        self.emit('RViz '+p['proposal_id']+': X='+str(p['x'])+' Y='+str(p['y'])+' yaw='+str(p['yaw_deg'])+' mapSHA='+str(p.get('map_sha256','UNKNOWN')))
        return p

    def preview(self):
        self.require_connection();self.prepared=None;self.arm_ack=False
        p=self.target();v=self.transport.api('/api/v1/nav/rviz/preview',{'proposal_id':p['proposal_id']})
        if not v.get('valid'):raise RuntimeError('Planner/preview chưa PASS.')
        self.prepared=v;self.emit('Đường dự kiến '+str(v.get('length_m'))+' m; xem RViz previewPath. Chưa ARM/Goal.')

    def arm(self):
        self.require_connection();self.arm_ack=False
        if not self.prepared:raise RuntimeError('Chọn RViz và preview trước ARM.')
        if self.ask('Đã kiểm tra vùng trống và STOP/cutoff sẵn sàng? Gõ ARM: ').strip()!='ARM':return
        gate=self.transport.api('/api/v1/nav/readiness?preflight=true')
        if not gate.get('ready'):raise RuntimeError(str(gate.get('code'))+' '+str(gate.get('reasons')))
        self.require_connection();c=self.transport.api('/api/v1/control/state')
        v=self.transport.api('/api/v1/control/arm',{'confirmed':True,'physical_stop_released':True,
            'connection_id':c['connection_id'],'command_epoch':c['command_epoch']})
        self.require_connection()
        if not v.get('armed'):raise RuntimeError('Backend không xác nhận ARM.')
        self.arm_ack=True;self.emit('Backend ARM accepted. Robot chưa chạy. Gõ go để xác nhận đúng Goal đang preview; ACK/preflight vẫn phải còn fresh.')

    def go(self):
        self.require_connection()
        if not self.prepared or not self.arm_ack:raise RuntimeError('Cần preview và ARM hợp lệ; không tự chạy lại.')
        p=self.prepared;self.prepared=None;self.arm_ack=False # Even timeout must never replay.
        self.emit(self.transport.api('/api/v1/nav/goal',{**p['points'][0],'preview_id':p['preview_id'],'confirmed':True}))

    def prepare(self):
        self.require_connection();self.prepared=None;self.arm_ack=False
        c=self.transport.api('/api/v1/control/state')
        self.emit(self.transport.api('/api/v1/control/web_authority',{'action':'prepare',
            'connection_id':c['connection_id'],'command_epoch':c['command_epoch']}))
        self.emit('Proof đã chuẩn bị; preview/ARM/GO lại chủ động. Không phát lại Goal cũ.')

    def stop(self):
        self.prepared=None;self.arm_ack=False
        self.emit(self.transport.api('/api/v1/stop',{}))

    def status(self):
        s=self.transport.api('/api/v1/status');c=self.transport.api('/api/v1/control/state')
        self.emit(json.dumps({'nav_state':s.get('nav_state'),'feedback':s.get('nav_feedback'),
            'authority':c.get('web_authority'),'armed':c.get('armed'),'arm_owned':c.get('arm_owned'),
            'command_epoch':c.get('command_epoch')},ensure_ascii=False,indent=2))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--api',default='http://127.0.0.1:8765');parser.add_argument('--operator',default='totet')
    parser.add_argument('--review-ttl',type=int,default=120,choices=range(30,301),metavar='30..300')
    parser.add_argument('--stepwise',action='store_true',help='Workflow proposal cũ, chỉ dùng sau rollback topic BT')
    args=parser.parse_args()
    if not sys.stdin.isatty():parser.error('Cần TTY củaoperator; không tự chạy script ARM/Goal.')
    t=Session(args.api)
    try:
        t.open(getpass.getpass('PIN API: '));s=Supervisor(t,operator=args.operator,ttl=args.review_ttl)
        if not args.stepwise:s.activate_direct()
        allowed=('status','stop','review','select','target','preview','arm','go','prepare') if args.stepwise else ('status','stop')
        print('Lệnh: '+' | '.join(allowed)+' | quit')
        while True:
            cmd=input('rviz-nav> ').strip().lower()
            if cmd in ('quit','exit'):break
            if cmd not in allowed:continue
            try:
                if cmd not in ('stop','status','go'):s.activity() # Only an actual typed operator command.
                getattr(s,cmd)()
            except RuntimeError as error:print(str(error),flush=True)
    except (KeyboardInterrupt,EOFError):print('\nĐóng phiên; trả quyền riêng, không resume.')
    except RuntimeError as error:print(str(error),file=sys.stderr);return 1
    finally:t.close()
    return 0


if __name__=='__main__':raise SystemExit(main())
