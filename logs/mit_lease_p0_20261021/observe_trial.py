#!/usr/bin/env python3
"""Read-only capture for the next operator trial. Never PIN, ARM or motion POST.

Usage: python3 logs/mit_lease_p0_20261021/observe_trial.py --seconds 90
Collect separately from Android's TOTET_MIT console; compare wall timestamps.
"""
import argparse
import datetime
import json
from pathlib import Path
import time
import urllib.request


def get(path):
    with urllib.request.urlopen('http://127.0.0.1:8765'+path,timeout=1) as response:
        return json.load(response)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seconds',type=int,default=90)
    args=p.parse_args()
    if not 1<=args.seconds<=600:p.error('seconds must be 1..600')
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    output=Path(__file__).parent/('trial_'+stamp+'.jsonl')
    deadline=time.monotonic()+args.seconds
    seen=set()
    with output.open('x') as stream:
        while time.monotonic()<deadline:
            record={'wall_ms':time.time_ns()//1000000,'capture_mono':time.monotonic()}
            try:
                s=get('/api/v1/status');c=s.get('control') or {}
                rs=(s.get('robot_safety') or {}).get('status') or {}
                record.update(ros_ready=s.get('ros_ready'),mock=s.get('mock'),
                    command_epoch=c.get('command_epoch'),armed=c.get('armed'),
                    mux=c.get('command_mux'),stop_transaction=rs.get('stop_transaction'),
                    uart={k:(rs.get('uart') or {}).get(k) for k in
                          ('command_protocol','stop_confirmation_pending','command_epoch','command_sequence')},
                    context={k:(rs.get('context') or {}).get(k) for k in
                             ('epoch_nonce','connection_epoch_nonce')})
                events=[]
                for e in get('/api/v1/events?limit=200').get('events',[]):
                    key=(e.get('timestamp'),e.get('source'),e.get('message'))
                    if key not in seen:
                        seen.add(key)
                        if e.get('source') in ('AUTH','MANUAL','SAFETY','CONTROL'):events.append(e)
                record['events']=events
            except Exception as error:
                record['capture_error']=type(error).__name__  # no credentials or response body
            stream.write(json.dumps(record,ensure_ascii=False)+'\n');stream.flush()
            time.sleep(.2)
    print(output)


if __name__=='__main__':main()
