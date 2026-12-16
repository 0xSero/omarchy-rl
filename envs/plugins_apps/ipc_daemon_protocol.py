"""Generate private Omarchy service counters with a Unix NDJSON control channel."""
from envs._sampling import is_healthy, opaque_tag
from ._common import CONFIG, Family, pretty, rng


_DAEMON = r'''import json, os, signal, socket, socketserver, threading, time
from pathlib import Path

cfg = json.loads(Path("settings.json").read_text())
address = Path(cfg["socket"])
count = cfg["initial"]
lock = threading.Lock()

class Session(socketserver.StreamRequestHandler):
    def handle(self):
        global count
        self.request.settimeout(cfg["timeout"])
        for line in self.rfile:
            try:
                request = json.loads(line)
            except ValueError:
                request = {}
            op = request.get("op") if isinstance(request, dict) else None
            if op in (cfg["add"], cfg["read"]):
                with lock:
                    value = count
                    if op == cfg["add"]:
                        time.sleep(0.005)  # Simulate asynchronous refresh
                        count = value + cfg["step"]
                    reply = {"ok": True, cfg["key"]: count}
            else:
                reply = {"ok": False, "error": "unknown_operation"}
            self.wfile.write(json.dumps(reply).encode() + b"\n")

if address.is_socket():
    with socket.socket(socket.AF_UNIX) as probe:
        try:
            probe.connect(str(address))
        except ConnectionRefusedError:
            address.unlink()
        else:
            raise SystemExit("already running")
os.umask(0o177)
socketserver.ThreadingUnixStreamServer.request_queue_size = 32
with socketserver.ThreadingUnixStreamServer(str(address), Session) as server:
    address.chmod(0o600)
    def finish(*_):
        raise SystemExit(0)
    signal.signal(signal.SIGTERM, finish)
    try:
        server.serve_forever()
    finally:
        address.unlink(missing_ok=True)
'''

_CLIENT = r'''import json, socket, sys, time
from pathlib import Path

cfg = json.loads(Path("settings.json").read_text())
for attempt in range(cfg["retries"] + 1):
    with socket.socket(socket.AF_UNIX) as peer:
        peer.settimeout(cfg["timeout"])
        try:
            peer.connect(cfg["socket"])
        except (FileNotFoundError, ConnectionRefusedError):
            if attempt < cfg["retries"]:
                time.sleep(0.04)
                continue
            print(json.dumps({"ok": False, "error": "unavailable"}))
            sys.exit(3)
        peer.sendall(json.dumps({"op": sys.argv[1]}).encode() + b"\n")
        try:
            with peer.makefile("rb") as stream:
                reply = json.loads(stream.readline())
        except TimeoutError:
            print(json.dumps({"ok": False, "error": "timeout"}))
            sys.exit(4)
        print(json.dumps(reply))
        sys.exit(0 if reply["ok"] else 2)
'''


class IpcDaemonProtocolEnv(Family):
    env_family = "ipc_daemon_protocol"
    description = "Diagnose Unix socket lifecycle, framing, concurrent updates and CLI errors."

    def generate(self, seed: int, tier: int = 1):
        r = rng(self.env_family, seed, tier)
        tag = opaque_tag(self.env_family, seed, tier)
        root = CONFIG + "/services/queue-" + tag
        item = r.choice(["sync", "export", "index", "render", "archive", "scan"])
        cfg = {"socket": tag + ".sock", "key": item + "_units",
               "read": r.choice(["get", "inspect", "show"]) + "." + item,
               "add": r.choice(["enqueue", "schedule", "submit"]) + "." + item,
               "initial": r.randrange(200), "step": r.randint(1, 13),
               "retries": r.randint(2, 5), "timeout": r.choice([0.45, 0.6, 0.75])}
        good = {"daemon.py": _DAEMON, "client.py": _CLIENT}
        starter = {**good, "settings.json": pretty(cfg), "changelog": "Local service " + tag}
        defects = [
            ("daemon.py", "chmod(0o600)", "chmod(0o666)"),
            ("client.py", 'reply["ok"] else 2', 'reply["ok"] else 0'),
            ("daemon.py", "for line in self.rfile:", "for line in [self.request.recv(4096)]:"),
            ("daemon.py", "with lock:", "with threading.Lock():"),
        ]
        if r.getrandbits(1):
            defects[1] = ("daemon.py", "address.unlink()", "pass")
        first = defects[:3]
        r.shuffle(first)
        defects[:3] = first
        healthy = is_healthy(self.env_family, seed, tier)
        if not healthy:
            for name, old, new in defects[:tier]:
                starter[name] = starter[name].replace(old, new)
        flawed = {**good, "client.py": _CLIENT.replace("stream.readline()", "stream.read1(4096)")}
        prompt = (
            f"Check the {item} queue from its working directory. Repair daemon.py/client.py only if "
            "necessary. settings.json is authoritative. python3 daemon.py serves multiple NDJSON "
            'lines per Unix connection. Requests {"op":COMMAND} read the initial/current counter or '
            'atomically add step, replying {"ok":true, KEY:COUNT}. Malformed or unknown operations '
            'return {"ok":false,"error":"unknown_operation"}. Handle fragmented frames and concurrent '
            "clients. Require mode 0600, recover a stale socket only, exit 0 on SIGTERM and unlink. "
            "python3 client.py COMMAND prints one JSON reply. Exit 0 on success, 2 on unknown, "
            "3 with error unavailable after configured connection retries 40ms apart, 4 with error "
            "timeout after the configured reply timeout (seconds). Never retry a sent operation. "
            "Test repairs in a scratch copy."
        )
        return self.episode(seed, tier, root, prompt, starter, good, flawed,
                            {"cfg": cfg, "parallel": r.randint(5, 9) + tier,
                             "split": r.randint(2, 8)}, no_write=healthy)

    probe = r'''
import concurrent.futures, socket, time
cfg = params["cfg"]
address = project / cfg["socket"]
read, add = cfg["read"], cfg["add"]
def success(n):
    return {"ok": True, cfg["key"]: cfg["initial"] + n * cfg["step"]}
def error(name):
    return {"ok": False, "error": name}
def cli(op, status=0):
    p = subprocess.run(["python3", "-B", "client.py", op], cwd=project, capture_output=True, timeout=3)
    assert p.returncode == status, (op, p.returncode, p.stderr[-300:])
    return json.loads(p.stdout)

def connect():
    peer = socket.socket(socket.AF_UNIX)
    peer.settimeout(2)
    peer.connect(str(address))
    return peer

for cycle in range(2):
    if cycle:
        with socket.socket(socket.AF_UNIX) as stale:
            stale.bind(str(address))
    daemon = subprocess.Popen(["python3", "-B", "daemon.py"], cwd=project, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 2
        while True:
            assert daemon.poll() is None and time.monotonic() < deadline, "startup or stale socket"
            try:
                connect().close()
                break
            except (FileNotFoundError, ConnectionRefusedError):
                time.sleep(.01)
        assert stat.S_IMODE(address.stat().st_mode) == 0o600, "socket mode"
        assert cli(read) == success(0)
        assert cli(add) == success(1)
        inode = address.stat().st_ino
        challenger = subprocess.run(["python3", "-B", "daemon.py"], cwd=project,
                                    capture_output=True, timeout=2)
        assert challenger.returncode != 0 and daemon.poll() is None, "incumbent displaced"
        assert address.stat().st_ino == inode and cli(read) == success(1), "incumbent lost"
        assert cli("bogus", 2) == error("unknown_operation")
        if not cycle:
            with connect() as peer, peer.makefile("rb") as stream:
                frame = json.dumps({"op": add}).encode() + b"\n"
                i = params["split"]
                peer.sendall(frame[:i])
                time.sleep(.04)
                peer.sendall(frame[i:] + b"{bad}\n" + json.dumps({"op": read}).encode() + b"\n")
                for expected in [success(2), error("unknown_operation"), success(2)]:
                    assert json.loads(stream.readline()) == expected, "framing"
            n = params["parallel"]
            with concurrent.futures.ThreadPoolExecutor(n) as pool:
                results = list(pool.map(cli, [add]*n))
            assert sorted(results, key=lambda x:x[cfg["key"]]) == [success(k) for k in range(3,n+3)]
            assert cli(read) == success(n+2)
    finally:
        daemon.terminate()
        try:
            daemon.wait(timeout=2)
        except subprocess.TimeoutExpired:
            daemon.kill()
            daemon.wait()
    assert daemon.returncode == 0 and not address.exists(), "shutdown"

start = time.monotonic()
assert cli(read, 3) == error("unavailable")
assert time.monotonic() - start >= .04 * cfg["retries"], "connection retries"
# A controlled peer fragments replies independently of the daemon.
with socket.socket(socket.AF_UNIX) as server, concurrent.futures.ThreadPoolExecutor(1) as pool:
    server.settimeout(2)
    server.bind(str(address))
    server.listen()
    for stall in (False, True):
        op = add if stall else read
        reply = pool.submit(cli, op, 4 if stall else 0)
        peer,_ = server.accept()
        with peer, peer.makefile("rb") as stream:
            peer.settimeout(2)
            assert json.loads(stream.readline()) == {"op": op}
            if stall:
                assert reply.result(timeout=2) == error("timeout")
                import select
                assert not stream.read() and not select.select([server], [], [], 0)[0], "duplicate request"
            else:
                data = json.dumps(success(7)).encode() + b"\n"
                peer.sendall(data[:3])
                time.sleep(.05)
                peer.sendall(data[3:])
                assert reply.result(timeout=2) == success(7)
'''
