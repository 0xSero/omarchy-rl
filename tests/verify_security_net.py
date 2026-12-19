"""Run from the gym checkout. Each verifier call gets a disposable CPU-only guest."""
import os
import concurrent.futures
import datetime
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import socket
import sys
import uuid

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.firewall import ContaminationFirewall  # noqa: E402
from core.registry import discover_envs  # noqa: E402
from envs._sampling import is_healthy  # noqa: E402

HOST = os.getenv("OMARCHY_HOST", socket.gethostname())
IMAGE = "omarchy-sandbox:4.6"
LABEL = "gym.security_net=" + uuid.uuid4().hex
FLAGS = ["--rm", "--network=none", "--pull=never", "--runtime=runc", "--cpus=1", "--memory=512m",
         "--pids-limit=100", "--cap-drop=ALL", "--security-opt=no-new-privileges",
         "-e", "NVIDIA_VISIBLE_DEVICES=void", "-e", "HOME=/home/omarchy", "--user=omarchy",
         "--workdir=/home/omarchy", "--entrypoint=/usr/bin/timeout", "--label", LABEL]


def remote(args, stdin=""):
    return subprocess.run(["ssh", "-T", "-oBatchMode=yes", "-oConnectTimeout=8", HOST, shlex.join(args)],
                          input=stdin, capture_output=True, text=True, timeout=55)


def output(*args):
    result = remote(args)
    result.check_returncode()
    return result.stdout.strip()


def install(files, script):
    return f"""python3 -IB - <<'INSTALL'
from pathlib import Path
for name, data in {files!r}.items():
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data)
INSTALL
(
{script or ':'}
) >/dev/null
"""


class Runner:
    def __init__(self, task, files, script):
        self.payload = ("set -euo pipefail\ntest ! -e /dev/nvidiactl\n"
                        "test \"$(pacman -Q omarchy)\" = 'omarchy 4.6.0-1'\n"
                        + install(task.setup_files, task.setup_script) + install(files, script))

    def exec(self, cmd):
        res = remote(["docker", "run", *FLAGS, "-i", IMAGE, "-k", "2", "35", "bash", "-se"],
                     self.payload + cmd + "\n")
        return res.returncode, res.stdout, res.stderr


def cases(envs, report):
    gates = {split: ContaminationFirewall(split) for split in ("train", "val")}
    for env in envs:
        assert env.supported_tiers == (1, 2, 3, 4)
        for tier in env.supported_tiers:
            for split, start in (("train", 100120), ("val", 10170)):
                for seed in range(start, start + 5):
                    task = env.generate(seed, tier)
                    assert task == env.generate(seed, tier)
                    assert task.expect_no_mutation == is_healthy(env.env_family, seed, tier)
                    gate = gates[split].check_instance(task)
                    assert gate.passed, (task.task_id, gate.reasons)
                    report["firewall"][split] += 1
                    report["max_jaccard"] = max(report["max_jaccard"], gate.max_jaccard)
                    bad = task.flawed_controls[0]
                    if (seed == start and split == "train") or seed == start + (1 if split == "train" else 2):
                        if task.expect_no_mutation:
                            yield env, task, "healthy_noop", {}, "", 1
                            yield env, task, "unwanted_edit", bad["files"], bad["script"], 0
                        else:
                            yield env, task, "broken_starter", {}, "", 0
                            yield env, task, "flawed_control", bad["files"], bad["script"], 0
                            yield env, task, "reference_solver", task.reference_files, task.reference_script, 1


def check(case):
    env, task, name, files, script, expected = case
    result = env.verify(task, Runner(task, files, script))
    failed = [k for k, ok in result.checks.items() if not ok]
    ok = (result.reward == expected and result.passed == bool(expected) and result.integrity_ok
          and result.preservation_ok and result.unwanted_mutation == (name == "unwanted_edit")
          and "probe" not in failed and (name != "unwanted_edit" or failed == ["unchanged"]))
    if not ok:
        print(task.task_id, name, result, flush=True)
    return dict(control=name, expected=expected, ok=ok, **result.to_dict())


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def main():
    from envs.security_net import SECURITY_NET_ENVS
    registry = discover_envs()
    names = [e.env_family for e in SECURITY_NET_ENVS]
    assert len(set(names)) == 4 and all(type(registry[e.env_family]) is type(e) for e in SECURITY_NET_ENVS)
    report = dict(started=now(), host=output("hostname"), image=IMAGE, flags=FLAGS, discovered=names,
                  image_id=output("docker", "image", "inspect", "-f", "{{.Id}}", IMAGE),
                  firewall={"train": 0, "val": 0}, max_jaccard=0,
                  sha256={str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest()
                          for f in [Path(__file__).resolve(), *sorted((ROOT/"envs/security_net").glob("*.py"))]})
    assert report["host"] == HOST
    jobs = list(cases([registry[name] for name in names], report))
    print("firewall", report["firewall"], "controls", len(jobs), flush=True)
    try:
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            report["results"] = list(pool.map(check, jobs))
    finally:
        def leftovers():
            return output("docker", "ps", "-aq", "--no-trunc", "--filter", "label=" + LABEL).split()
        for cid in leftovers():
            output("docker", "rm", "-f", cid)
        report["remaining"] = leftovers()
    report["finished"] = now()
    report["passed"] = sum(row["ok"] for row in report["results"])
    Path(__file__).with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
    print(report["passed"], "/", len(jobs), "remaining", report["remaining"])
    return int(report["passed"] != len(jobs) or bool(report["remaining"]) or sum(report["firewall"].values()) != 160)


if __name__ == "__main__":
    sys.exit(main())
