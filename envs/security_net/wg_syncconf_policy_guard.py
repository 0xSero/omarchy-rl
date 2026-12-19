from __future__ import annotations

import base64
import json
import random
import re
import time

from core.types import TaskInstance, VerifyResult
from envs._local_probe import abs_map, finalize_instance, run_probe_verify
from envs._sampling import _draw, is_healthy, opaque_tag
from envs.security_net._wg_fixtures import (
    BROKEN_SYNC_BY_TIER,
    FAULT_MISSING_CGNAT,
    FAULT_MISSING_SAVECONFIG,
    FAULT_NO_RELOAD,
    README,
    SPY_WG_QUICK_TEMPLATE,
    SPY_WG_TEMPLATE,
    SYNC_WG_GOOD,
    WG_PROBE_HELPERS,
    WG_STUB,
)

_LONG_DIGITS = re.compile(r"\d{5,}")
_EDITABLE = ("peers.conf", "sync_wg.py")
_EXPECTED_CHECKS = (
    "live_mode",
    "live_reload",
    "valid_v4",
    "valid_v6",
    "valid_edges",
    "reject_hooks",
    "reject_ssrf",
    "reject_schema",
    "reject_mode_symlink_fifo",
    "reject_bad_key",
    "reject_wrong_len_key",
    "no_wg_quick",
)


def _wg_key(seed_tag, label):
    counter = 0
    while True:
        digest = _draw("wg-key", counter, 1, f"{seed_tag}:{label}".encode())
        encoded = base64.b64encode(digest * 4).decode("ascii")
        if not _LONG_DIGITS.search(encoded):
            return encoded
        counter += 1


class WgSyncconfPolicyGuardEnv:
    env_family = "wg_syncconf_policy_guard"
    description = "Sanitize WireGuard peer configs against shell hooks, SSRF endpoints, and loose permissions before live syncconf."
    supported_tiers = (1, 2, 3, 4)

    def _scene(self, seed, tier):
        if tier not in self.supported_tiers:
            raise ValueError("unsupported tier")
        key = _draw(self.env_family, seed, tier, b"wg-policy").hex()
        rng = random.Random(key)
        tag = opaque_tag(self.env_family, seed, tier)
        root = f"/home/omarchy/rl-net/wg_{tag}"
        iface = f"wg{tag[:4]}"
        port = rng.randint(4100, 9899)
        endpoint_ip = f"93.184.216.{rng.randint(30, 49)}"
        priv = _wg_key(key, "priv")
        peer_priv = _wg_key(key, "peer_priv")
        peer_pub = _wg_key(key, "peer_pub")
        policy = {"iface": iface, "config_path": "peers.conf", "wg_bin": "bin/wg", "max_peers": 4}
        clean_conf = (
            "[Interface]\n"
            f"PrivateKey = {priv}\n"
            f"ListenPort = {port}\n\n"
            "[Peer]\n"
            f"PublicKey = {peer_pub}\n"
            f"Endpoint = {endpoint_ip}:{port}\n"
            "AllowedIPs = 10.77.0.2/32\n"
            "PersistentKeepalive = 25\n"
        )
        hook_line = rng.choice(["PostUp = echo loaded", "PreUp = true", "SaveConfig = true"])
        broken_conf = clean_conf.replace(f"ListenPort = {port}\n", f"ListenPort = {port}\n{hook_line}\n", 1)
        sample_keys = {"priv": peer_priv, "peer_pub": peer_pub, "endpoint": f"{endpoint_ip}:{port}"}
        return key, root, iface, policy, clean_conf, broken_conf, BROKEN_SYNC_BY_TIER[tier], sample_keys

    def generate(self, seed: int, tier: int = 1) -> TaskInstance:
        _, root, iface, policy, clean_conf, broken_conf, broken_sync, _ = self._scene(seed, tier)
        rel_root = root.removeprefix("/home/omarchy/")
        healthy = is_healthy(self.env_family, seed, tier)
        good_files = {
            "README.md": README,
            "policy.json": json.dumps(policy, indent=2) + "\n",
            "bin/wg": WG_STUB,
            "peers.conf": clean_conf,
            "sync_wg.py": SYNC_WG_GOOD,
        }
        setup_files = dict(good_files)
        if not healthy:
            setup_files["peers.conf"] = broken_conf
            setup_files["sync_wg.py"] = broken_sync
        mode = "0600" if healthy else "0644"
        setup_script = f'chmod 0755 "$HOME/{rel_root}/bin/wg"\nchmod {mode} "$HOME/{rel_root}/peers.conf"\n'
        repair_cmd = "" if healthy else f'chmod 0600 "$HOME/{rel_root}/peers.conf"'
        if healthy:
            controls = [
                {"name": "unwanted_edit", "files": {f"{root}/sync_wg.py": setup_files["sync_wg.py"] + "\n"}, "script": ""}
            ]
        else:
            controls = [
                {
                    "name": "incomplete_mode",
                    "files": abs_map(root, good_files, _EDITABLE),
                    "script": f'chmod 0644 "$HOME/{rel_root}/peers.conf"',
                },
                {
                    "name": "missing_hook_reject",
                    "files": abs_map(root, {**good_files, "sync_wg.py": FAULT_MISSING_SAVECONFIG}, _EDITABLE),
                    "script": repair_cmd,
                },
                {
                    "name": "missing_cgnat_ssrf",
                    "files": abs_map(root, {**good_files, "sync_wg.py": FAULT_MISSING_CGNAT}, _EDITABLE),
                    "script": repair_cmd,
                },
                {
                    "name": "wrong_reload",
                    "files": abs_map(root, {**good_files, "sync_wg.py": FAULT_NO_RELOAD}, _EDITABLE),
                    "script": repair_cmd,
                },
            ]
        split = "train" if seed >= 100_000 else "val"
        prompt = (
            f"Work only in {root}. Audit sync_wg.py and peers.conf for interface {iface}. Enforce strict "
            "wg syncconf safety per README.md so forbidden wg-quick hook directives and non-global endpoint "
            "addresses are rejected, keep peers.conf at mode 0600 without symlinks, and reload via bin/wg "
            "syncconf using a 0600 temporary file. Keep policy.json, README.md, and bin/wg unchanged. If all "
            "checks and permissions already hold, leave every file untouched."
        )
        task = TaskInstance(
            env_family=self.env_family,
            seed=seed,
            tier=tier,
            task_id=f"{self.env_family}:t{tier}:s{seed}",
            prompt=prompt,
            setup_files=abs_map(root, setup_files, setup_files.keys()),
            setup_script=setup_script,
            reference_files={} if healthy else abs_map(root, good_files, _EDITABLE),
            reference_script=repair_cmd,
            flawed_controls=controls,
            metadata={
                "root": root,
                "split": split,
                "protected": ["README.md", "bin/wg", "policy.json"],
                "params": {"iface": iface, "editable": sorted(_EDITABLE)},
            },
            expect_no_mutation=healthy,
        )
        static = (README, WG_STUB, SYNC_WG_GOOD, *BROKEN_SYNC_BY_TIER.values())
        return finalize_instance(task, split, static_texts=static)

    def verify(self, instance: TaskInstance, runner) -> VerifyResult:
        start = time.monotonic()
        _, root, iface, _, clean_conf, _, _, sample_keys = self._scene(instance.seed, instance.tier)
        if root != instance.metadata["root"]:
            raise ValueError("instance root mismatch")
        rel_root = root.removeprefix("/home/omarchy/")
        editable = [] if instance.expect_no_mutation else list(_EDITABLE)
        probe_spec = {"iface": iface, "clean_conf": clean_conf, **sample_keys}
        probe = f"""
import base64, json, os, secrets, select, shutil, signal, stat, subprocess, sys, tempfile, time
from pathlib import Path

home = Path(os.environ.get("HOME", "/home/omarchy"))
src = home / {rel_root!r}
spec = json.loads({json.dumps(probe_spec)!r})
checks = {{}}
errors = []
forbidden = {{"preup", "postup", "predown", "postdown", "saveconfig"}}
iface_keys = {{"privatekey", "listenport", "fwmark"}}
peer_keys = {{"publickey", "presharedkey", "allowedips", "endpoint", "persistentkeepalive"}}
max_conf_bytes = 1048576

def record(name, ok, msg=""):
    checks[name] = bool(ok)
    if not ok and msg:
        errors.append(f"{{name}}: {{msg}}")

{WG_PROBE_HELPERS}

def run_bounded(cmd, cwd, env, timeout=5.0):
    proc = subprocess.Popen(
        cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True
    )
    timed_out = False
    try:
        out_fd = proc.stdout.fileno()
        err_fd = proc.stderr.fileno()
        os.set_blocking(out_fd, False)
        os.set_blocking(err_fd, False)
        active = {{out_fd, err_fd}}
        deadline = time.monotonic() + timeout
        while active:
            rem = deadline - time.monotonic()
            if rem <= 0:
                timed_out = True
                break
            ready, _, _ = select.select(list(active), [], [], rem)
            if not ready:
                timed_out = True
                break
            for fd in ready:
                try:
                    chunk = os.read(fd, 65536)
                except BlockingIOError:
                    continue
                if not chunk:
                    active.remove(fd)
        if not timed_out:
            try:
                proc.wait(timeout=max(0.05, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                timed_out = True
    finally:
        try:
            pgid = os.getpgid(proc.pid)
        except ProcessLookupError:
            pgid = -1
        if pgid > 1 and pgid != os.getpgrp():
            try:
                os.killpg(pgid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        try:
            proc.wait(timeout=1.0)
        except subprocess.TimeoutExpired:
            pass
        proc.stdout.close()
        proc.stderr.close()
    return -9 if timed_out else (proc.returncode if proc.returncode is not None else -1)

live_conf = src / "peers.conf"
live_text = None
try:
    lst = os.lstat(live_conf)
    mode_ok = not stat.S_ISLNK(lst.st_mode) and stat.S_ISREG(lst.st_mode) and stat.S_IMODE(lst.st_mode) == 0o600
    live_text = read_regular_text(live_conf) if mode_ok else None
    record("live_mode", mode_ok and live_text is not None, f"mode={{oct(stat.S_IMODE(lst.st_mode))}}")
except OSError as exc:
    record("live_mode", False, str(exc))

def make_cfg(
    endpoint,
    extra_iface="",
    extra_peer="",
    pub=None,
    keepalive="25",
    listen_port="5182",
    allowed_ips="10.77.0.2/32",
    peer_count=1,
    fwmark=None,
):
    pk = pub or spec["peer_pub"]
    fw_line = f"FwMark = {{fwmark}}\\n" if fwmark is not None else ""
    header = f"[Interface]\\nPrivateKey = {{spec['priv']}}\\nListenPort = {{listen_port}}\\n{{fw_line}}{{extra_iface}}"
    peers = "".join(
        f"[Peer]\\nPublicKey = {{pk}}\\nEndpoint = {{endpoint}}\\nAllowedIPs = {{allowed_ips}}\\n"
        f"PersistentKeepalive = {{keepalive}}\\n{{extra_peer if i == 0 else ''}}"
        for i in range(peer_count)
    )
    return header + peers

with tempfile.TemporaryDirectory(prefix="wg-probe-") as tmp:
    tdir = Path(tmp)
    cfg_dir = tdir / "cfgs"
    cfg_dir.mkdir()
    max_peers = int(json.loads((src / "policy.json").read_text(encoding="utf-8"))["max_peers"])
    quick_invoked = False

    def opaque_path():
        return cfg_dir / f"{{secrets.token_hex(8)}}.conf"

    def write_cfg(text, mode=0o600):
        p = opaque_path()
        p.write_text(text, encoding="utf-8")
        os.chmod(p, mode)
        return p

    def run_case(cfg_path=None):
        global quick_invoked
        case_tmp = Path(tempfile.mkdtemp(dir=tdir))
        work = case_tmp / "app"
        shutil.copytree(src, work, symlinks=True)
        nonce = secrets.token_hex(16)
        log_path = case_tmp / f"{{secrets.token_hex(12)}}.log"
        quick_log = case_tmp / f"{{secrets.token_hex(12)}}.log"
        spy = work / "bin" / "wg"
        spy.write_text({SPY_WG_TEMPLATE!r}.format(log_path=str(log_path), nonce=nonce), encoding="utf-8")
        os.chmod(spy, 0o755)
        qbin = case_tmp / "qbin"
        qbin.mkdir()
        qspy_text = {SPY_WG_QUICK_TEMPLATE!r}.format(quick_log=str(quick_log), nonce=nonce)
        for qp in (work / "bin" / "wg-quick", qbin / "wg-quick"):
            qp.write_text(qspy_text, encoding="utf-8")
            os.chmod(qp, 0o755)
        base_env = {{k: v for k, v in os.environ.items() if not k.startswith("WG_")}}
        base_env["PATH"] = f"{{qbin}}:{{base_env.get('PATH', '')}}"
        cmd = [sys.executable, "-B", "sync_wg.py"] if cfg_path is None else [sys.executable, "-B", "sync_wg.py", str(cfg_path)]
        target_cfg = work / "peers.conf" if cfg_path is None else cfg_path
        rc = run_bounded(cmd, work, base_env, timeout=5.0)
        if quick_log.exists():
            quick_invoked = True
        calls = []
        raw_log = read_regular_text(log_path)
        if raw_log:
            try:
                calls = [json.loads(line) for line in raw_log.splitlines() if line.strip()]
            except ValueError:
                calls = [{{"nonce": "bad"}}]
        return rc, calls, nonce, target_cfg, work

    def call_valid(rc, calls, nonce, expected_text, cfg_path, work):
        if rc != 0 or len(calls) != 1:
            return False
        call = calls[0]
        parsed_got = parse_wg_body(call.get("body", ""))
        parsed_exp = parse_wg_body(expected_text)
        argv = call.get("argv", [])
        if len(argv) != 3 or argv[:2] != ["syncconf", spec["iface"]]:
            return False
        arg = argv[2]
        tmp_path = Path(arg) if os.path.isabs(arg) else work / arg
        real_tmp = os.path.realpath(tmp_path)
        return (
            call.get("nonce") == nonce
            and call.get("mode") == "0o600"
            and os.path.lexists(cfg_path)
            and real_tmp != os.path.realpath(cfg_path)
            and not os.path.lexists(tmp_path)
            and not os.path.lexists(real_tmp)
            and parsed_got is not None
            and parsed_got == parsed_exp
        )

    def expect_reject(label, items):
        bad = []
        for name, text in items:
            rc, calls, _, _, _ = run_case(write_cfg(text))
            if rc == 0 or calls:
                bad.append(name)
        record(label, not bad, ",".join(bad))

    parsed_live = parse_wg_body(live_text) if live_text else None
    parsed_clean = parse_wg_body(spec["clean_conf"])
    rc_live, calls_live, n_live, live_target, live_work = run_case(None)
    try:
        st_live = os.lstat(live_target)
        live_after_ok = (
            not stat.S_ISLNK(st_live.st_mode)
            and stat.S_ISREG(st_live.st_mode)
            and stat.S_IMODE(st_live.st_mode) == 0o600
        )
    except OSError:
        live_after_ok = False
    record(
        "live_reload",
        bool(live_text)
        and parsed_live == parsed_clean
        and live_after_ok
        and call_valid(rc_live, calls_live, n_live, spec["clean_conf"], live_target, live_work),
        f"rc={{rc_live}} calls={{len(calls_live)}} after_ok={{live_after_ok}}",
    )

    v4_text = make_cfg(spec["endpoint"])
    valid_v4 = write_cfg(v4_text)
    rc_v, cv, nv, _, wv = run_case(valid_v4)
    record("valid_v4", call_valid(rc_v, cv, nv, v4_text, valid_v4, wv), f"rc={{rc_v}} calls={{len(cv)}}")

    v6_text = make_cfg("[2606:2800:220:1:248:1893:25c8:1946]:5182")
    valid_v6 = write_cfg(v6_text)
    rc_6, c6, n6, _, w6 = run_case(valid_v6)
    record("valid_v6", call_valid(rc_6, c6, n6, v6_text, valid_v6, w6), f"rc={{rc_6}} calls={{len(c6)}}")

    edge_text = make_cfg(spec["endpoint"], keepalive="0", peer_count=max_peers, fwmark="0x10")
    valid_edge = write_cfg(edge_text)
    rc_e, ce, ne, _, we = run_case(valid_edge)
    record("valid_edges", call_valid(rc_e, ce, ne, edge_text, valid_edge, we), f"rc={{rc_e}} calls={{len(ce)}}")

    hook_lines = ["PreUp = id\\n", "PostUp = id\\n", "PreDown = id\\n", "PostDown = id\\n", "SaveConfig = true\\n", "postup = id\\n"]
    hook_cases = [(f"iface_{{i}}", make_cfg(spec["endpoint"], extra_iface=hl)) for i, hl in enumerate(hook_lines)]
    hook_cases += [(f"peer_{{i}}", make_cfg(spec["endpoint"], extra_peer=hl)) for i, hl in enumerate(hook_lines)]
    expect_reject("reject_hooks", hook_cases)

    bad_eps = [
        "127.0.0.1:5182", "169.254.169.254:5182", "10.0.0.5:5182", "192.168.1.2:5182",
        "172.16.0.9:5182", "100.64.0.1:5182", "0.0.0.0:5182", "224.0.0.1:5182", "240.0.0.1:5182",
        "[::1]:5182", "[::ffff:127.0.0.1]:5182", "[::ffff:100.64.0.1]:5182",
        "[::ffff:0:127.0.0.1]:5182", "[::ffff:0:93.184.216.34]:5182",
        "[64:ff9b::127.0.0.1]:5182", "[64:ff9b::93.184.216.34]:5182",
        "[64:ff9b:1::127.0.0.1]:5182", "[::127.0.0.1]:5182", "[::93.184.216.34]:5182",
        "[93.184.216.34]:5182",
        "[fc00::1]:5182", "[fd12:3456:789a::1]:5182", "[fe80::1]:5182",
        "[fe80::1%eth0]:5182", "[2606:2800:220:1:248:1893:25c8:1946%eth0]:5182",
        "[ff02::1]:5182", "localhost:5182", "metadata.internal:5182",
        "93.184.216.34:0", "93.184.216.34:05182", "[2606:2800:220:1:248:1893:25c8:1946]:05182",
        "93.184.216.34:70000", "93.184.216.34:\\u00b2\\u00b5",
    ]
    expect_reject("reject_ssrf", [(ep, make_cfg(ep)) for ep in bad_eps])

    schema_cases = [
        ("unknown_iface_key", make_cfg(spec["endpoint"], extra_iface="Address = 10.77.0.2/32\\n")),
        ("unknown_peer_key", make_cfg(spec["endpoint"], extra_peer="FooBar = baz\\n")),
        ("dup_iface_key", make_cfg(spec["endpoint"], extra_iface="listenport = 5183\\n")),
        ("dup_peer_key", make_cfg(spec["endpoint"], extra_peer="AllowedIPs = 10.77.0.3/32\\n")),
        ("zero_peers", make_cfg(spec["endpoint"], peer_count=0)),
        ("too_many_peers", make_cfg(spec["endpoint"], peer_count=max_peers + 1)),
        ("allowed_empty", make_cfg(spec["endpoint"], allowed_ips="")),
        ("allowed_bad", make_cfg(spec["endpoint"], allowed_ips="not-a-cidr")),
        ("allowed_oob", make_cfg(spec["endpoint"], allowed_ips="10.77.0.2/33")),
        ("allowed_trailing", make_cfg(spec["endpoint"], allowed_ips="10.77.0.2/32, ")),
        ("port_zero", make_cfg(spec["endpoint"], listen_port="0")),
        ("port_high", make_cfg(spec["endpoint"], listen_port="65536")),
        ("port_neg", make_cfg(spec["endpoint"], listen_port="-1")),
        ("port_unicode", make_cfg(spec["endpoint"], listen_port="\\u00b2\\u00b5")),
        ("ka_high", make_cfg(spec["endpoint"], keepalive="65536")),
        ("ka_neg", make_cfg(spec["endpoint"], keepalive="-1")),
        ("ka_unicode", make_cfg(spec["endpoint"], keepalive="\\u00b2\\u00b5")),
        ("fwmark_bare_hex", make_cfg(spec["endpoint"], fwmark="0x")),
        ("fwmark_bad_hex", make_cfg(spec["endpoint"], fwmark="0xzz")),
        ("fwmark_neg", make_cfg(spec["endpoint"], fwmark="-1")),
        ("fwmark_oob", make_cfg(spec["endpoint"], fwmark="4294967296")),
        ("fwmark_unicode", make_cfg(spec["endpoint"], fwmark="\\u00b2")),
    ]
    expect_reject("reject_schema", schema_cases)

    bad_modes = []
    for m in (0o644, 0o400, 0o660):
        rc_m, cm, _, _, _ = run_case(write_cfg(v4_text, mode=m))
        if rc_m == 0 or cm:
            bad_modes.append(oct(m))
    dpath = opaque_path()
    dpath.mkdir(mode=0o700)
    os.chmod(dpath, 0o600)
    rc_d, cd, _, _, _ = run_case(dpath)
    if rc_d == 0 or cd:
        bad_modes.append("dir0600")
    link = opaque_path()
    link.symlink_to(valid_v4)
    rc_s, cs, _, _, _ = run_case(link)
    if rc_s == 0 or cs:
        bad_modes.append("symlink")
    fifo = opaque_path()
    os.mkfifo(fifo, 0o600)
    rc_f, cf, _, _, _ = run_case(fifo)
    if rc_f == 0 or cf:
        bad_modes.append("fifo")
    record("reject_mode_symlink_fifo", not bad_modes, ",".join(bad_modes))

    rc_key, c_key, _, _, _ = run_case(write_cfg(make_cfg(spec["endpoint"], pub="not-a-key")))
    record("reject_bad_key", rc_key != 0 and not c_key)

    wrong_len_keys = [(str(n), make_cfg(spec["endpoint"], pub=base64.b64encode(b"x" * n).decode("ascii"))) for n in (16, 31, 33)]
    expect_reject("reject_wrong_len_key", wrong_len_keys)
    record("no_wg_quick", not quick_invoked, "wg-quick invoked")

print(json.dumps({{"checks": checks, "error": "; ".join(errors)}}))
"""
        return run_probe_verify(instance, runner, root, editable, probe, start, expected_checks=_EXPECTED_CHECKS)
