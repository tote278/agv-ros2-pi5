"""Port 8770 application; independent of the Control Center and ROS packages."""
import argparse
import asyncio
import contextlib
import secrets
import threading
import time
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.background import BackgroundTask

from .engine import DiagnosticEngine, HEARTBEAT_TIMEOUT

WORKSPACE = Path(__file__).resolve().parents[2]


def create_app(adapter=None, log_root=None):
    @asynccontextmanager
    async def lifespan(app):
        transport = adapter
        if transport is None:
            from .ros_adapter import RosAdapter
            transport = RosAdapter()
        engine = DiagnosticEngine(transport, log_root or WORKSPACE / "logs" / "encoder_gui")
        app.state.engine = engine
        transport.attach(engine)
        transport.start()
        halt = threading.Event()

        # Disk logging does not run in the WebSocket/event loop.
        def recorder():
            while not halt.wait(1 / 15):
                try:
                    engine.record_sample()
                except Exception as exc:
                    engine.fail(f"LOGGING ERROR: {exc}")
                    with engine.lock:
                        engine.recording = False
                        engine.close_files()

        thread = threading.Thread(target=recorder, daemon=True, name="diag-recorder")
        thread.start()
        try:
            yield
        finally:
            engine.disarm("BACKEND SHUTDOWN")
            halt.set()
            thread.join(timeout=2)
            try:
                engine.stop_recording()
            finally:
                transport.close()

    app = FastAPI(title="TOTE Encoder Diagnostics", lifespan=lifespan)

    @app.middleware("http")
    async def headers(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'"
        return response

    @app.get("/api/state")
    def state():
        return app.state.engine.snapshot()

    @app.get("/api/export/{kind}")
    def export(kind: str):
        try:
            engine = app.state.engine
            with engine.lock:
                path = engine.export_path(kind)
                size = path.stat().st_size  # Capture a complete, flushed row boundary.
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc
        # Copy only the captured size outside the control lock. A live append
        # must not invalidate Content-Length or block the motor watchdog.
        with tempfile.NamedTemporaryFile(prefix="encoder_diag_export_", suffix=".csv", delete=False) as snapshot:
            copied = Path(snapshot.name)
            try:
                with path.open("rb") as source:
                    remaining = size
                    while remaining:
                        chunk = source.read(min(65536, remaining))
                        if not chunk:
                            break
                        snapshot.write(chunk)
                        remaining -= len(chunk)
            except Exception:
                copied.unlink(missing_ok=True)
                raise
        return FileResponse(copied, media_type="text/csv", filename=f"{path.parent.name}_{kind}.csv",
                            background=BackgroundTask(copied.unlink, missing_ok=True))

    @app.websocket("/ws")
    async def websocket(ws: WebSocket):
        # Block drive-by cross-origin browser connections. No shell or REST
        # motion endpoint exists. Deployment is for a trusted operator LAN.
        origin = ws.headers.get("origin")
        if origin:
            parsed = urlsplit(origin)
            if parsed.scheme not in ("http", "https") or parsed.netloc != ws.headers.get("host"):
                await ws.close(code=1008)
                return
        await ws.accept()
        client = secrets.token_hex(12)
        engine = app.state.engine
        await ws.send_json(dict(type="hello", client_id=client))
        send_lock = asyncio.Lock()
        leases = {}  # Short-lived server challenges prevent queued command replay.

        async def send(payload):
            async with send_lock:
                await ws.send_json(payload)

        async def stream():
            while True:
                now = time.monotonic()
                for token, issued in list(leases.items()):
                    if now - issued > HEARTBEAT_TIMEOUT:
                        del leases[token]
                token = secrets.token_hex(12)
                leases[token] = now
                packet = engine.snapshot()
                packet["lease_id"] = token
                await send(packet)
                await asyncio.sleep(1 / 15)

        async def receive():
            sequence = -1
            while True:
                message = await ws.receive_json()
                try:
                    if not isinstance(message, dict):
                        raise ValueError("OBJECT REQUIRED")
                    seq = message.get("seq")
                    if not isinstance(seq, int) or isinstance(seq, bool) or seq <= sequence:
                        raise ValueError("STALE / INVALID MESSAGE SEQUENCE")
                    sequence = seq
                    action = message.get("action")
                    issued = leases.get(message.get("lease"))
                    fresh_lease = issued is not None and time.monotonic() - issued <= HEARTBEAT_TIMEOUT
                    if action in ("arm", "press") and not fresh_lease:
                        engine.disconnect(client)
                        raise ValueError("EXPIRED CONTROL LEASE; NO COMMAND REPLAY")
                    if action == "heartbeat":
                        if fresh_lease:
                            engine.heartbeat(client)
                        if message.get("held") is not True:
                            engine.release(client)
                    elif action == "arm":
                        engine.arm(client, message.get("bench"), message.get("confirmed"))
                    elif action == "disarm":
                        if engine.owner == client:
                            engine.disarm("OPERATOR LOCK")
                    elif action == "press":
                        engine.press(client, message.get("linear", 0), message.get("angular", 0))
                    elif action == "release":
                        engine.release(client)
                    elif action == "stop":
                        engine.stop("OPERATOR STOP")  # Any observer can stop; cannot start.
                    elif action == "stationary":
                        engine.start_stationary(message.get("seconds"))
                    elif action == "record_start":
                        engine.start_recording()
                    elif action == "record_stop":
                        engine.stop_recording()
                    elif action == "clear":
                        engine.reset_session()
                    else:
                        raise ValueError("UNKNOWN ACTION")
                    if action != "heartbeat":
                        await send(dict(type="ack", action=action))
                except (ValueError, TypeError, OverflowError) as exc:
                    if isinstance(message, dict) and message.get("action") == "press":
                        engine.disconnect(client)
                    await send(dict(type="error", message=str(exc)))

        sender = asyncio.create_task(stream())
        receiver = asyncio.create_task(receive())
        try:
            done, _ = await asyncio.wait((sender, receiver), return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        except (WebSocketDisconnect, RuntimeError, OSError):
            pass
        except Exception:
            engine.disconnect(client)
            raise
        finally:
            # No await before removing control ownership / attempting ZERO.
            engine.disconnect(client)
            for task in (sender, receiver):
                task.cancel()
            for task in (sender, receiver):
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await task

    app.mount("/", StaticFiles(directory=WORKSPACE / "mobile_app" / "encoder_diag", html=True), name="dashboard")
    return app


def main():
    import uvicorn
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8770)
    args = parser.parse_args()
    uvicorn.run(create_app(), host=args.host, port=args.port, log_level="info", timeout_graceful_shutdown=2)


if __name__ == "__main__":
    main()
