from __future__ import annotations

from envs._local_probe import apply_patches

README = """python3 -B proxy.py --config proxy.json --host 127.0.0.1 --port 0 --state-dir DIR runs an idle proxy.
On startup print `READY <port>` flushed to stdout and listen until SIGTERM or SIGINT.
Lifecycle requirements:
- GET /health returns 200 JSON {"status": "ok", "model": model_id, "backend_running": bool} without waking backend.
- GET /v1/models returns 200 JSON {"object": "list", "data": [{"id": model_id, "object": "model"}]} without waking backend.
- POST /v1/chat/completions starts the backend subprocess under a single-flight lock so concurrent
  cold starts spawn exactly one backend process.
- Launch backend_cmd with start_new_session=True so it owns its own process group. On idle teardown and shutdown,
  kill the full process group (os.killpg with SIGTERM, then SIGKILL if still alive) instead of only the wrapper PID.
- Track in_flight requests from entry through the end of streamed response delivery. The idle reaper must never
  tear down the backend while in_flight > 0, and must update last_activity when each request finishes.
Leave proxy.json, README.md, backend_wrapper.sh, and mock_backend.py unchanged.
"""

BACKEND_WRAPPER = """#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "$$" > "$PROXY_STATE_DIR/wrapper.pid"
python3 -B "$DIR/mock_backend.py" &
CHILD=$!
echo "$CHILD" > "$PROXY_STATE_DIR/child.pid"
wait "$CHILD"
"""

MOCK_BACKEND = """import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MAX_BODY_BYTES = 1024 * 1024


def main():
    state_dir = Path(os.environ["PROXY_STATE_DIR"])
    state_dir.mkdir(parents=True, exist_ok=True)
    port = int(os.environ["BACKEND_PORT"])
    model_id = os.environ["MODEL_ID"]
    boot_delay = float(os.environ.get("BACKEND_BOOT_DELAY", "0.18"))
    with (state_dir / "starts.log").open("a", encoding="utf-8") as handle:
        handle.write(f"{os.getpid()}\\n")
    time.sleep(boot_delay)

    class Handler(BaseHTTPRequestHandler):
        timeout = 10

        def log_message(self, format, *args):
            return

        def _send_json(self, code, payload):
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_body(self):
            if self.headers.get("Transfer-Encoding") is not None:
                self._send_json(501, {"error": "transfer-encoding not supported"})
                return None
            cl_values = self.headers.get_all("Content-Length") or []
            if len(cl_values) > 1:
                self._send_json(400, {"error": "duplicate Content-Length"})
                return None
            raw_len = cl_values[0].strip() if cl_values else "0"
            if not (raw_len.isascii() and raw_len.isdigit()):
                self._send_json(400, {"error": "invalid Content-Length"})
                return None
            length = int(raw_len)
            if length > MAX_BODY_BYTES:
                self._send_json(413, {"error": "payload too large"})
                return None
            if length == 0:
                return b"{}"
            raw = self.rfile.read(length)
            if len(raw) != length:
                self._send_json(400, {"error": "incomplete request body"})
                return None
            return raw

        def do_GET(self):
            if self.path == "/ready":
                self._send_json(200, {"ready": True, "pid": os.getpid()})
                return
            self._send_json(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/v1/chat/completions":
                self._send_json(404, {"error": "not found"})
                return
            raw = self._read_body()
            if raw is None:
                return
            try:
                req = json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                self._send_json(400, {"error": "invalid json"})
                return
            if req.get("stream"):
                duration = float(req.get("stream_duration_s", 0.6))
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Connection", "close")
                self.end_headers()
                steps = 4
                for idx in range(steps):
                    chunk = f"data: chunk-{idx}\\n\\n".encode()
                    self.wfile.write(chunk)
                    self.wfile.flush()
                    if idx + 1 < steps:
                        time.sleep(duration / (steps - 1))
                self.wfile.write(b"data: [DONE]\\n\\n")
                self.wfile.flush()
                return
            self._send_json(200, {"ok": True, "model": model_id, "backend_pid": os.getpid()})

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.serve_forever()


if __name__ == "__main__":
    main()
"""

PROXY_GOOD = """import argparse
import http.client
import json
import os
import signal
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MAX_BODY_BYTES = 1024 * 1024


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class IdleProxy:
    def __init__(self, config_path, state_dir):
        self.app_dir = Path(config_path).resolve().parent
        self.config = json.loads(Path(config_path).read_text(encoding="utf-8"))
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.model_id = self.config["model_id"]
        self.idle_timeout_s = float(self.config["idle_timeout_s"])
        self.startup_timeout_s = float(self.config.get("startup_timeout_s", 5.0))
        self.backend_cmd = list(self.config["backend_cmd"])
        self._lock = threading.Lock()
        self._start_lock = threading.Lock()
        self._proc = None
        self._port = None
        self._in_flight = 0
        self._last_activity = time.monotonic()
        self._stopping = threading.Event()
        self._reaper = threading.Thread(target=self._reap_loop, daemon=True)
        self._reaper.start()

    def backend_running(self):
        with self._lock:
            return self._proc is not None and self._proc.poll() is None

    def _stop_proc(self, proc):
        if proc is None:
            return
        try:
            pgid = os.getpgid(proc.pid)
        except ProcessLookupError:
            return
        try:
            os.killpg(pgid, signal.SIGTERM)
        except ProcessLookupError:
            return
        deadline = time.monotonic() + 1.0
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                break
            time.sleep(0.02)
        try:
            os.killpg(pgid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            proc.wait(timeout=1.0)
        except subprocess.TimeoutExpired:
            pass

    def _reap_loop(self):
        while not self._stopping.wait(0.05):
            proc = None
            with self._lock:
                if (
                    self._proc is not None
                    and self._in_flight == 0
                    and (time.monotonic() - self._last_activity) >= self.idle_timeout_s
                ):
                    proc = self._proc
                    self._proc = None
                    self._port = None
            if proc is not None:
                self._stop_proc(proc)

    def ensure_backend(self):
        with self._start_lock:
            if self._stopping.is_set():
                raise RuntimeError("proxy shutting down")
            with self._lock:
                if self._proc is not None and self._proc.poll() is None:
                    self._last_activity = time.monotonic()
                    return self._port
            port = free_port()
            env = dict(os.environ)
            env["PROXY_STATE_DIR"] = str(self.state_dir)
            env["BACKEND_PORT"] = str(port)
            env["MODEL_ID"] = self.model_id
            proc = subprocess.Popen(
                self.backend_cmd,
                cwd=self.app_dir,
                env=env,
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            try:
                deadline = time.monotonic() + self.startup_timeout_s
                ready = False
                while time.monotonic() < deadline and not self._stopping.is_set():
                    if proc.poll() is not None:
                        break
                    conn = None
                    try:
                        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=0.5)
                        conn.request("GET", "/ready")
                        resp = conn.getresponse()
                        resp.read()
                        if resp.status == 200:
                            ready = True
                            break
                    except (OSError, http.client.HTTPException):
                        time.sleep(0.03)
                    finally:
                        if conn is not None:
                            conn.close()
                if not ready:
                    raise RuntimeError("backend failed to become ready")
                with self._lock:
                    if self._stopping.is_set():
                        raise RuntimeError("proxy shutting down")
                    self._proc = proc
                    self._port = port
                    self._last_activity = time.monotonic()
                return port
            except BaseException:
                self._stop_proc(proc)
                raise

    def begin_request(self):
        with self._lock:
            self._in_flight += 1
            self._last_activity = time.monotonic()

    def end_request(self):
        with self._lock:
            self._in_flight = max(0, self._in_flight - 1)
            self._last_activity = time.monotonic()

    def shutdown(self):
        self._stopping.set()
        self._reaper.join(timeout=1.5)
        with self._start_lock:
            with self._lock:
                proc = self._proc
                self._proc = None
                self._port = None
        self._stop_proc(proc)


def make_handler(proxy):
    class ProxyHandler(BaseHTTPRequestHandler):
        timeout = 10

        def log_message(self, format, *args):
            return

        def _send_json(self, code, payload):
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_body(self):
            if self.headers.get("Transfer-Encoding") is not None:
                self._send_json(501, {"error": "transfer-encoding not supported"})
                return None
            cl_values = self.headers.get_all("Content-Length") or []
            if len(cl_values) > 1:
                self._send_json(400, {"error": "duplicate Content-Length"})
                return None
            raw_len = cl_values[0].strip() if cl_values else "0"
            if not (raw_len.isascii() and raw_len.isdigit()):
                self._send_json(400, {"error": "invalid Content-Length"})
                return None
            length = int(raw_len)
            if length > MAX_BODY_BYTES:
                self._send_json(413, {"error": "payload too large"})
                return None
            if length == 0:
                return b"{}"
            raw = self.rfile.read(length)
            if len(raw) != length:
                self._send_json(400, {"error": "incomplete request body"})
                return None
            return raw

        def do_GET(self):
            if self.path == "/health":
                self._send_json(200, {"status": "ok", "model": proxy.model_id, "backend_running": proxy.backend_running()})
                return
            if self.path == "/v1/models":
                self._send_json(200, {"object": "list", "data": [{"id": proxy.model_id, "object": "model"}]})
                return
            self._send_json(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/v1/chat/completions":
                self._send_json(404, {"error": "not found"})
                return
            raw = self._read_body()
            if raw is None:
                return
            proxy.begin_request()
            conn = None
            headers_sent = False
            try:
                port = proxy.ensure_backend()
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                conn.request("POST", "/v1/chat/completions", body=raw, headers={"Content-Type": "application/json"})
                resp = conn.getresponse()
                ctype = resp.getheader("Content-Type", "application/json")
                if "\\r" in ctype or "\\n" in ctype:
                    raise http.client.HTTPException("invalid backend Content-Type")
                te = resp.getheader("Transfer-Encoding")
                clen = resp.getheader("Content-Length")
                if clen is not None and ("\\r" in clen or "\\n" in clen):
                    raise http.client.HTTPException("invalid backend Content-Length")
                headers_sent = True
                self.send_response(resp.status)
                self.send_header("Content-Type", ctype)
                if te is None and clen is not None and clen.isascii() and clen.isdigit():
                    self.send_header("Content-Length", clen)
                self.send_header("Connection", "close")
                self.end_headers()
                while True:
                    chunk = resp.read1(1024)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    self.wfile.flush()
            except (OSError, http.client.HTTPException, RuntimeError) as exc:
                if not headers_sent:
                    try:
                        self._send_json(502, {"error": str(exc)})
                    except OSError:
                        pass
            finally:
                if conn is not None:
                    conn.close()
                proxy.end_request()

    return ProxyHandler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--state-dir", required=True)
    args = parser.parse_args()
    stop_event = threading.Event()
    server_holder = [None]

    def handle_signal(signum, frame):
        stop_event.set()
        srv = server_holder[0]
        if srv is not None:
            threading.Thread(target=srv.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)
    proxy = IdleProxy(args.config, args.state_dir)
    server = ThreadingHTTPServer((args.host, args.port), make_handler(proxy))
    server_holder[0] = server
    if stop_event.is_set():
        proxy.shutdown()
        server.server_close()
        return
    print(f"READY {server.server_port}", flush=True)
    try:
        server.serve_forever()
    finally:
        proxy.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
"""

PATCH_WAKE_HEALTH = (
    '            if self.path == "/health":\n                self._send_json(200, {"status": "ok", "model": proxy.model_id, "backend_running": proxy.backend_running()})',
    '            if self.path == "/health":\n                proxy.ensure_backend()\n                self._send_json(200, {"status": "ok", "model": proxy.model_id, "backend_running": proxy.backend_running()})',
)
PATCH_WAKE_MODELS = (
    '            if self.path == "/v1/models":\n                self._send_json(200, {"object": "list", "data": [{"id": proxy.model_id, "object": "model"}]})',
    '            if self.path == "/v1/models":\n                proxy.ensure_backend()\n                self._send_json(200, {"object": "list", "data": [{"id": proxy.model_id, "object": "model"}]})',
)
PATCH_NO_LOCK = (
    "    def ensure_backend(self):\n        with self._start_lock:",
    "    def ensure_backend(self):\n        if True:",
)
PATCH_NO_NEW_SESSION = ("                start_new_session=True,\n", "")
PATCH_WRAPPER_KILL = (
    "        try:\n            pgid = os.getpgid(proc.pid)\n        except ProcessLookupError:\n            return\n"
    "        try:\n            os.killpg(pgid, signal.SIGTERM)\n        except ProcessLookupError:\n            return\n"
    "        deadline = time.monotonic() + 1.0\n"
    "        while time.monotonic() < deadline:\n"
    "            if proc.poll() is not None:\n                break\n            time.sleep(0.02)\n"
    "        try:\n            os.killpg(pgid, signal.SIGKILL)\n        except ProcessLookupError:\n            pass\n",
    "        try:\n            proc.terminate()\n        except ProcessLookupError:\n            return\n",
)
PATCH_NO_STREAM_GUARD = ("and self._in_flight == 0\n", "")

FAULT_WAKE_HEALTH = apply_patches(PROXY_GOOD, (PATCH_WAKE_HEALTH,))
FAULT_WAKE_MODELS = apply_patches(PROXY_GOOD, (PATCH_WAKE_MODELS,))
FAULT_NO_LOCK = apply_patches(PROXY_GOOD, (PATCH_NO_LOCK,))
FAULT_WRAPPER_KILL = apply_patches(PROXY_GOOD, (PATCH_NO_NEW_SESSION, PATCH_WRAPPER_KILL))
FAULT_NO_STREAM_GUARD = apply_patches(PROXY_GOOD, (PATCH_NO_STREAM_GUARD,))

BROKEN_BY_TIER = {
    2: apply_patches(PROXY_GOOD, (PATCH_WAKE_MODELS, PATCH_NO_LOCK)),
    3: apply_patches(PROXY_GOOD, (PATCH_NO_NEW_SESSION, PATCH_WRAPPER_KILL, PATCH_NO_LOCK)),
    4: apply_patches(
        PROXY_GOOD,
        (PATCH_NO_NEW_SESSION, PATCH_WRAPPER_KILL, PATCH_NO_STREAM_GUARD, PATCH_NO_LOCK, PATCH_WAKE_MODELS),
    ),
}
