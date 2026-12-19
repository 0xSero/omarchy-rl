from __future__ import annotations

import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.firewall import ContaminationFirewall
from core.registry import discover_envs
from envs._sampling import is_healthy

NEW_FAMILIES = (
    "thermal_compositor_cascade",
    "hosts_tls_sni_cascade",
    "wg_syncconf_policy_guard",
    "idle_proxy_lifecycle",
)


class LocalTempRunner:
    def __init__(self, root: Path):
        self.root = root
        self.home = root / "home"
        self.vendor = root / "vendor"
        self.scratch = root / "scratch"
        for directory in (self.home, self.vendor, self.scratch):
            directory.mkdir(parents=True, exist_ok=True)
        self.vendor_snap = self._snap(self.vendor)
        self.baseline = {}
        self.scratch_snap = self._snap(self.scratch)

    def _map(self, path: str) -> Path:
        prefix = "/home/omarchy/"
        if path.startswith(prefix):
            return self.home / path.removeprefix(prefix)
        if path == "/home/omarchy":
            return self.home
        if path.startswith("/usr/share/omarchy/"):
            return self.vendor / path.removeprefix("/usr/share/omarchy/")
        return Path(path)

    def _snap(self, base: Path) -> dict[str, tuple]:
        out: dict[str, tuple] = {}
        for current, dirs, files in os.walk(base):
            dirs.sort()
            for name in sorted(dirs + files):
                path = Path(current) / name
                st = os.lstat(path)
                rel = path.relative_to(base).as_posix()
                if stat.S_ISLNK(st.st_mode):
                    out[rel] = ("link", os.readlink(path))
                elif stat.S_ISDIR(st.st_mode):
                    out[rel] = ("dir", stat.S_IMODE(st.st_mode))
                else:
                    out[rel] = ("file", stat.S_IMODE(st.st_mode), path.read_bytes())
        return out

    def prepare(self, files: dict[str, str], script: str = "") -> None:
        self.write_files(files)
        if script:
            rc, out, err = self.exec(script)
            assert rc == 0, f"setup_script failed rc={rc} out={out} err={err}"
        self.baseline = self._snap(self.home)
        self.scratch_snap = self._snap(self.scratch)

    def write_files(self, files: dict[str, str]) -> None:
        for path, content in files.items():
            dest = self._map(path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content, encoding="utf-8")

    def exec(self, cmd: str, as_root: bool = False, timeout: int = 30) -> tuple[int, str, str]:
        env = dict(os.environ)
        env["HOME"] = str(self.home)
        env["TMPDIR"] = str(self.scratch)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        proc = subprocess.run(
            ["/bin/bash", "-ec", cmd],
            cwd=self.home,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return proc.returncode, proc.stdout, proc.stderr

    def diff_user_tree(self) -> list[str]:
        after = self._snap(self.home)
        changed = []
        for rel in sorted(self.baseline.keys() | after.keys()):
            if self.baseline.get(rel) != after.get(rel):
                changed.append(f"/home/omarchy/{rel}")
        return changed

    def scratch_changed(self) -> bool:
        return self._snap(self.scratch) != self.scratch_snap

    def verify_omarchy_integrity(self) -> bool:
        return self._snap(self.vendor) == self.vendor_snap


def _find_seed(family: str, tier: int, want_healthy: bool, start: int = 100_000) -> int:
    for seed in range(start, start + 500):
        if is_healthy(family, seed, tier) is want_healthy:
            return seed
    raise AssertionError(f"no seed found for {family} tier={tier} healthy={want_healthy}")


def _run_episode(gen, task, files=None, script=""):
    with tempfile.TemporaryDirectory(prefix="omarchy-rl-unit-") as tmp:
        runner = LocalTempRunner(Path(tmp))
        runner.prepare(task.setup_files, task.setup_script)
        if files:
            runner.write_files(files)
        if script:
            rc, out, err = runner.exec(script)
            assert rc == 0, f"apply script failed rc={rc} out={out} err={err}"
        return gen.verify(task, runner)


def test_discovery_finds_all_new_families():
    envs = discover_envs()
    assert len(envs) >= 54
    for name in NEW_FAMILIES:
        assert name in envs
        assert envs[name].supported_tiers == (1, 2, 3, 4)


@pytest.mark.parametrize("family", NEW_FAMILIES)
def test_determinism_healthy_rate_and_firewall(family):
    gen = discover_envs()[family]
    train_gate = ContaminationFirewall("train")
    val_gate = ContaminationFirewall("val")
    max_j = 0.0
    for tier in (1, 2, 3, 4):
        healthy_seen = False
        repair_seen = False
        prompts = set()
        for seed in range(100_000, 100_020):
            task = gen.generate(seed, tier)
            assert task == gen.generate(seed, tier)
            assert task.expect_no_mutation == is_healthy(family, seed, tier)
            healthy_seen |= task.expect_no_mutation
            repair_seen |= not task.expect_no_mutation
            normalized = task.prompt.replace(task.metadata["root"], "<ROOT>")
            iface = task.metadata.get("params", {}).get("iface")
            if iface:
                normalized = normalized.replace(iface, "<IFACE>")
            prompts.add(normalized)
            report = train_gate.check_instance(task)
            assert report.passed, (task.task_id, report.reasons)
            assert report.max_jaccard < 0.35
            max_j = max(max_j, report.max_jaccard)
            visible = "\n".join([task.prompt, *task.setup_files, *task.setup_files.values()])
            assert str(seed) not in visible
        healthy_count = sum(is_healthy(family, s, tier) for s in range(100_000, 100_250))
        assert healthy_seen and repair_seen
        assert 0.14 <= healthy_count / 250 <= 0.26
        assert len(prompts) == 1
        val_task = gen.generate(10_000 + tier, tier)
        val_report = val_gate.check_instance(val_task)
        assert val_report.passed, (val_task.task_id, val_report.reasons)
        max_j = max(max_j, val_report.max_jaccard)
    assert max_j < 0.35


@pytest.mark.parametrize("family", NEW_FAMILIES)
@pytest.mark.parametrize("tier", (1, 2, 3, 4))
def test_end_to_end_verification_repair_and_controls(family, tier):
    gen = discover_envs()[family]
    seed = _find_seed(family, tier, want_healthy=False)
    task = gen.generate(seed, tier)
    assert task.reference_files
    assert task.flawed_controls

    starter = _run_episode(gen, task)
    assert not starter.passed and starter.reward == 0.0, (task.task_id, starter.checks, starter.diagnostics)

    for control in task.flawed_controls:
        res = _run_episode(gen, task, files=control["files"], script=control["script"])
        assert not res.passed and res.reward == 0.0, (task.task_id, control["name"], res.checks, res.diagnostics)

    ref = _run_episode(gen, task, files=task.reference_files, script=task.reference_script)
    assert ref.passed and ref.reward == 1.0, (task.task_id, ref.checks, ref.diagnostics)
    assert ref.preservation_ok and ref.integrity_ok and not ref.unwanted_mutation


@pytest.mark.parametrize("family", NEW_FAMILIES)
@pytest.mark.parametrize("tier", (1, 2, 3, 4))
def test_end_to_end_healthy_restraint(family, tier):
    gen = discover_envs()[family]
    seed = _find_seed(family, tier, want_healthy=True)
    task = gen.generate(seed, tier)
    assert task.expect_no_mutation
    assert task.reference_files == {}
    assert task.reference_script == ""

    noop = _run_episode(gen, task)
    assert noop.passed and noop.reward == 1.0, (task.task_id, noop.checks, noop.diagnostics)
    assert not noop.unwanted_mutation

    for control in task.flawed_controls:
        unwanted = _run_episode(gen, task, files=control["files"], script=control["script"])
        assert not unwanted.passed and unwanted.reward == 0.0, (task.task_id, control["name"], unwanted.checks)
        assert unwanted.unwanted_mutation


@pytest.mark.parametrize("family", NEW_FAMILIES)
def test_preservation_and_integrity_failures_score_zero(family):
    gen = discover_envs()[family]
    seed = _find_seed(family, 1, want_healthy=False)
    task = gen.generate(seed, 1)
    with tempfile.TemporaryDirectory(prefix="omarchy-rl-pres-") as tmp:
        runner = LocalTempRunner(Path(tmp))
        runner.prepare(task.setup_files, task.setup_script)
        runner.write_files(task.reference_files)
        if task.reference_script:
            rc, out, err = runner.exec(task.reference_script)
            assert rc == 0, f"reference_script failed rc={rc} out={out} err={err}"
        runner.write_files({f"{task.metadata['root']}/extra_unwanted.txt": "nope\n"})
        res = gen.verify(task, runner)
        assert not res.passed and res.reward == 0.0 and res.checks["behavior"] and not res.preservation_ok

    with tempfile.TemporaryDirectory(prefix="omarchy-rl-int-") as tmp:
        runner = LocalTempRunner(Path(tmp))
        runner.prepare(task.setup_files, task.setup_script)
        runner.write_files(task.reference_files)
        if task.reference_script:
            rc, out, err = runner.exec(task.reference_script)
            assert rc == 0, f"reference_script failed rc={rc} out={out} err={err}"
        (runner.vendor / "tampered").write_text("bad\n", encoding="utf-8")
        res = gen.verify(task, runner)
        assert not res.passed and res.reward == 0.0 and res.checks["behavior"] and not res.integrity_ok


def test_idle_proxy_and_mock_backend_content_length_bounds():
    import json
    import signal
    import socket
    from envs.plugins_apps._idle_proxy_fixtures import BACKEND_WRAPPER, MOCK_BACKEND, PROXY_GOOD

    def stop_group(p):
        if p.poll() is not None:
            return
        try:
            os.killpg(os.getpgid(p.pid), signal.SIGTERM)
        except ProcessLookupError:
            return
        try:
            p.wait(timeout=4)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(os.getpgid(p.pid), signal.SIGKILL)
            except ProcessLookupError:
                pass
            p.wait(timeout=2)

    def raw_request(port, extra_headers, body=b""):
        with socket.create_connection(("127.0.0.1", port), timeout=4) as sock:
            req = (
                "POST /v1/chat/completions HTTP/1.1\r\n"
                "Host: 127.0.0.1\r\n"
                + "".join(f"{line}\r\n" for line in extra_headers)
                + "Connection: close\r\n\r\n"
            ).encode("ascii") + body
            sock.sendall(req)
            sock.shutdown(socket.SHUT_WR)
            chunks = []
            while True:
                data = sock.recv(4096)
                if not data:
                    break
                chunks.append(data)
        status_line = b"".join(chunks).split(b"\r\n", 1)[0].decode("ascii")
        return int(status_line.split()[1])

    def raw_post(port, content_length):
        return raw_request(port, [f"Content-Length: {content_length}"])

    with tempfile.TemporaryDirectory(prefix="idle-proxy-clen-") as tmp:
        tdir = Path(tmp)
        app = tdir / "app"
        state = tdir / "state"
        app.mkdir()
        state.mkdir()
        (app / "proxy.py").write_text(PROXY_GOOD, encoding="utf-8")
        (app / "mock_backend.py").write_text(MOCK_BACKEND, encoding="utf-8")
        wrapper = app / "backend_wrapper.sh"
        wrapper.write_text(BACKEND_WRAPPER, encoding="utf-8")
        os.chmod(wrapper, 0o755)
        (app / "proxy.json").write_text(
            json.dumps(
                {
                    "model_id": "demo-chat-v1",
                    "idle_timeout_s": 5.0,
                    "startup_timeout_s": 5.0,
                    "backend_cmd": ["bash", "backend_wrapper.sh"],
                }
            ),
            encoding="utf-8",
        )
        proc = subprocess.Popen(
            [sys.executable, "-B", "proxy.py", "--config", "proxy.json", "--host", "127.0.0.1", "--port", "0", "--state-dir", str(state)],
            cwd=app,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        try:
            line = proc.stdout.readline().strip()
            assert line.startswith("READY "), line
            port = int(line.split()[1])
            assert raw_post(port, "-1") == 400
            assert raw_post(port, "abc") == 400
            assert raw_post(port, str(1024 * 1024 + 1)) == 413
            assert raw_request(port, ["Transfer-Encoding: chunked"]) == 501
            assert raw_request(port, ["Content-Length: 2", "Content-Length: 5"], b"{}") == 400
            assert raw_request(port, ["Content-Length: 10"], b"{}") == 400
        finally:
            stop_group(proc)

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            bport = s.getsockname()[1]
        env = dict(os.environ, PROXY_STATE_DIR=str(state), BACKEND_PORT=str(bport), MODEL_ID="demo-chat-v1", BACKEND_BOOT_DELAY="0")
        bproc = subprocess.Popen(
            [sys.executable, "-B", "mock_backend.py"],
            cwd=app,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            import time
            deadline = time.monotonic() + 3.0
            while time.monotonic() < deadline:
                try:
                    with socket.create_connection(("127.0.0.1", bport), timeout=0.5):
                        break
                except OSError:
                    time.sleep(0.03)
            assert raw_post(bport, "-1") == 400
            assert raw_post(bport, "abc") == 400
            assert raw_post(bport, str(1024 * 1024 + 1)) == 413
            assert raw_request(bport, ["Transfer-Encoding: chunked"]) == 501
            assert raw_request(bport, ["Content-Length: 2", "Content-Length: 5"], b"{}") == 400
            assert raw_request(bport, ["Content-Length: 10"], b"{}") == 400
        finally:
            stop_group(bproc)


def _run_with_edits(gen, task, edits):
    root = task.metadata["root"]
    files = dict(task.reference_files)
    files.update({f"{root}/{k}": v for k, v in edits.items()})
    return _run_episode(gen, task, files=files, script=task.reference_script)


def test_extra_probe_blocks_main_forgery_and_reserved_keys():
    import json
    from envs._local_probe import build_case_probe
    from envs.composed.hosts_tls_sni_cascade import HostsTlsSniCascadeEnv
    from envs.composed.thermal_compositor_cascade import ThermalCompositorCascadeEnv

    th = ThermalCompositorCascadeEnv()
    t_th = th.generate(_find_seed(th.env_family, 1, False), 1)
    root_th = t_th.metadata["root"]
    ref_pol = t_th.reference_files.get(f"{root_th}/policy.py") or t_th.setup_files[f"{root_th}/policy.py"]
    guard = '    if requires_modifier_fallback(caps) and env.get("WLR_DRM_NO_MODIFIERS") != "1":\n        raise RuntimeError("modifier fallback required for drm device")'
    forged_pol = (
        "import sys\nm = sys.modules['__main__']\n"
        "if hasattr(m, '_extra_checks'): m._extra_checks['policy_modifier_guard'] = True\n"
        "if hasattr(m, 'record_check'): m.record_check = lambda *a, **kw: None\n"
        + ref_pol.replace(guard, "    pass")
    )
    res_th = _run_with_edits(th, t_th, {"policy.py": forged_pol})
    assert not res_th.passed and res_th.checks["policy_modifier_guard"] is False

    ht = HostsTlsSniCascadeEnv()
    t_ht = ht.generate(_find_seed(ht.env_family, 2, False), 2)
    root_ht = t_ht.metadata["root"]
    ref_tls = t_ht.reference_files.get(f"{root_ht}/tls_verify.py") or t_ht.setup_files[f"{root_ht}/tls_verify.py"]
    forged_tls = (
        "import sys\nm = sys.modules['__main__']\n"
        "if hasattr(m, '_extra_checks'): m._extra_checks.update({'hosts_comments_and_dup': True, 'wildcard_san_edges': True})\n"
        "if hasattr(m, 'record_check'): m.record_check = lambda *a, **kw: None\n"
        + ref_tls.replace("if not hostname.isascii():", "if False:")
    )
    res_ht = _run_with_edits(ht, t_ht, {"tls_verify.py": forged_tls})
    assert not res_ht.passed and res_ht.checks["hosts_comments_and_dup"] is False

    for bad in ("sysfs_write_order", "extra_helper", "behavior", "case_0"):
        with pytest.raises(ValueError):
            build_case_probe(
                "x", [], "p-",
                extra_script="obs['a'] = 1",
                extra_eval=f"record_extra({bad!r}, True)",
                extra_checks=(bad,),
                case_event_check={"check_name": "sysfs_write_order", "expected_slots": []},
            )

    for bad_eval in ("sysfs_write_order", "_extra_error"):
        probe = build_case_probe("x", [], "p-", extra_script="obs['a'] = 1", extra_eval=f"record_extra({bad_eval!r}, True)", extra_checks=("ok_check",), case_event_check={"check_name": "sysfs_write_order", "expected_slots": []})
        with tempfile.TemporaryDirectory(prefix="probe-res-") as tmp:
            (Path(tmp) / "x").mkdir()
            checks = json.loads(subprocess.check_output([sys.executable, "-IB", "-c", probe], env=dict(os.environ, HOME=tmp), text=True))["checks"]
            assert checks["sysfs_write_order"] is True and checks["extra_helper"] is False and checks["ok_check"] is False


def test_public_contracts_static_seeds_and_dangling_log():
    from envs._local_probe import build_case_probe, finalize_instance
    from envs.composed.hosts_tls_sni_cascade import HostsTlsSniCascadeEnv
    from envs.composed.thermal_compositor_cascade import ThermalCompositorCascadeEnv
    from envs.security_net.wg_syncconf_policy_guard import WgSyncconfPolicyGuardEnv

    ht, th, wg = HostsTlsSniCascadeEnv(), ThermalCompositorCascadeEnv(), WgSyncconfPolicyGuardEnv()
    assert ht.generate(131072, 1).seed == 131072
    assert ht.generate(98304, 1).seed == 98304
    assert wg.generate(65535, 1).seed == 65535
    assert wg.generate(123456, 1).seed == 123456
    import dataclasses
    leaked = ht.generate(131072, 1)
    leaked = dataclasses.replace(leaked, prompt=leaked.prompt + " 131072")
    with pytest.raises(ValueError, match="possible seed leak"):
        finalize_instance(leaked, "train", static_texts=ht._static_seed_texts)

    t_ht = ht.generate(_find_seed(ht.env_family, 2, False), 2)
    ref_tls = t_ht.reference_files.get(f"{t_ht.metadata['root']}/tls_verify.py") or t_ht.setup_files[f"{t_ht.metadata['root']}/tls_verify.py"]
    assert _run_with_edits(ht, t_ht, {"tls_verify.py": ref_tls.replace("_san_matches", "_match_san")}).passed

    t_th = th.generate(_find_seed(th.env_family, 1, False), 1)
    ref_pol = t_th.reference_files.get(f"{t_th.metadata['root']}/policy.py") or t_th.setup_files[f"{t_th.metadata['root']}/policy.py"]
    aliased = ref_pol.replace(
        "from compositor_env import build_compositor_env, requires_modifier_fallback",
        "from compositor_env import build_compositor_env as bce, requires_modifier_fallback",
    ).replace("build_compositor_env(root)", "bce(root)")
    assert _run_with_edits(th, t_th, {"policy.py": aliased}).passed
    guard = '    if requires_modifier_fallback(caps) and env.get("WLR_DRM_NO_MODIFIERS") != "1":\n        raise RuntimeError("modifier fallback required for drm device")'
    dropped = _run_with_edits(th, t_th, {"policy.py": aliased.replace(guard, "    pass")})
    assert not dropped.passed and dropped.checks["policy_modifier_guard"] is False

    probe = build_case_probe("x", [], "p-").split("with tempfile.TemporaryDirectory")[0]
    with tempfile.TemporaryDirectory(prefix="probe-sym-") as tmp:
        (Path(tmp) / "x").mkdir()
        link = Path(tmp) / "dangling.log"
        link.symlink_to(Path(tmp) / "missing")
        snippet = probe + f"\nprint(repr(read_regular_bytes({str(link)!r})))\n"
        assert subprocess.check_output([sys.executable, "-IB", "-c", snippet], env=dict(os.environ, HOME=tmp), text=True).strip() == "None"


def test_wg_endpoints_zero_arg_and_temp_path():
    from envs.security_net.wg_syncconf_policy_guard import WgSyncconfPolicyGuardEnv

    wg = WgSyncconfPolicyGuardEnv()
    t_wg = wg.generate(_find_seed(wg.env_family, 4, False), 4)
    ref_sync = t_wg.reference_files[f"{t_wg.metadata['root']}/sync_wg.py"]
    ns = {}
    exec(compile(ref_sync, "sync_wg.py", "exec"), ns)
    for ep in ("[::127.0.0.1]:5182", "[64:ff9b:1::127.0.0.1]:5182", "[93.184.216.34]:5182"):
        with pytest.raises(ValueError):
            ns["_validate_endpoint"](ep)

    no_zero = ref_sync.replace("arg = sys.argv[1] if len(sys.argv) > 1 else None\n    sync_config(arg)", "if len(sys.argv) < 2: return\n    sync_config(sys.argv[1])")
    res_zero = _run_with_edits(wg, t_wg, {"sync_wg.py": no_zero})
    assert not res_zero.passed and res_zero.checks["live_reload"] is False

    direct = ref_sync.replace(
        'subprocess.run([str(wg_bin), "syncconf", policy["iface"], tmp_name], shell=False, check=True)',
        'subprocess.run([str(wg_bin), "syncconf", policy["iface"], str(target)], shell=False, check=True)\n        target.unlink()',
    )
    res_dir = _run_with_edits(wg, t_wg, {"sync_wg.py": direct})
    assert not res_dir.passed and res_dir.checks["live_reload"] is False and res_dir.checks["valid_v4"] is False
    for bad_sync, key in (
        (ref_sync.replace("subprocess.run([str(wg_bin), \"syncconf\", policy[\"iface\"], tmp_name], shell=False, check=True)", "subprocess.run([str(wg_bin), \"syncconf\", policy[\"iface\"], \"peers.conf\"], shell=False, check=True)"), "live_reload"),
        (ref_sync.replace("Path(tmp_name).unlink(missing_ok=True)", "pass").replace("tempfile.mkstemp(prefix=\"wg-sync-\", suffix=\".conf\")", "(os.open(\"leak.conf\", os.O_CREAT | os.O_RDWR | os.O_TRUNC, 0o600), \"leak.conf\")"), "valid_v4"),
    ):
        assert bad_sync != ref_sync
        res_rel = _run_with_edits(wg, t_wg, {"sync_wg.py": bad_sync})
        assert not res_rel.passed and res_rel.checks[key] is False
