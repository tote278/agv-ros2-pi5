"""Bounded localhost, GET-only observer. This module has no ROS or control API."""
import copy
import json
import math
from pathlib import Path
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

STALE_SECONDS = 2.0
MAX_SNAPSHOT_BYTES = 262144
WEB = Path(__file__).with_name('web')


def _offline(reason='SNAPSHOT_UNAVAILABLE'):
    return {'state': 'OFFLINE', 'reasons': [reason], 'sensors': {}, 'tf_valid': False,
            'models': {}, 'geometry': None, 'motion_permission': False, 'events': [],
            'provenance': 'OFFLINE', 'generated_mono': None, 'metrics': {},
            'resources': {}, 'scan_points': [], 'history': []}


def _clean(value, depth=0):
    if depth > 12:
        return None
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, str):
        return value[:2048]
    if isinstance(value, dict):
        return {str(k)[:128]: _clean(v, depth+1) for k, v in list(value.items())[:100]}
    if isinstance(value, (list, tuple)):
        return [_clean(v, depth+1) for v in value[:4096]]
    return None


class _Server(HTTPServer):
    request_queue_size = 8
    def __init__(self, address, handler):
        super().__init__(address, handler)
        self.slots = threading.BoundedSemaphore(4)
        self.clients = {}
        self.clients_lock = threading.Lock()
        self.closing = False

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(2)
        return connection, address

    def process_request(self, request, address):
        if self.closing:
            self.shutdown_request(request);return
        if not self.slots.acquire(False):
            try:
                request.sendall(b'HTTP/1.0 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
            except OSError:
                pass
            self.shutdown_request(request)
            return
        def run():
            try:
                self.finish_request(request, address)
            except (OSError, socket.timeout):
                pass
            finally:
                self.shutdown_request(request)
                self.slots.release()
                with self.clients_lock:self.clients.pop(request,None)
        thread=threading.Thread(target=run, name='hybrid-http-client', daemon=True)
        with self.clients_lock:
            if self.closing:
                self.slots.release();self.shutdown_request(request);return
            self.clients[request]=thread
            thread.start()

    def close_clients(self):
        with self.clients_lock:
            self.closing=True;clients=list(self.clients.items())
        for connection,_ in clients:
            try:connection.shutdown(socket.SHUT_RDWR)
            except OSError:pass
            connection.close()
        deadline=time.monotonic()+1.
        for _,thread in clients:thread.join(timeout=max(0.,deadline-time.monotonic()))


class Dashboard:
    """The provider must return a bounded, fresh supervisor snapshot without I/O."""
    def __init__(self, provider_callable, host='127.0.0.1', port=8787):
        if host not in ('127.0.0.1', 'localhost'):
            raise ValueError('Dashboard binds IPv4 loopback only')
        if not callable(provider_callable):
            raise TypeError('snapshot provider must be callable')
        self.provider = provider_callable
        self._stop = threading.Event()
        self._ready = threading.Event()
        self._lock = threading.Lock()
        self._snapshot = _offline()
        self._started = False
        self._closed = False
        owner = self

        class Handler(BaseHTTPRequestHandler):
            server_version = 'TOTETObserver/1'
            def log_message(self, *_args):
                pass

            def reply(self, status, body, content_type='application/json; charset=utf-8'):
                self.send_response(status)
                self.send_header('Content-Type', content_type)
                self.send_header('Content-Length', str(len(body)))
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Connection', 'close')
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.send_header('Content-Security-Policy', "default-src 'self'; connect-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'")
                self.end_headers()
                if self.command != 'HEAD':
                    self.wfile.write(body)
                self.close_connection = True

            def denied(self):
                self.reply(405, b'{"error":"GET_ONLY"}')

            do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = do_TRACE = do_CONNECT = denied

            def do_GET(self):
                try:
                    length = int(self.headers.get('Content-Length', '0'))
                except ValueError:
                    self.reply(400, b'{"error":"INVALID_LENGTH"}')
                    return
                if self.headers.get('Transfer-Encoding') or length < 0:
                    self.reply(400, b'{"error":"INVALID_BODY"}')
                    return
                if length:
                    self.reply(413, b'{"error":"GET_BODY_NOT_ALLOWED"}')
                    return
                path = urlsplit(self.path).path
                if path == '/api/status':
                    self.reply(200, owner._payload())
                    return
                routes = {'/': ('index.html', 'text/html; charset=utf-8'),
                          '/index.html': ('index.html', 'text/html; charset=utf-8'),
                          '/style.css': ('style.css', 'text/css; charset=utf-8'),
                          '/app.js': ('app.js', 'application/javascript; charset=utf-8')}
                if path not in routes:
                    self.reply(404, b'{"error":"NOT_FOUND"}')
                    return
                filename, content_type = routes[path]
                self.reply(200, (WEB / filename).read_bytes(), content_type)

        self._server = _Server(('127.0.0.1', port), Handler)
        self.port = self._server.server_port

    def _sample(self):
        while not self._stop.is_set():
            try:
                raw = copy.deepcopy(self.provider())
                if not isinstance(raw, dict):
                    raise ValueError('snapshot must be a dict')
                raw['scan_points'] = raw.get('scan_points', [])[:4096]
                raw['history'] = raw.get('history', [])[-300:]
                raw['events'] = raw.get('events', [])[-100:]
                value = _clean(raw)
                value['motion_permission'] = False
                if len(json.dumps(value, allow_nan=False).encode()) > MAX_SNAPSHOT_BYTES:
                    value = _offline('SNAPSHOT_TOO_LARGE')
            except Exception:
                value = _offline('SNAPSHOT_PROVIDER_FAILED')
            with self._lock:
                self._snapshot = value
            self._ready.set()
            self._stop.wait(.5)

    def _payload(self):
        with self._lock:
            value = dict(self._snapshot)
        timestamp = value.get('generated_mono')
        if (isinstance(timestamp, bool) or not isinstance(timestamp, (int, float))
                or not math.isfinite(timestamp) or not 0 <= time.monotonic()-timestamp <= STALE_SECONDS):
            value = _offline('SNAPSHOT_STALE_OR_UNAVAILABLE')
        elif value.get('provenance') not in ('LIVE', 'OFFLINE_RECORDED', 'SYNTHETIC_TEST_ONLY'):
            value = _offline('UNKNOWN_PROVENANCE')
        return json.dumps(value, allow_nan=False, separators=(',', ':')).encode()

    def start(self):
        if self._started:
            return self
        self._started = True
        self._sampler = threading.Thread(target=self._sample, name='hybrid-dashboard-sampler', daemon=True)
        self._sampler.start()
        self._ready.wait(.25)
        self._thread = threading.Thread(target=lambda: self._server.serve_forever(poll_interval=.1),
                                        name='hybrid-dashboard-http', daemon=True)
        self._thread.start()
        return self

    def close(self):
        if self._closed:return
        self._closed=True
        self._stop.set()
        self._server.close_clients()
        if self._started:
            self._server.shutdown()
            self._thread.join(timeout=1)
            self._sampler.join(timeout=.2)
        self._server.server_close()
