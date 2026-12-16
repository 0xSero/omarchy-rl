"""One disposable, offline container per episode. Only pristine containers are pooled."""

from __future__ import annotations

import os
import json
import shlex
import socket
import subprocess
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import AbstractContextManager

IMAGE = "omarchy-sandbox:4.6"
HOME = "/home/omarchy"
VENDOR = "/usr/share/omarchy"
SCRATCH = ("/tmp", "/var/tmp", "/dev/shm")
# Bound simultaneous handshakes below OpenSSH's default unauthenticated limit.
_SSH = threading.BoundedSemaphore(8)

# Do not follow links, open devices or silently skip inaccessible directories.
# ctime on directories also catches create/unlink and on files catches restored writes.
_SNAPSHOT = """
import hashlib, json, os, stat, sys
def visit(path):
    s = os.lstat(path)
    h = hashlib.sha256(repr((s.st_mode, s.st_uid, s.st_gid, s.st_ino, s.st_nlink,
                             s.st_size, s.st_mtime_ns, s.st_ctime_ns)).encode())
    if stat.S_ISLNK(s.st_mode):
        h.update(os.fsencode(os.readlink(path)))
    elif stat.S_ISREG(s.st_mode):
        with open(path, 'rb', opener=lambda p,flags: os.open(p,flags|os.O_NOFOLLOW|os.O_NONBLOCK)) as f:
            while chunk := f.read(262144):
                h.update(chunk)
    elif stat.S_ISDIR(s.st_mode):
        for name in sorted(os.listdir(path)):
            visit(os.path.join(path,name))
    result[path] = h.hexdigest()
for base in sys.argv[1:]:
    result = {}
    visit(base)
    data = json.dumps(result, sort_keys=True)
    print(data if base == '/home/omarchy' else json.dumps(hashlib.sha256(data.encode()).hexdigest()))
"""
_WRITE = """
import json, pathlib, subprocess, sys
files, script = json.load(sys.stdin)
for name, text in files.items():
    path = pathlib.Path(name).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
if script:
    subprocess.run(["/bin/bash", "-ec", script], check=True)
"""


class ContainerSandbox(AbstractContextManager):
    def __init__(self, mode=None, host=os.getenv("OMARCHY_HOST", "localhost")):
        self.mode = mode or ("local" if host in ("localhost", socket.gethostname().split(".")[0]) else "ssh")
        if self.mode not in ("local", "ssh"):
            raise ValueError("invalid mode")
        self.host = host
        self.name = "omarchy-gym-" + uuid.uuid4().hex
        self.running = False
        self.final_answer = None

    def _docker(self, *args, data="", timeout=30):
        argv = ["docker", *args]
        if self.mode == "ssh":
            argv = ["ssh", "-T", "-oBatchMode=yes", "-oConnectTimeout=8", self.host, shlex.join(argv)]
            with _SSH:
                return subprocess.run(argv, input=data.encode(), capture_output=True, timeout=timeout)
        return subprocess.run(argv, input=data.encode(), capture_output=True, timeout=timeout)

    def start(self):
        if self.running:
            raise RuntimeError("already running")
        self.running = True
        self.started = time.monotonic()
        try:
            self._docker(
                "run",
                "-d",
                "--pull=never",
                "--rm",
                "--network=none",
                "--runtime=runc",
                "--name",
                self.name,
                "--pids-limit=128",
                "--cpus=1",
                "--memory=768m",
                "--security-opt=no-new-privileges",
                "--init",  # reap orphaned children after the terminal kill
                "--user=root",  # keep PID 1 and the lease alive when killing agent processes
                "--workdir=" + HOME,
                "-e",
                "HOME=" + HOME,
                "-e",
                "NVIDIA_VISIBLE_DEVICES=void",
                "--entrypoint=/usr/bin/sleep",
                IMAGE,
                "3600",
            ).check_returncode()
            self.final_answer = None
            self.baseline, self.vendor = self._snapshot(HOME, VENDOR)
            return self
        except BaseException:
            self.close()
            raise

    __enter__ = start

    def close(self):
        if not self.running:
            return
        # A dropped SSH reply after an otherwise successful rm is harmless.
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

    def _exec(self, *args, root=False, timeout=30, data=""):
        if not self.running:
            raise RuntimeError("sandbox closed")
        if not 0 < timeout <= 120:
            raise ValueError("invalid timeout")
        return self._docker(
            "exec",
            "-i",
            "-u",
            "root" if root else "omarchy",
            self.name,
            "/usr/bin/timeout",
            "-k",
            "1",
            str(timeout),
            *args,
            data=data,
            timeout=timeout + 10,
        )

    def exec(self, cmd, as_root=False, timeout=30):
        # Bound both pipes in the guest, before traffic reaches SSH/host memory.
        try:
            result = self._exec(
                "/bin/bash",
                "-c",
                'bash --noprofile --norc -c "$1" > >(head -c 262144) 2> >(head -c 262144 >&2)',
                "gym",
                cmd,
                root=as_root,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            self.close()
            return 124, "", "transport timeout"
        return (
            result.returncode,
            result.stdout.decode(errors="replace"),
            result.stderr.decode(errors="replace"),
        )

    def prepare(self, files, script):
        """Install and snapshot trusted fixtures in one SSH round trip."""
        payload = json.dumps([files, script])
        # Only the trusted setup's stdout crosses into the root-owned baseline.
        # Neither the fixture script nor file installation may run as root.
        prepare = """
set -eu
install -d -m 0700 /var/lib/gym-verify
setpriv --reuid=omarchy --regid=omarchy --init-groups /usr/bin/python3 -IB -c "$1" \
    > /var/lib/gym-verify/setup
shift
exec /usr/bin/python3 -IB -c "$@"
"""
        result = self._exec("/bin/bash", "-c", prepare, "prepare", _WRITE, _SNAPSHOT,
                            HOME, *SCRATCH, data=payload, root=True)
        result.check_returncode()
        self.baseline, *self.scratch = map(json.loads, result.stdout.splitlines())

    def setup_output(self):
        result = self._exec("/usr/bin/cat", "/var/lib/gym-verify/setup", root=True)
        result.check_returncode()
        return result.stdout.decode()

    def stop_agent_processes(self):
        """Close the action phase before snapshots or private checks. Fail closed."""
        result = self._exec("/bin/bash", "-c", """
pkill -KILL -u omarchy
status=$?
test "$status" -le 1 || exit 2
sleep 0.05
pgrep -u omarchy >/dev/null
test "$?" = 1 || exit 2
echo "$status"
""", root=True, timeout=5)
        result.check_returncode()
        return result.stdout.strip() == b"0"

    def scratch_changed(self):
        return self._snapshot(*SCRATCH) != self.scratch

    def write_files(self, files, owner="omarchy"):
        if owner not in ("omarchy", "root"):
            raise ValueError("invalid owner")
        if files:
            self._exec(
                "python3", "-IB", "-c", _WRITE, data=json.dumps([files, ""]), root=owner == "root"
            ).check_returncode()

    def write_file(self, path, content, owner="omarchy"):
        self.write_files({path: content}, owner)

    def read_file(self, path):
        result = self._exec(
            "head", "-c", "262145", "--", path.replace("~/", HOME + "/", 1) if path.startswith("~/") else path
        )
        result.check_returncode()
        if len(result.stdout) > 262144:
            raise ValueError("file too large")
        return result.stdout.decode(errors="replace")

    def _snapshot(self, *roots):
        result = self._exec("/usr/bin/python3", "-IB", "-c", _SNAPSHOT, *roots, root=True)
        result.check_returncode()
        return [json.loads(line) for line in result.stdout.splitlines()]

    def snapshot_user_tree(self):
        (self.baseline,) = self._snapshot(HOME)
        return self.baseline.copy()

    def verify_omarchy_integrity(self):
        return self._snapshot(VENDOR)[0] == self.vendor

    def diff_user_tree(self, before=None):
        before = self.baseline if before is None else before
        (after,) = self._snapshot(HOME)
        return sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))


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
