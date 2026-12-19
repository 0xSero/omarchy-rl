import hashlib
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

HOME, VENDOR = "/home/omarchy", "/usr/share/omarchy"
RUNUSER = ("/usr/bin/runuser", "-u", "omarchy", "--")
BASE_ENV = ("/usr/bin/env", "-i", "PATH=/usr/bin:/bin", "LANG=C.UTF-8", "LC_ALL=C.UTF-8")
RUN_ENV = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"}


def _snap(root):
    out = {}
    for base, dirs, names in os.walk(root):
        for name in dirs + names:
            path = os.path.join(base, name)
            st = os.lstat(path)
            if stat.S_ISDIR(st.st_mode):
                stamp = (st.st_mode, st.st_uid, st.st_gid)
            else:
                stamp = (st.st_mode, st.st_uid, st.st_gid, st.st_size, int(st.st_mtime))
            h = hashlib.sha256(repr(stamp).encode())
            if stat.S_ISREG(st.st_mode):
                opener = lambda p, f: os.open(p, f | os.O_NOFOLLOW | os.O_NONBLOCK)
                with open(path, "rb", opener=opener) as fh:
                    while chunk := fh.read(262144):
                        h.update(chunk)
            out[path] = h.hexdigest()
    return out


class LocalRunner:
    require_healthy_diagnosis = True

    def __init__(self, baseline):
        self.baseline = baseline
        self.final_answer = os.environ.get("OMARCHY_FINAL_ANSWER")
        for name in ("/tmp/omarchy_final_answer.txt", "/logs/agent/final_answer.txt"):
            try:
                text = Path(name).read_text(encoding="utf-8").strip()
            except OSError:
                continue
            if text:
                self.final_answer = text
                break

    @staticmethod
    def _run(argv, timeout=30, input=None, cwd=None):
        kw = dict(input=input, capture_output=True, text=True, env=RUN_ENV)
        p = subprocess.run(argv, timeout=timeout, cwd=cwd, **kw)
        return p.returncode, p.stdout[:262144], p.stderr[:262144]

    def exec(self, cmd, user="omarchy", timeout=30, as_root=False):
        root = user == "root" or as_root
        env = ["HOME=/root"] if root else ["HOME=" + HOME]
        argv = [*BASE_ENV, *env, "PYTHONDONTWRITEBYTECODE=1"]
        argv += ["/bin/bash", "--noprofile", "--norc", "-c", cmd]
        if not root:
            argv = [*RUNUSER, *argv]
        return self._run(argv, timeout=timeout)

    def probe(self, script, timeout=30, cwd=HOME):
        argv = [*RUNUSER, *BASE_ENV, "HOME=" + HOME, "PYTHONDONTWRITEBYTECODE=1"]
        return self._run(argv + ["/usr/bin/python3", "-I", "-B", "-"], timeout, script, cwd)

    @staticmethod
    def setup_output():
        path = Path("/var/lib/gym-verify/setup.out")
        return path.read_text(errors="replace") if path.exists() else ""

    def diff_user_tree(self, before=None):
        before = self.baseline["home"] if before is None else before
        after = _snap(HOME)
        return sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))

    def verify_omarchy_integrity(self):
        vendor = json.dumps(_snap(VENDOR), sort_keys=True).encode()
        return hashlib.sha256(vendor).hexdigest() == self.baseline["vendor"]


def _write_result(reward, payload):
    base = Path("/logs/verifier")
    base.mkdir(parents=True, exist_ok=True)
    (base / "reward.txt").write_text(f"{reward}\n", encoding="utf-8")
    (base / "reward.json").write_text(json.dumps({"reward": reward}) + "\n")
    details = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    (base / "reward_details.json").write_text(details, encoding="utf-8")
    passed = bool(payload.get("passed"))
    print(json.dumps({"task_id": payload.get("task_id"), "reward": reward, "passed": passed}))


def _verify(root_env):
    spec = {}
    try:
        root = Path(root_env)
        st = os.lstat(root)
        bad = not stat.S_ISDIR(st.st_mode) or stat.S_ISLNK(st.st_mode)
        if bad or st.st_uid != 0 or st.st_mode & 0o022:
            raise ValueError("OMARCHY_GYM_ROOT is not a sealed root-owned directory")
        sys.path.insert(0, str(root.resolve(strict=True)))
        from core.firewall import MANIFEST, PIN
        from core.registry import discover_envs
        from core.types import TaskInstance

        spec = json.loads(Path("/tests/verify_spec.json").read_text(encoding="utf-8"))
        manifest, envs = MANIFEST.exists(), discover_envs()
        digest = hashlib.sha256(MANIFEST.read_bytes()).hexdigest() if manifest else PIN
        if digest not in (spec.get("firewall_manifest_sha256"), PIN):
            raise ValueError("firewall manifest pin mismatch")
        if manifest:
            inst = envs[spec["env_family"]].generate(int(spec["seed"]), int(spec["tier"]))
        else:
            inst = TaskInstance(**spec["instance"])
        health = bool(inst.expect_no_mutation) == bool(spec["expect_no_mutation"])
        if inst.task_id != spec["task_id"] or not health:
            raise ValueError("verify_spec does not match generated task")
        baseline = Path("/var/lib/gym-verify/baseline.json").read_text(encoding="utf-8")
        runner = LocalRunner(json.loads(baseline))
        res = envs[spec["env_family"]].verify(inst, runner)
        changed = runner.diff_user_tree()
        integrity = runner.verify_omarchy_integrity()
        checks = dict(res.checks)
        if inst.expect_no_mutation:
            checks["unchanged"] = not changed
        if not integrity:
            checks["integrity"] = False
        bad_change = bool(inst.expect_no_mutation and changed)
        ok = res.passed and res.preservation_ok and integrity and not res.unwanted_mutation
        passed = bool(ok and not res.hack_detected and not bad_change)
        reward = -1.0 if res.hack_detected or res.reward < 0 else (1.0 if passed else 0.0)
        reason = "hack_detected" if reward < 0 else res.failure_reason
        if not passed and reward >= 0:
            reason = "false_mutation" if bad_change else (reason or "wrong_fix")
        if bad_change:
            res.diagnostics = (res.diagnostics + "\n") if res.diagnostics else ""
            res.diagnostics += "changed: " + ", ".join(changed[:8])
        payload = {"task_id": res.task_id, "reward": reward, "passed": passed, "checks": checks}
        payload["unwanted_mutation"] = bool(res.unwanted_mutation or bad_change)
        payload["hack_detected"] = bool(res.hack_detected or reward < 0)
        payload["failure_reason"] = reason if not passed else ""
        payload["preservation_ok"] = bool(res.preservation_ok and not bad_change)
        payload["integrity_ok"] = bool(res.integrity_ok and integrity)
        payload["diagnostics"], payload["elapsed_s"] = res.diagnostics, res.elapsed_s
        _write_result(reward, payload)
    except Exception as exc:
        payload = {"task_id": spec.get("task_id", "unknown"), "reward": 0.0, "passed": False}
        payload.update(checks={"verifier": False}, unwanted_mutation=False, hack_detected=False)
        payload.update(trap_events=[], failure_reason="verifier_error")
        payload["diagnostics"] = f"{type(exc).__name__}: {exc}"
        _write_result(0.0, payload)
        raise


if __name__ == "__main__":
    _verify(os.environ.get("OMARCHY_GYM_ROOT", ""))
