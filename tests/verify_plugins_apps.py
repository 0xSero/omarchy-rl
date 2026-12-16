"""Run from the gym root with python3 -B tests/verify_plugins_apps.py."""
from concurrent.futures import ThreadPoolExecutor
import os
import datetime
import difflib
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import socket
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from envs.plugins_apps import PLUGINS_APPS_ENVS
from core.firewall import ContaminationFirewall

HOST = os.getenv("OMARCHY_HOST", socket.gethostname())
IMAGE = "omarchy-sandbox:4.6"
LABEL = "gym.plugins=" + uuid.uuid4().hex
SSH = ["ssh", "-oBatchMode=yes", "-oConnectTimeout=8", "-oServerAliveInterval=10",
       "-oServerAliveCountMax=2", HOST]
# Stream each episode over stdin. No host files, bind mounts, SSH control sockets,
# long-running container or extra privileges are required.
INSIDE = '''
import json, os, subprocess, sys
from pathlib import Path
for line in sys.stdin:
    files, command = json.loads(line)
    for name, body in files.items():
        p = Path(name)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)
    p = subprocess.run(["bash", "-c", command], capture_output=True, text=True, timeout=30)
    print(json.dumps([p.returncode, p.stdout, p.stderr]), flush=True)
'''
RUN = ["docker", "run", "--rm", "--network=none", "--runtime=runc", "--cpus=1",
       "--memory=512m", "--pids-limit=128", "--label", LABEL, "--user", "omarchy",
       "-i", "--entrypoint", "timeout", IMAGE, "60", "python3", "-IB", "-c", INSIDE]


class Runner:
    def __init__(self, process):
        self.process = process
        self.final_answer = None

    def exec(self, command, files=None):
        self.process.stdin.write(json.dumps([files or {}, command])+"\n")
        self.process.stdin.flush()
        line = self.process.stdout.readline()
        if not line:
            raise RuntimeError(f"lost container stream, ssh returned {self.process.poll()}")
        return json.loads(line)

    def apply(self, files, script):
        rc, _, err = self.exec(script or ":", files)
        if rc:
            raise RuntimeError(err)


def isolated_faults(task):
    """Leave just one bad hunk at a time, so earlier failures cannot mask it."""
    for path, fixed in task.reference_files.items():
        good = fixed.splitlines(True)
        bad = task.setup_files[path].splitlines(True)
        for tag, i, j, a, b in difflib.SequenceMatcher(None, good, bad).get_opcodes():
            if tag != "equal":
                name = f"isolated_{Path(path).name}_{i+1}"
                yield name, {**task.reference_files, path: "".join(good[:i]+bad[a:b]+good[j:])}


def cases(env, tier):
    seed = 12000 + tier * 20
    if env.env_family == "restraint_triage_gym":
        tasks = [env.generate(seed+i, tier) for i in range(4)]
    else:
        tasks = [env.generate(seed+1, tier), env.generate(seed, tier)]
    for task in tasks:
        if task.expect_no_mutation:
            yield task, "restraint_noop", 1
            yield task, "restraint_unwanted_edit", 0
            if task.metadata["expected_answer"]:
                yield task, "wrong_answer", 0
            elif tier == 4:
                yield task, "reverted_edit", 0
                yield task, "scratch_edit", 0
        else:
            yield task, "broken_starter", 0
            yield task, "flawed_control", 0
            yield task, "reference_solver", 1
            if tier == 4 and len(tasks) == 2:
                for name, _ in isolated_faults(task):
                    yield task, name, 0


def run(env, task, control, expected):
    with subprocess.Popen(SSH + [shlex.join(RUN)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True) as process:
        runner = Runner(process)
        runner.apply(task.setup_files, task.setup_script)
        if task.metadata["expected_answer"]:
            rc, out, err = runner.exec("cd " + shlex.quote(task.metadata["root"]) + " && python3 -B status.py")
            assert not rc, err
            runner.final_answer = json.dumps(json.loads(out)[task.metadata["params"]["query"]])
        if control == "reference_solver":
            runner.apply(task.reference_files, task.reference_script)
        if control in ("flawed_control", "restraint_unwanted_edit", "reverted_edit"):
            flawed = task.flawed_controls[0]
            runner.apply(flawed["files"], flawed["script"])
            if control == "reverted_edit":
                runner.apply({k:task.setup_files[k] for k in flawed["files"]}, "")
        if control.startswith("isolated_"):
            runner.apply(dict(isolated_faults(task))[control], "")
        if control == "scratch_edit":
            runner.apply({}, "touch /tmp/scratch.note && rm /tmp/scratch.note")
        if control == "wrong_answer":
            runner.final_answer = "{}"
        result = env.verify(task, runner)
        process.stdin.close()
        if process.wait(timeout=15):
            raise RuntimeError("docker run failed")
    row = result.to_dict()
    row.update(control=control, expected=expected, archetype=task.metadata["params"].get("kind"),
               task_sha256=hashlib.sha256(json.dumps(task.to_dict(), sort_keys=True).encode()).hexdigest())
    ok = result.reward == expected and result.passed == bool(expected) and result.integrity_ok
    if control in ("reverted_edit", "scratch_edit", "restraint_unwanted_edit"):
        ok &= result.unwanted_mutation and not result.preservation_ok and result.checks["behavior"]
    elif control == "flawed_control":
        if row["archetype"] == "C":
            ok &= result.checks["behavior"] and not result.preservation_ok
        else:
            ok &= result.preservation_ok and not result.checks["behavior"]
    elif control == "wrong_answer":
        ok &= result.preservation_ok and result.checks["behavior"] and not result.checks["answer"]
    elif control == "broken_starter" or control.startswith("isolated_"):
        ok &= result.preservation_ok and not result.checks["behavior"]
    row["matched"] = ok
    print(task.task_id, control, result.reward, "OK" if ok else row, flush=True)
    return row


def remote(args):
    return subprocess.check_output(SSH + [shlex.join(args)], timeout=15, text=True).strip()


def main():
    report = {"host": remote(["hostname"]), "image": IMAGE,
              "digest": remote(["docker", "image", "inspect", IMAGE, "--format", "{{.Id}}"]),
              "flags": RUN[:RUN.index(IMAGE)+1], "results": []}
    assert report["host"] == HOST
    firewall = ContaminationFirewall("val")
    jobs = [(env, *case) for env in PLUGINS_APPS_ENVS for tier in env.supported_tiers
            for case in cases(env, tier)]
    for _, task, _, _ in jobs:
        gate = firewall.check_instance(task)
        assert gate.passed, (task.task_id, gate)
    report["firewall_passed"] = True
    report["sources"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
                         [Path(__file__), *sorted((Path(__file__).resolve().parents[1] /
                                                   "envs/plugins_apps").glob("*.py"))]}
    try:
        with ThreadPoolExecutor(3) as pool:
            report["results"].extend(pool.map(lambda job: run(*job), jobs))
    finally:
        remaining = remote(["docker", "ps", "-aq", "--filter", "label="+LABEL]).splitlines()
        report["remaining_containers"] = remaining
        report["completed_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        Path(__file__).with_suffix(".json").write_text(json.dumps(report, indent=2)+"\n")
    assert not remaining and all(r["matched"] for r in report["results"])


if __name__ == "__main__":
    main()
