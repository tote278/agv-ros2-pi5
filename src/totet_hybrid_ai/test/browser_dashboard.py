"""Chromium desktop/mobile evidence; SYNTHETIC_TEST_ONLY fixture, no ROS."""
import base64
import json
from pathlib import Path
import subprocess
import socket
import struct
import os
import tempfile
import time
import urllib.request
from urllib.parse import urlsplit
from totet_hybrid_ai.dashboard import Dashboard

CHROME = Path.home()/'.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux-arm64/chrome-headless-shell'
OUT = Path(__file__).resolve().parents[3]/'logs/hybrid_ai_20261014'


class CDPWebSocket:
    """Small test-only RFC6455 client; no external dependencies or remote hosts."""
    def __init__(self, url):
        parsed = urlsplit(url)
        assert parsed.hostname == '127.0.0.1' and parsed.scheme == 'ws'
        self.socket = socket.create_connection((parsed.hostname, parsed.port), timeout=10)
        key = base64.b64encode(os.urandom(16)).decode()
        self.socket.sendall((f'GET {parsed.path} HTTP/1.1\r\nHost: {parsed.netloc}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n').encode())
        response = b''
        while not response.endswith(b'\r\n\r\n'):
            response += self.socket.recv(1)
            if len(response)>8192:
                raise RuntimeError('Oversized websocket handshake')
        assert response.startswith(b'HTTP/1.1 101'), response

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.socket.close()

    def send(self, text):
        payload = text.encode()
        mask = os.urandom(4)
        length = len(payload)
        header = bytes([0x81, 0x80 | length]) if length<126 else bytes([0x81, 0xfe])+struct.pack('!H', length)
        self.socket.sendall(header+mask+bytes(x ^ mask[i%4] for i, x in enumerate(payload)))

    def _read(self, count):
        data = b''
        while len(data)<count:
            chunk = self.socket.recv(count-len(data))
            if not chunk:
                raise EOFError('CDP socket closed')
            data += chunk
        return data

    def recv(self, timeout=10):
        self.socket.settimeout(timeout)
        data = b''
        while True:
            first, second = self._read(2)
            length = second & 127
            if length == 126:
                length = struct.unpack('!H', self._read(2))[0]
            elif length == 127:
                length = struct.unpack('!Q', self._read(8))[0]
            assert length<10_000_000
            mask = self._read(4) if second & 128 else None
            payload = self._read(length)
            if mask:
                payload = bytes(x ^ mask[i%4] for i, x in enumerate(payload))
            if first & 15 == 8:
                raise EOFError('CDP closed')
            if first & 15 in (0, 1):
                data += payload
                if first & 128:
                    return data.decode()


def main():
    mode = {'provenance': 'SYNTHETIC_TEST_ONLY', 'stale': False}
    def provider():
        return {'state': 'MODEL_BLOCKED', 'reasons': ['NO_COMPATIBLE_PRETRAINED_MANIFEST'],
                'sensors': {'scan': {'valid': True, 'state': 'FRESH', 'age_sec': .03},
                            'odom': {'valid': True, 'state': 'FRESH', 'age_sec': .02},
                            'imu': {'valid': False, 'state': 'ABSENT', 'age_sec': None}},
                'models': {'dl': {'valid': False, 'state': 'MODEL_BLOCKED', 'reason': 'NO_COMPATIBLE_PRETRAINED_MANIFEST'},
                           'rl': {'valid': False, 'state': 'MODEL_BLOCKED', 'reason': 'NO_COMPATIBLE_PRETRAINED_MANIFEST'}},
                'tf_valid': True, 'geometry': {'risk': .28, 'provenance': 'ALGORITHMIC_BASELINE'},
                'motion_permission': False, 'provenance': mode['provenance'],
                'generated_mono': time.monotonic()-(30 if mode['stale'] else 0),
                'resources': {'cpu_percent': 12.5, 'ram_mb': 146.2, 'temperature_c': 48.3},
                'metrics': {'dl_ms': None, 'rl_ms': None},
                'scan_points': [[.5, .3], [.7, -.2], [-.3, .8]],
                'history': [{'dl_ms': 3+i*.1, 'rl_ms': 7-i*.1} for i in range(30)],
                'events': [{'from': 'WAITING_FOR_SENSORS', 'to': 'MODEL_BLOCKED', 'reasons': ['fixture only']}]}
    server = Dashboard(provider, port=0).start()
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='totet-hybrid-browser-') as profile:
        process = subprocess.Popen([str(CHROME), '--no-sandbox', '--disable-gpu', '--disable-background-networking',
                                    '--remote-debugging-port=0', f'--user-data-dir={profile}', 'about:blank'],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            portfile = Path(profile)/'DevToolsActivePort'
            deadline = time.monotonic()+10
            while not portfile.exists():
                if time.monotonic()>deadline:
                    raise RuntimeError('Chromium startup timeout')
                time.sleep(.1)
            port = portfile.read_text().splitlines()[0]
            target = json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json/list', timeout=3))[0]
            with CDPWebSocket(target['webSocketDebuggerUrl']) as ws:
                ident = 0
                exceptions = []
                def call(method, params=None):
                    nonlocal ident
                    ident += 1
                    current = ident
                    ws.send(json.dumps({'id': current, 'method': method, 'params': params or {}}))
                    while True:
                        result = json.loads(ws.recv(timeout=10))
                        if result.get('method') == 'Runtime.exceptionThrown':
                            exceptions.append(result['params'])
                        if result.get('id') == current:
                            if 'error' in result:
                                raise RuntimeError(result['error'])
                            return result.get('result', {})
                def evaluate(expression):
                    result = call('Runtime.evaluate', {'expression': expression, 'returnByValue': True, 'awaitPromise': True})
                    assert not result.get('exceptionDetails'), result
                    return result.get('result', {}).get('value')
                def until(expression):
                    end = time.monotonic()+6
                    while time.monotonic()<end:
                        if evaluate(expression):
                            return
                        time.sleep(.1)
                    raise AssertionError(expression)
                def shot(name):
                    (OUT/f'dashboard_{name}.png').write_bytes(base64.b64decode(call('Page.captureScreenshot', {'format': 'png'})['data']))
                call('Runtime.enable')
                call('Page.enable')
                call('Page.navigate', {'url': f'http://127.0.0.1:{server.port}/'})
                until("document.getElementById('provenance')?.textContent === 'SYNTHETIC_TEST_ONLY'")
                viewports = []
                for name, width, height in [('desktop', 1440, 1000), ('mobile', 390, 844)]:
                    call('Emulation.setDeviceMetricsOverride', {'width': width, 'height': height, 'deviceScaleFactor': 1, 'mobile': width<500})
                    time.sleep(.25)
                    info = evaluate("({overflow:document.documentElement.scrollWidth>innerWidth, width:innerWidth, controls:document.querySelectorAll('button,input,form').length, temp:document.getElementById('temperature').textContent, scanWidth:document.getElementById('scanCanvas').getBoundingClientRect().width, sensor:document.getElementById('sensors').textContent, charts:document.querySelectorAll('canvas').length})")
                    assert info['width'] == width and not info['overflow'] and info['controls'] == 0, info
                    assert '48.3' in info['temp'] and info['scanWidth'] <= width and 'ABSENT' in info['sensor'] and info['charts'] >= 2, info
                    shot(name)
                    viewports.append({'name': name, 'width': width, 'height': height, 'result': 'PASS'})
                mode.update(provenance='LIVE', stale=False)
                until("document.getElementById('provenance').textContent === 'LIVE'")
                mode['stale'] = True
                until("document.getElementById('provenance').textContent === 'OFFLINE'")
                assert evaluate("document.getElementById('temperature').textContent === '—' && document.getElementById('sensors').textContent.indexOf('FRESH') < 0")
                shot('stale')
                mode['stale'] = False
                until("document.getElementById('provenance').textContent === 'LIVE'")
                server.close()
                until("document.getElementById('provenance').textContent === 'OFFLINE'")
                assert evaluate("document.getElementById('temperature').textContent === '—' && document.getElementById('cpu').textContent === '—' && document.getElementById('supervisor').textContent === 'OFFLINE'")
                shot('disconnect')
                assert not exceptions, exceptions
                report = {'result': 'PASS', 'provenance': 'SYNTHETIC_TEST_ONLY', 'viewports': viewports,
                          'stale_clears_live': True, 'disconnect_clears_live': True, 'javascript_errors': exceptions,
                          'motion_controls': 0, 'training_processes': 0, 'ros_nodes': 0}
                (OUT/'dashboard_browser.json').write_text(json.dumps(report, indent=2)+'\n')
        finally:
            process.terminate()
            process.wait(timeout=5)
            if server._thread.is_alive():
                server.close()
    print('HYBRID_DASHBOARD_SYNTHETIC_BROWSER_PASS')


if __name__ == '__main__':
    main()
