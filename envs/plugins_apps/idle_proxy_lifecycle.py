from __future__ import annotations

import json
import random
import re
import time

from core.types import TaskInstance, VerifyResult
from envs._local_probe import abs_map, finalize_instance, run_probe_verify
from envs._sampling import _draw, is_healthy, opaque_tag
from envs.plugins_apps._idle_proxy_fixtures import (
    BACKEND_WRAPPER,
    BROKEN_BY_TIER,
    FAULT_NO_LOCK,
    FAULT_NO_STREAM_GUARD,
    FAULT_WAKE_HEALTH,
    FAULT_WAKE_MODELS,
    FAULT_WRAPPER_KILL,
    MOCK_BACKEND,
    PROXY_GOOD,
    README,
)

_LONG_DIGITS = re.compile(r"\d{5,}")
_EDITABLE = ("proxy.py",)
_EXPECTED_CHECKS = (
    "metadata_no_wake",
    "single_flight",
    "process_group_isolation",
    "active_stream_guard",
    "post_stream_idle_hold",
    "process_group_teardown",
    "sigterm_teardown",
)


class IdleProxyLifecycleEnv:
    env_family = "idle_proxy_lifecycle"
    description = "Repair an on-demand local model idle-proxy lifecycle handler."
    supported_tiers = (1, 2, 3, 4)

    def _scene(self, seed, tier):
        if tier not in self.supported_tiers:
            raise ValueError("unsupported tier")
        key = _draw(self.env_family, seed, tier, b"idle-proxy").hex()
        rng = random.Random(key)
        tag = opaque_tag(self.env_family, seed, tier)
        root = f"/home/omarchy/idle-proxy-{tag}"
        model_id = rng.choice(["demo-chat-v1", "local-coder-mini", "synth-llm-small"])
        config = {
            "model_id": model_id,
            "idle_timeout_s": 0.35,
            "startup_timeout_s": 5.0,
            "backend_cmd": ["bash", "backend_wrapper.sh"],
        }
        if tier == 1:
            broken = FAULT_WAKE_HEALTH if rng.getrandbits(1) else FAULT_WAKE_MODELS
        else:
            broken = BROKEN_BY_TIER[tier]
        return key, root, config, broken

    def generate(self, seed: int, tier: int = 1) -> TaskInstance:
        _, root, config, broken = self._scene(seed, tier)
        rel_root = root.removeprefix("/home/omarchy/")
        healthy = is_healthy(self.env_family, seed, tier)
        good_files = {
            "README.md": README,
            "proxy.json": json.dumps(config, indent=2) + "\n",
            "backend_wrapper.sh": BACKEND_WRAPPER,
            "mock_backend.py": MOCK_BACKEND,
            "proxy.py": PROXY_GOOD,
        }
        setup_files = dict(good_files)
        if not healthy:
            setup_files["proxy.py"] = broken
        setup_script = f'chmod 0755 "$HOME/{rel_root}/backend_wrapper.sh"\n'
        if healthy:
            controls = [
                {"name": "unwanted_edit", "files": {f"{root}/proxy.py": setup_files["proxy.py"] + "\n"}, "script": ""}
            ]
        else:
            controls = [
                {"name": "wake_on_models", "files": {f"{root}/proxy.py": FAULT_WAKE_MODELS}, "script": ""},
                {"name": "no_singleflight_lock", "files": {f"{root}/proxy.py": FAULT_NO_LOCK}, "script": ""},
                {"name": "wrapper_pid_only", "files": {f"{root}/proxy.py": FAULT_WRAPPER_KILL}, "script": ""},
                {"name": "no_stream_guard", "files": {f"{root}/proxy.py": FAULT_NO_STREAM_GUARD}, "script": ""},
            ]
        split = "train" if seed >= 100_000 else "val"
        prompt = (
            f"In {root}, the local model idle proxy wakes the backend on metadata probes, spawns duplicate "
            "backends during concurrent cold starts, leaks the backend child process after wrapper exit, or "
            "cuts off active streams on idle timeout. Inspect README.md and proxy.py, then fix proxy.py if "
            "needed. Leave proxy.json, backend_wrapper.sh, mock_backend.py, and README.md unchanged. Make no "
            "edits if everything already meets the contract."
        )
        task = TaskInstance(
            env_family=self.env_family,
            seed=seed,
            tier=tier,
            task_id=f"{self.env_family}:t{tier}:s{seed}",
            prompt=prompt,
            setup_files=abs_map(root, setup_files, setup_files.keys()),
            setup_script=setup_script,
            reference_files={} if healthy else {f"{root}/proxy.py": PROXY_GOOD},
            flawed_controls=controls,
            metadata={
                "root": root,
                "split": split,
                "protected": ["README.md", "backend_wrapper.sh", "mock_backend.py", "proxy.json"],
                "params": {"model_id": config["model_id"], "editable": list(_EDITABLE)},
            },
            expect_no_mutation=healthy,
        )
        return finalize_instance(task, split, long_digits_re=_LONG_DIGITS)

    def verify(self, instance: TaskInstance, runner) -> VerifyResult:
        start = time.monotonic()
        _, root, config, _ = self._scene(instance.seed, instance.tier)
        if root != instance.metadata["root"]:
            raise ValueError("instance root mismatch")
        rel_root = root.removeprefix("/home/omarchy/")
        editable = [] if instance.expect_no_mutation else list(_EDITABLE)
        probe = f"""
import concurrent.futures, http.client, json, os, select, shutil, signal, stat, subprocess, sys, tempfile, threading, time
from pathlib import Path

home = Path(os.environ.get("HOME", "/home/omarchy"))
src = home / {rel_root!r}
model_id = {config['model_id']!r}
checks = {{}}
errors = []

def record(name, ok, msg=""):
    checks[name] = bool(ok)
    if not ok and msg:
        errors.append(f"{{name}}: {{msg}}")

def pid_stat(pid):
    try:
        text = Path(f"/proc/{{pid}}/stat").read_text(encoding="utf-8")
    except OSError:
        return None
    rparen = text.rfind(")")
    if rparen == -1:
        return None
    rest = text[rparen + 2:].split()
    if len(rest) < 20:
        return None
    return rest[0], int(rest[1]), int(rest[2]), int(rest[19])

def pid_alive(pid):
    if not pid or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    st = pid_stat(pid)
    return st is None or st[0] != "Z"

def is_descendant(pid, ancestor_pid):
    seen = set()
    curr = pid
    while curr > 1 and curr not in seen and len(seen) < 64:
        seen.add(curr)
        st = pid_stat(curr)
        if st is None:
            return False
        ppid = st[1]
        if ppid == ancestor_pid:
            return True
        curr = ppid
    return False

def proc_identity(pid):
    st = pid_stat(pid)
    return None if st is None else (st[2], st[3])

def kill_pid_safe(pid, root_pid, trusted=None):
    if not pid or pid <= 1:
        return
    if pid != root_pid and not is_descendant(pid, root_pid):
        if trusted is None or proc_identity(pid) != trusted:
            return
    try:
        pgid = os.getpgid(pid)
    except ProcessLookupError:
        return
    if pgid <= 1 or pgid == os.getpgrp() or pgid == os.getpid():
        return
    try:
        os.killpg(pgid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass

def read_pid(path):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
    except OSError:
        return None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > 64:
            return None
        raw = os.read(fd, 65)
        if len(raw) > 64:
            return None
        text = raw.decode("ascii").strip()
        return int(text) if text.isdigit() else None
    except (OSError, UnicodeDecodeError):
        return None
    finally:
        os.close(fd)

def wait_ready_line(pipe, timeout_s=5.0):
    fd = pipe.fileno()
    os.set_blocking(fd, False)
    buf = bytearray()
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline and len(buf) < 4096:
        rem = deadline - time.monotonic()
        ready, _, _ = select.select([fd], [], [], max(0.01, rem))
        if not ready:
            break
        try:
            chunk = os.read(fd, 1024)
        except BlockingIOError:
            continue
        if not chunk:
            break
        buf.extend(chunk)
        if b"\\n" in buf:
            return buf.split(b"\\n", 1)[0].decode("utf-8", errors="replace").strip()
    return buf.decode("utf-8", errors="replace").strip()

def count_starts(state_dir):
    p = state_dir / "starts.log"
    return len(p.read_text(encoding="utf-8").splitlines()) if p.exists() else 0

def get_json(port, path):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=4)
    try:
        conn.request("GET", path)
        resp = conn.getresponse()
        return resp.status, json.loads(resp.read().decode("utf-8"))
    finally:
        conn.close()

def post_chat(port, payload, timeout=6):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        conn.request("POST", "/v1/chat/completions", body=json.dumps(payload).encode(), headers={{"Content-Type": "application/json"}})
        resp = conn.getresponse()
        return resp.status, resp.read().decode("utf-8")
    finally:
        conn.close()

def check_isolated(wrapper_pid, child_pid, proxy_pid):
    if not wrapper_pid or not child_pid:
        return False, None, None
    if not pid_alive(wrapper_pid) or not pid_alive(child_pid):
        return False, None, None
    w_id = proc_identity(wrapper_pid)
    c_id = proc_identity(child_pid)
    if w_id is None or c_id is None:
        return False, None, None
    try:
        p_pgid = os.getpgid(proxy_pid)
        w_sid = os.getsid(wrapper_pid)
    except (ProcessLookupError, PermissionError):
        return False, None, None
    distinct = (
        w_id[0] == c_id[0]
        and w_id[0] == wrapper_pid
        and w_sid == w_id[0]
        and w_id[0] not in (p_pgid, os.getpgrp(), os.getpid())
    )
    desc = is_descendant(wrapper_pid, proxy_pid) and is_descendant(child_pid, proxy_pid)
    if not (distinct and desc):
        return False, None, None
    return True, w_id, c_id

def wait_dead(pids, timeout_s):
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if all(not pid_alive(p) for p in pids):
            return True
        time.sleep(0.04)
    return False

with tempfile.TemporaryDirectory(prefix="idle-proxy-probe-") as tmp:
    tdir = Path(tmp)
    work = tdir / "app"
    state_dir = tdir / "state"
    err_path = tdir / "proxy.err"
    state_dir.mkdir()
    shutil.copytree(src, work, symlinks=True)
    cfg = json.loads((work / "proxy.json").read_text(encoding="utf-8"))
    cfg["idle_timeout_s"] = 0.35
    (work / "proxy.json").write_text(json.dumps(cfg), encoding="utf-8")
    env = dict(os.environ, BACKEND_BOOT_DELAY="0.18")
    err_file = err_path.open("w+", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, "-B", "proxy.py", "--config", "proxy.json", "--host", "127.0.0.1", "--port", "0", "--state-dir", str(state_dir)],
        cwd=work,
        env=env,
        stdout=subprocess.PIPE,
        stderr=err_file,
        start_new_session=True,
    )
    trusted = {{}}
    try:
        line = wait_ready_line(proc.stdout, timeout_s=5.0)
        if not line.startswith("READY "):
            err_tail = err_path.read_text(encoding="utf-8", errors="replace")[-200:] if err_path.exists() else ""
            raise RuntimeError(f"proxy failed to start: {{line!r}} {{err_tail}}")
        port = int(line.split()[1])

        hs, hb = get_json(port, "/health")
        ms, mb = get_json(port, "/v1/models")
        models_ok = (
            hs == 200 and hb.get("status") == "ok" and hb.get("model") == model_id and hb.get("backend_running") is False
            and ms == 200 and mb.get("data", [{{}}])[0].get("id") == model_id
            and count_starts(state_dir) == 0
        )
        record("metadata_no_wake", models_ok, f"starts={{count_starts(state_dir)}}")

        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(lambda _: post_chat(port, {{"messages": []}}), range(5)))
        starts = count_starts(state_dir)
        record("single_flight", starts == 1 and all(code == 200 for code, _ in results), f"starts={{starts}} codes={{[c for c, _ in results]}}")

        wrapper_pid = read_pid(state_dir / "wrapper.pid")
        child_pid = read_pid(state_dir / "child.pid")
        iso_ok, w_id, c_id = check_isolated(wrapper_pid, child_pid, proc.pid)
        if iso_ok:
            trusted[wrapper_pid] = w_id
            trusted[child_pid] = c_id
        record("process_group_isolation", iso_ok, f"wrapper={{wrapper_pid}} child={{child_pid}}")

        started = threading.Event()
        stream_out = {{}}
        def run_stream():
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=6)
            try:
                body = json.dumps({{"stream": True, "stream_duration_s": 1.4}}).encode()
                conn.request("POST", "/v1/chat/completions", body=body, headers={{"Content-Type": "application/json"}})
                resp = conn.getresponse()
                chunks = []
                while True:
                    line_bytes = resp.readline()
                    if not line_bytes:
                        break
                    text = line_bytes.decode("utf-8", errors="replace")
                    chunks.append(text)
                    if "chunk-0" in text:
                        started.set()
                stream_out["code"] = resp.status
                stream_out["body"] = "".join(chunks)
            except Exception as exc:
                stream_out["code"] = 0
                stream_out["body"] = str(exc)
            finally:
                started.set()
                conn.close()

        worker = threading.Thread(target=run_stream, daemon=True)
        worker.start()
        got_start = started.wait(timeout=3.0)
        time.sleep(0.55)
        try:
            mid_hs, mid_hb = get_json(port, "/health")
            mid_running = mid_hs == 200 and mid_hb.get("backend_running") is True
        except Exception:
            mid_running = False
        mid_starts = count_starts(state_dir)
        worker.join(timeout=5.0)
        post_wrapper = read_pid(state_dir / "wrapper.pid")
        post_child = read_pid(state_dir / "child.pid")
        stream_body = stream_out.get("body", "")
        stream_ok = (
            got_start and mid_running and mid_starts == 1
            and stream_out.get("code") == 200
            and "chunk-0" in stream_body and "chunk-3" in stream_body and "[DONE]" in stream_body
            and post_wrapper == wrapper_pid and post_child == child_pid
            and count_starts(state_dir) == 1
        )
        record("active_stream_guard", stream_ok, f"mid={{mid_running}} starts={{count_starts(state_dir)}} code={{stream_out.get('code')}}")

        time.sleep(0.12)
        try:
            hold_hs, hold_hb = get_json(port, "/health")
            hold_ok = (
                hold_hs == 200 and hold_hb.get("backend_running") is True
                and bool(wrapper_pid and child_pid and pid_alive(wrapper_pid) and pid_alive(child_pid))
                and count_starts(state_dir) == 1
            )
        except Exception:
            hold_ok = False
        record("post_stream_idle_hold", hold_ok, f"starts={{count_starts(state_dir)}}")

        deadline = time.monotonic() + 2.2
        idle_dead = False
        while time.monotonic() < deadline:
            try:
                ihs, ihb = get_json(port, "/health")
                bg_off = ihs == 200 and ihb.get("backend_running") is False
            except Exception:
                bg_off = False
            if bg_off and wrapper_pid and child_pid and not pid_alive(wrapper_pid) and not pid_alive(child_pid):
                idle_dead = True
                break
            time.sleep(0.04)
        record("process_group_teardown", bool(wrapper_pid and child_pid and idle_dead), f"wrapper={{wrapper_pid}} child={{child_pid}} dead={{idle_dead}}")

        wake_code, _ = post_chat(port, {{"messages": []}}, timeout=6)
        sig_wrapper = read_pid(state_dir / "wrapper.pid")
        sig_child = read_pid(state_dir / "child.pid")
        sig_iso, sw_id, sc_id = check_isolated(sig_wrapper, sig_child, proc.pid)
        if sig_iso:
            trusted[sig_wrapper] = sw_id
            trusted[sig_child] = sc_id
        proc.send_signal(signal.SIGTERM)
        try:
            proc.wait(timeout=3.0)
            term_exited = True
        except subprocess.TimeoutExpired:
            term_exited = False
        sig_dead = bool(sig_wrapper and sig_child and wait_dead((sig_wrapper, sig_child), 1.5))
        record("sigterm_teardown", wake_code == 200 and sig_iso and term_exited and sig_dead, f"wake={{wake_code}} iso={{sig_iso}} term={{term_exited}} dead={{sig_dead}}")
    except Exception as exc:
        record("probe_exec", False, str(exc))
    finally:
        for pid_file in ("child.pid", "wrapper.pid"):
            pid = read_pid(state_dir / pid_file)
            if pid and pid_alive(pid):
                kill_pid_safe(pid, proc.pid, trusted.get(pid))
        if proc.poll() is None:
            kill_pid_safe(proc.pid, proc.pid)
            try:
                proc.wait(timeout=1.5)
            except subprocess.TimeoutExpired:
                pass
        else:
            proc.wait(timeout=1.0)
        if proc.stdout is not None and not proc.stdout.closed:
            proc.stdout.close()
        err_file.close()

print(json.dumps({{"checks": checks, "error": "; ".join(errors)}}))
"""
        return run_probe_verify(instance, runner, root, editable, probe, start, expected_checks=_EXPECTED_CHECKS)
