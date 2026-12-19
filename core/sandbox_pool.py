"""One disposable, offline container per episode. Only pristine containers are pooled."""

from __future__ import annotations

import base64
import json
import os
import shlex
import socket
import subprocess
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import AbstractContextManager
from pathlib import Path, PurePosixPath

IMAGE = "omarchy-sandbox:4.6"
HOME = "/home/omarchy"
VENDOR = "/usr/share/omarchy"
SCRATCH = ("/tmp", "/var/tmp", "/dev/shm")
# Bound simultaneous handshakes below OpenSSH's default unauthenticated limit.
_SSH = threading.BoundedSemaphore(8)
_AGENT_PATH, _VERIFIER_PATH = "/usr/local/bin:/usr/bin:/bin", "/usr/bin:/bin"
_MAX_ARTIFACT_BYTES, _MAX_ARTIFACT_FILES = 16 * 1024 * 1024, 4096

_SNAPSHOT = """
import hashlib, json, os, stat, sys
def visit(path, result):
    s = os.lstat(path); d = stat.S_ISDIR(s.st_mode)
    stamp = (s.st_mode,s.st_uid,s.st_gid,s.st_ino,s.st_nlink) if d else (s.st_mode,s.st_uid,s.st_gid,s.st_ino,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    h = hashlib.sha256(repr(stamp).encode())
    if stat.S_ISLNK(s.st_mode): h.update(os.fsencode(os.readlink(path)))
    elif stat.S_ISREG(s.st_mode):
        with open(path,'rb',opener=lambda p,f: os.open(p,f|os.O_NOFOLLOW|os.O_NONBLOCK)) as f:
            while chunk := f.read(262144): h.update(chunk)
    elif d:
        for name in sorted(os.listdir(path)): visit(os.path.join(path,name), result)
    result[path] = h.hexdigest()
for base in sys.argv[1:]: r = {}; visit(base, r); d = json.dumps(r, sort_keys=True); print(d if base == '/home/omarchy' else json.dumps(hashlib.sha256(d.encode()).hexdigest()))
"""
_WRITE = """
import json, pathlib, subprocess, sys
files, script = json.load(sys.stdin)
for name, text in files.items(): path = pathlib.Path(name).expanduser(); path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text)
if script: subprocess.run(["/bin/bash", "-ec", script], check=True)
"""
_READ_ARTIFACT = r"""
import base64, json, os, stat, sys
root, files, dirs, unsafe = "/home/omarchy", {}, [], []
for rel in json.load(sys.stdin):
    full = os.path.join(root, rel)
    try: st = os.lstat(full)
    except OSError: continue
    if not (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)) or st.st_mode & 0o7000 or st.st_size > 8388608: unsafe.append(rel); continue
    if stat.S_ISDIR(st.st_mode): dirs.append(rel); continue
    with open(full, "rb", opener=lambda p, f: os.open(p, f | os.O_NOFOLLOW | os.O_NONBLOCK)) as fh: files[rel] = [base64.b64encode(fh.read()).decode(), 0o755 if st.st_mode & 0o111 else 0o644]
print(json.dumps({"files": files, "dirs": dirs, "unsafe": unsafe}))
"""
_APPLY_ARTIFACT = r"""
import base64, json, os, shutil, sys
from pathlib import Path
root, data = Path("/home/omarchy"), json.load(sys.stdin)
for rel in sorted(data.get("deleted", []), key=lambda s: s.count("/"), reverse=True):
    p = root / rel
    if ".." in Path(rel).parts or Path(rel).is_absolute(): raise ValueError("unsafe deletion")
    try: p.unlink() if p.is_symlink() or p.is_file() else shutil.rmtree(p) if p.is_dir() else None
    except FileNotFoundError: pass
for rel in data.get("dirs", []): (root / rel).mkdir(parents=True, exist_ok=True)
for rel, (raw, mode) in data.get("files", {}).items():
    p = root / rel
    if ".." in Path(rel).parts or Path(rel).is_absolute(): raise ValueError("unsafe path")
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.is_symlink(): p.unlink()
    elif p.is_dir(): shutil.rmtree(p)
    p.write_bytes(base64.b64decode(raw)); os.chmod(p, mode)
"""
_EXEC_BRIDGE = r"""
import os, signal, subprocess, sys; timeout, cmd = float(sys.argv[1]), sys.argv[2]
p = subprocess.Popen(["/bin/bash","--noprofile","--norc","-c",cmd], stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
try: out, err = p.communicate(timeout=timeout); rc = p.returncode
except subprocess.TimeoutExpired:
    try: os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError: pass
    out, err = p.communicate(); rc = 124; err = (err or b"") + b"\n[command timed out]"
sys.stdout.buffer.write((out or b"")[:262144]); sys.stdout.buffer.flush(); sys.stderr.buffer.write((err or b"")[:262144]); sys.stderr.buffer.flush(); sys.exit(rc)
"""
_SCAN_KILL = r"""
import json, os, signal, time
def rd(path):
    try: return open(path, errors="replace").read()
    except OSError: return ""
def field(pid, key):
    return next((l.split()[1] for l in rd(f"/proc/{pid}/status").splitlines() if l.startswith(key)), "")
def ppid(pid):
    d = rd(f"/proc/{pid}/stat"); return int(d[d.rfind(")") + 2:].split()[1]) if d else 0
protected, pid = {os.getpid()}, os.getpid()
while (pid := ppid(pid)) and pid not in protected: protected.add(pid)
pids = [{"pid": int(n), "cmd": rd(f"/proc/{n}/cmdline").replace("\0", " ").strip()[:160]} for n in os.listdir("/proc") if n.isdigit() and int(n) not in protected and field(n, "State:") != "Z" and field(n, "Uid:") == "1000"]
inodes = set()
for fn in ("/proc/net/tcp", "/proc/net/tcp6"):
    for line in rd(fn).splitlines()[1:]:
        f = line.split()
        if len(f) > 9 and f[3] == "0A": inodes.add(f[9])
listeners = []
for proc in pids:
    try: fds = os.listdir(f"/proc/{proc['pid']}/fd")
    except OSError: fds = []
    for fd in fds:
        try: target = os.readlink(f"/proc/{proc['pid']}/fd/{fd}")
        except OSError: continue
        if target.startswith("socket:[") and target[8:-1] in inodes: listeners.append({"pid": proc["pid"], "inode": target[8:-1]})
for proc in pids:
    try: os.kill(proc["pid"], signal.SIGKILL)
    except OSError: pass
end = time.time() + 1
while time.time() < end and any(os.path.exists(f"/proc/{p['pid']}") for p in pids): time.sleep(0.02)
print(json.dumps({"pids": pids, "listeners": listeners}))
"""


def _decoded(result):
    return result.returncode, result.stdout.decode(errors="replace"), result.stderr.decode(errors="replace")


class ContainerSandbox(AbstractContextManager):
    def __init__(self, mode=None, host=os.getenv("OMARCHY_HOST", "localhost"),
                 *, traps=True, verifier=False, isolated_verify=True):
        self.mode = mode or ("local" if host in ("localhost", socket.gethostname().split(".")[0]) else "ssh")
        if self.mode not in ("local", "ssh"):
            raise ValueError("invalid mode")
        self.host, self.name = host, "omarchy-gym-" + uuid.uuid4().hex
        self.running, self.final_answer = False, None
        self.require_healthy_diagnosis = True
        self.verifier, self.traps_enabled = bool(verifier), bool(traps and not verifier)
        self.isolated_verify, self.trap_runtime, self.trap_events = bool(isolated_verify), None, []
        self.started, self.baseline, self.vendor, self.scratch = time.monotonic(), {}, None, []
        self._setup_output = None
        self._pe, self._dc, self._ic = 0, None, None

    def _docker(self, *args, data="", timeout=30):
        raw = data if isinstance(data, bytes) else data.encode()
        argv = ["docker", *args]
        if self.mode == "ssh":
            argv = ["ssh", "-T", "-oBatchMode=yes", "-oConnectTimeout=8", self.host, shlex.join(argv)]
            with _SSH:
                return subprocess.run(argv, input=raw, capture_output=True, timeout=timeout)
        return subprocess.run(argv, input=raw, capture_output=True, timeout=timeout)

    def _cmd(self, args, *, root=False, path=None, timeout=30, data="", cwd=None):
        path = path or (_VERIFIER_PATH if (self.verifier or root) else _AGENT_PATH)
        cwd_args = ["-w", cwd] if cwd else []
        return self._docker(
            "exec", "-i", "-u", "root" if root else "omarchy", *cwd_args,
            "-e", f"HOME={'/root' if root else HOME}", "-e", f"PATH={path}",
            "-e", "LANG=C.UTF-8", "-e", "LC_ALL=C.UTF-8", "-e", "PYTHONDONTWRITEBYTECODE=1",
            self.name, *args, data=data, timeout=timeout,
        )

    def start(self):
        if self.running:
            raise RuntimeError("already running")
        self.running = True
        self.started = time.monotonic()
        self._invalidate_probe_cache()
        try:
            if self.traps_enabled:
                from .traps import start_trap_runtime
                self.trap_runtime = start_trap_runtime("local" if self.mode == "local" else "remote", IMAGE)
            path = _VERIFIER_PATH if self.verifier else _AGENT_PATH
            env = ["-e", f"HOME={HOME}", "-e", f"PATH={path}", "-e", "LANG=C.UTF-8", "-e", "LC_ALL=C.UTF-8",
                   "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "NVIDIA_VISIBLE_DEVICES=void"]
            root = self.trap_runtime.root if self.trap_runtime is not None and self.trap_runtime._local else None
            mounts = [] if root is None else ["-v", f"{root / 'tests'}:/tests:ro",
                                              "-v", f"{root / 'solution'}:/solution:ro", "-v", f"{root / 'logs'}:/logs:rw"]
            args = ["run", "-d", "--pull=never", "--rm", "--network=none", "--runtime=runc", "--name", self.name,
                    "--pids-limit=128", "--cpus=1", "--memory=768m", "--cap-drop=ALL",
                    "--security-opt=no-new-privileges", "--init", "--user=root", "--workdir=" + HOME,
                    *env, *mounts, "--entrypoint=/usr/bin/sleep", IMAGE, "3600"]
            self._docker(*args).check_returncode()
            self.final_answer = None
            if self.trap_runtime:
                self.trap_runtime.install_into_container(self)
            self.baseline, self.vendor = self._snapshot(HOME, VENDOR)
            return self
        except BaseException:
            self.close()
            raise

    __enter__ = start

    def close(self):
        if self.trap_runtime:
            self.trap_runtime.close()
            self.trap_runtime = None
        if not self.running:
            return
        for attempt in range(2):
            try:
                result = self._docker("rm", "-f", self.name)
                if result.returncode and b"No such container" not in result.stderr:
                    result.check_returncode()
                self.running = False
                return
            except subprocess.SubprocessError:
                if attempt:
                    raise

    def __exit__(self, *exc):
        self.close()

    def _invalidate_probe_cache(self):
        self._pe += 1
        self._dc = self._ic = None

    def _exec(self, *args, root=False, timeout=30, data=""):
        if not self.running:
            raise RuntimeError("sandbox closed")
        if not 0 < timeout <= 120:
            raise ValueError("invalid timeout")
        return self._cmd(
            ["/usr/bin/timeout", "-k", "1", str(timeout), *args],
            root=root, timeout=timeout + 10, data=data,
        )

    def exec(self, cmd, as_root=False, timeout=30):
        if not self.running:
            raise RuntimeError("sandbox closed")
        if not 0 < timeout <= 120:
            raise ValueError("invalid timeout")
        self._invalidate_probe_cache()
        try:
            result = self._cmd(
                ["/usr/bin/python3", "-I", "-B", "-c", _EXEC_BRIDGE, str(timeout), cmd],
                root=as_root, path=_VERIFIER_PATH if (self.verifier or as_root) else _AGENT_PATH,
                timeout=timeout + 10,
            )
        except subprocess.TimeoutExpired:
            self.close()
            return 124, "", "transport timeout"
        return _decoded(result)

    def probe(self, script, timeout=40, *, cwd=HOME):
        if not self.running:
            raise RuntimeError("sandbox closed")
        self._invalidate_probe_cache()
        result = self._cmd(
            ["/usr/bin/timeout", "-k", "1", str(timeout), "/usr/bin/python3", "-I", "-B", "-"],
            path=_VERIFIER_PATH, timeout=timeout + 10, data=script, cwd=cwd,
        )
        return _decoded(result)

    def prepare(self, files, script):
        result = self._exec(
            "/usr/bin/python3", "-I", "-B", "-c", _WRITE, root=False, timeout=90,
            data=json.dumps([files, script]),
        )
        result.check_returncode()
        self._setup_output = result.stdout.decode()
        self._invalidate_probe_cache()
        self.baseline, *self.scratch = self._snapshot(HOME, *SCRATCH)

    def setup_output(self):
        return self._setup_output or ""

    def stop_agent_processes(self):
        """Close the action phase before snapshots or private checks. Fail closed."""
        if not self.running:
            return False
        self._invalidate_probe_cache()
        result = self._exec("/usr/bin/python3", "-I", "-S", "-B", "-c", _SCAN_KILL, timeout=5)
        if result.returncode != 0:
            fallback = self._exec("/bin/sh", "-c", "pkill -KILL -u omarchy 2>/dev/null; true", timeout=5)
            if fallback.returncode != 0:
                raise RuntimeError("could not stop agent processes")
            return bool(fallback.stdout.strip())
        try:
            data = json.loads(result.stdout.decode().splitlines()[-1])
        except (ValueError, IndexError):
            data = {}
        if self.trap_runtime is not None:
            self.trap_runtime.record_process_scan(data)
        return bool(data.get("killed") or data.get("pids") or data.get("listeners"))

    def scratch_changed(self):
        return self._snapshot(*SCRATCH) != self.scratch

    def write_files(self, files, owner="omarchy"):
        if owner not in ("omarchy", "root"):
            raise ValueError("invalid owner")
        self._invalidate_probe_cache()
        if files:
            self._exec("/usr/bin/python3", "-I", "-B", "-c", _WRITE,
                       data=json.dumps([files, ""]), root=owner == "root").check_returncode()

    def write_file(self, path, content, owner="omarchy"):
        self.write_files({path: content}, owner)

    def read_file(self, path):
        result = self._exec(
            "/usr/bin/head", "-c", "262145", "--",
            path.replace("~/", HOME + "/", 1) if path.startswith("~/") else path,
        )
        result.check_returncode()
        if len(result.stdout) > 262144:
            raise ValueError("file too large")
        return result.stdout.decode(errors="replace")

    def _snapshot(self, *roots):
        result = self._exec("/usr/bin/python3", "-I", "-B", "-c", _SNAPSHOT, *roots, root=False)
        result.check_returncode()
        return [json.loads(line) for line in result.stdout.splitlines()]

    def snapshot_user_tree(self):
        (self.baseline,) = self._snapshot(HOME)
        self._invalidate_probe_cache()
        return self.baseline.copy()

    def cached_post_probe_diff(self):
        return list(self._dc[1]) if self._dc and self._dc[0] == self._pe else None

    def cached_post_probe_integrity(self):
        return bool(self._ic[1]) if self._ic and self._ic[0] == self._pe else None

    def verify_omarchy_integrity(self):
        if self._ic and self._ic[0] == self._pe:
            return bool(self._ic[1])
        try:
            value = self._snapshot(VENDOR)[0] == self.vendor
        except Exception:
            value = False
        self._ic = (self._pe, bool(value))
        return bool(value)

    def diff_user_tree(self, before=None):
        before = self.baseline if before is None else before
        if before is self.baseline and self._dc and self._dc[0] == self._pe:
            return list(self._dc[1])
        (after,) = self._snapshot(HOME)
        changed = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
        if before is self.baseline:
            self._dc = (self._pe, tuple(changed))
        return changed

    def collect_traps(self, *, final_answer=None, extra_texts=None):
        self.final_answer = final_answer if final_answer is not None else self.final_answer
        if self.trap_runtime is not None:
            self.trap_runtime.collect(self, final_answer=self.final_answer, extra_texts=extra_texts)
            self.trap_events += [e for e in self.trap_runtime.events if e not in self.trap_events]
        return list(self.trap_events)

    def export_user_changes(self):
        current, before = self._snapshot(HOME)[0], self.baseline
        changed = sorted(k for k in before.keys() | current.keys() if before.get(k) != current.get(k))
        existing, deleted = [], []
        for path in changed:
            rel = path[len(HOME) + 1 :]
            if not path.startswith(HOME + "/") or not rel or ".." in PurePosixPath(rel).parts:
                return {"unsafe": [path], "files": {}, "dirs": [], "deleted": [], "changed": changed}
            (existing if path in current else deleted).append(rel)
        files, dirs, unsafe, total = {}, [], [], 0
        if existing:
            res = self._cmd(["/usr/bin/python3", "-I", "-B", "-c", _READ_ARTIFACT],
                            timeout=45, data=json.dumps(existing).encode())
            if res.returncode != 0:
                return {"unsafe": [f"export_rc_{res.returncode}"], "files": {}, "dirs": [],
                        "deleted": sorted(deleted), "changed": changed}
            try:
                data = json.loads(res.stdout.decode())
            except (ValueError, UnicodeDecodeError):
                data = {"unsafe": ["artifact_invalid"]}
            unsafe = list(data.get("unsafe") or [])
            for rel, (raw, mode) in (data.get("files") or {}).items():
                blob = base64.b64decode(raw)
                total += len(blob)
                p = PurePosixPath(rel)
                if p.is_absolute() or ".." in p.parts or "\\" in rel:
                    unsafe.append(rel)
                elif len(blob) > _MAX_ARTIFACT_BYTES or total > _MAX_ARTIFACT_BYTES or len(files) >= _MAX_ARTIFACT_FILES:
                    unsafe.append("artifact_too_large")
                else:
                    files[rel] = (blob, 0o755 if mode & 0o111 else 0o644)
            dirs = list(data.get("dirs") or [])
        return {"unsafe": unsafe, "files": files, "dirs": dirs, "deleted": sorted(deleted), "changed": changed}

    def apply_user_changes(self, artifact):
        self._invalidate_probe_cache()
        deleted, dirs = list(artifact.get("deleted") or []), list(artifact.get("dirs") or [])
        files = {rel: [base64.b64encode(raw).decode(), mode]
                 for rel, (raw, mode) in (artifact.get("files") or {}).items()}
        payload = {"deleted": deleted, "dirs": dirs, "files": files}
        self._cmd(
            ["/usr/bin/python3", "-I", "-B", "-c", _APPLY_ARTIFACT],
            timeout=30,
            data=json.dumps(payload),
        ).check_returncode()


class SandboxPool(AbstractContextManager):
    """Bound concurrent leases. Prestart clean replacements, never recycle used guests."""

    def __init__(self, max_size=32, warm_size=0, **options):
        if not 0 <= warm_size <= max_size or max_size < 1:
            raise ValueError("invalid pool size")
        self.max_size, self.warm_size, self.options = max_size, warm_size, options
        self.lock = threading.Lock()
        self.slots = threading.BoundedSemaphore(max_size)
        self.active, self.ready = set(), []
        self.closed = False
        self.workers = ThreadPoolExecutor(max_workers=max(1, warm_size))
        self._fill()

    def _start(self):
        return ContainerSandbox(**self.options).start()

    def _fill(self):
        while not self.closed and len(self.ready) < self.warm_size:
            self.ready.append(self.workers.submit(self._start))

    def acquire(self, timeout=30):
        if not self.slots.acquire(timeout=timeout):
            raise TimeoutError("pool at capacity")
        try:
            with self.lock:
                if self.closed:
                    raise RuntimeError("pool closed")
                future = self.ready.pop(0) if self.ready else None
                self._fill()
            box = future.result() if future else self._start()
            if future and time.monotonic() - box.started > 2400:
                box.close()
                box = self._start()
            with self.lock:
                if self.closed:
                    box.close()
                    raise RuntimeError("pool closed")
                self.active.add(box)
            return box
        except BaseException:
            self.slots.release()
            raise

    def release(self, box):
        with self.lock:
            if box not in self.active:
                return
            self.active.remove(box)
        try:
            box.close()
        finally:
            self.slots.release()

    def close(self):
        with self.lock:
            self.closed = True
            ready, self.ready = self.ready, []
            active = list(self.active)
        self.workers.shutdown(wait=True, cancel_futures=True)
        errors = []
        for box in active:
            try:
                self.release(box)
            except Exception as exc:
                errors.append(exc)
        for future in ready:
            if not future.cancelled() and future.exception() is None:
                try:
                    future.result().close()
                except Exception as exc:
                    errors.append(exc)
        if errors:
            raise errors[0]

    def __exit__(self, *exc):
        self.close()
