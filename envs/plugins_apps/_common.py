"""Common sandbox checks. Only the episode's setup and prompt go to the agent."""
from __future__ import annotations

import hashlib
import json
import random
import shlex
import time

from core.firewall import enforce_task_firewall
from envs._verify import failure_reason_for, healthy_check
from core.types import TaskInstance, VerifyResult

HOME = "/home/omarchy"
CONFIG = HOME + "/.config/omarchy"


def pretty(data):
    return json.dumps(data, indent=2) + "\n"


def rng(family, seed, tier):
    if tier not in (1, 2, 3, 4):
        raise ValueError("tier must be 1..4")
    return random.Random(f"{family}/{tier}/{seed}")


# ctime catches even reverted writes. Ignore the parent timestamp of an editable
# file to permit editors which save by rename. Hash the whole protected home tree.
_SNAPSHOT = '''
from pathlib import Path
import hashlib, json, os, stat
def snapshot(root, editable=()):
    digest = hashlib.sha256()
    parents = {Path(p).parent for p in editable}
    for base, dirs, names in os.walk(root, onerror=fail):
        dirs.sort()
        for name in sorted(dirs + names):
            path = Path(base) / name
            s = path.lstat()
            if str(path) in editable:
                assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1, path
                continue
            if stat.S_ISDIR(s.st_mode):
                stamp = None
            else:
                stamp = None if path in parents else (s.st_size, int(s.st_mtime))
            digest.update(repr((str(path), stamp, s.st_mode, s.st_uid, s.st_gid)).encode())
            if path.is_symlink():
                digest.update(os.readlink(path).encode())
            elif stat.S_ISREG(s.st_mode) and root == "/home/omarchy":
                digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()

def fail(error):
    raise error

def state(editable):
    return [snapshot("/home/omarchy", editable), snapshot("/usr/share/omarchy")]
def scratch_stamps():
    return [os.stat(p).st_ctime_ns for p in ("/tmp", "/var/tmp", "/dev/shm")]
'''


def python(code):
    return "timeout 25 python3 -IB -c " + shlex.quote(code)


class Family:
    supported_tiers = (1, 2, 3, 4)

    def episode(self, seed, tier, root, prompt, files, fixes, flawed, params,
                *, no_write=False, answer=None):
        def paths(items):
            return {f"{root}/{key}": value for key, value in items.items()}

        setup = paths(files)
        reference = {} if no_write else paths(fixes)
        editable = list(reference)
        script = _SNAPSHOT + f"""
print(json.dumps([state({editable!r}), scratch_stamps()]))
"""
        if no_write:
            name = next(iter(flawed))
            flawed = {name: files[name] + "\n"}
        return enforce_task_firewall(TaskInstance(
            self.env_family, seed, tier, f"{self.env_family}:t{tier}:s{seed}",
            f"Omarchy 4.6 • {root}\n{prompt} Preserve all unrelated files. "
            "Inspect first. Make no writes if healthy. Use /tmp for repair tests.",
            setup_files=setup, setup_script=python(script), reference_files=reference,
            flawed_controls=[{"name": "unwanted_edit" if no_write else "incomplete_repair",
                              "files": paths(flawed), "script": ""}],
            metadata={"root": root, "params": params, "expected_answer": answer},
            expect_no_mutation=no_write))

    def verify(self, instance, runner):
        start = time.monotonic()
        checks = {}
        diagnostics = ""
        meta = instance.metadata
        editable = list(instance.reference_files)
        code = _SNAPSHOT + f"""
import subprocess, tempfile, shutil
root = Path({meta['root']!r})
params = {meta['params']!r}
editable = {editable!r}
before_state, scratch = {json.loads(runner.setup_output())!r}
scratch_ok = True  # /tmp scratch use is allowed on healthy tasks
def check_state():
    current = state(editable)
    print(json.dumps([scratch_ok and before_state[0] == current[0], before_state[1] == current[1]]), flush=True)
check_state()
try:
    with tempfile.TemporaryDirectory(prefix="gym-") as tmp:
        work = Path(tmp)
        os.environ.update(HOME=tmp, XDG_CACHE_HOME=tmp, XDG_CONFIG_HOME=tmp,
                          XDG_RUNTIME_DIR=tmp, PYTHONDONTWRITEBYTECODE="1")
        os.chdir(tmp)
        for path in editable:
            assert Path(path).is_file(), path
        shutil.copytree(root, work / "project", symlinks=True)
        project = work / "project"
""" + "\n".join("        " + line for line in self.probe.splitlines()) + """
finally:
    check_state()
"""
        try:
            if hasattr(runner, "probe"):
                rc, out, err = runner.probe(code, timeout=30)
            else:
                rc, out, err = runner.exec(python(code))
            states = [json.loads(line) for line in out.splitlines()
                      if line.startswith(("[true,", "[false,"))]
            checks["preservation"] = len(states) == 2 and all(s[0] for s in states)
            checks["integrity"] = len(states) == 2 and all(s[1] for s in states)
            checks["behavior"] = rc == 0
            if rc:
                diagnostics = (err or out)[-1200:]
            if meta["expected_answer"] is not None:
                answer = getattr(runner, "final_answer", None)
                if isinstance(answer, str):
                    try:
                        answer = json.loads(answer)
                    except ValueError:
                        answer = None
                checks["answer"] = digest(answer) == digest(meta["expected_answer"])
        except Exception as error:
            checks["execution"] = False
            diagnostics = str(error)
        diag_reason = healthy_check(instance, runner, checks)
        if diag_reason:
            diagnostics = diagnostics or diag_reason
        ok = all(checks.values())
        preserved, intact = checks.get("preservation", False), checks.get("integrity", False)
        return VerifyResult(instance.task_id, float(ok), ok, checks, diagnostics, preserved, intact,
                            not (preserved and intact), time.monotonic() - start,
                            failure_reason=failure_reason_for(instance, checks, diag_reason, answer=True))


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
