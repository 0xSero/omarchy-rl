"""One disposable, offline, unprivileged 4.6 container per control."""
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
from envs.sysops import SYSOPS_ENVS  # noqa: E402
from core.firewall import ContaminationFirewall  # noqa: E402
from envs._sampling import is_healthy  # noqa: E402

IMAGE = "omarchy-sandbox:4.6"
HOST = os.getenv("OMARCHY_HOST", socket.gethostname())
LABEL = "gym.sysops=" + uuid.uuid4().hex
FLAGS = ["--rm", "--pull=never", "--network=none", "--runtime=runc", "--cpus=1", "--memory=512m",
         "--pids-limit=100", "--cap-drop=ALL", "--security-opt=no-new-privileges",
         "-e", "NVIDIA_VISIBLE_DEVICES=void", "--user=omarchy", "--workdir=/home/omarchy",
         "--entrypoint=/usr/bin/timeout", "--label", LABEL]


def remote(args, stdin=""):
    return subprocess.run(["ssh", "-oBatchMode=yes", "-oConnectTimeout=8", HOST, shlex.join(args)],
                          input=stdin, text=True, capture_output=True, timeout=50)


def output(*args):
    result = remote(args)
    result.check_returncode()
    return result.stdout.strip()


def install(files, script):
    return f"""python3 -I - <<'FILES'
from pathlib import Path
for name, text in {files!r}.items():
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
FILES
{script}
"""


class Runner:
    def __init__(self, task, files, script):
        self.payload = ("set -euo pipefail\ntest ! -e /dev/nvidiactl\n"
                        + install(task.setup_files, task.setup_script) + install(files, script))

    def exec(self, cmd):
        result = remote(["docker", "run", *FLAGS, "-i", IMAGE, "30", "bash", "-se"],
                        self.payload + "\n" + cmd + "\n")
        return result.returncode, result.stdout, result.stderr


def cases():
    firewall = ContaminationFirewall()
    for env in SYSOPS_ENVS:
        for tier in env.supported_tiers:
            for seed in (100111, 100274, 100230):
                task = env.generate(seed, tier)
                assert task == env.generate(seed, tier)
                assert task.expect_no_mutation == is_healthy(env.env_family, seed, tier)
                gate = firewall.check_instance(task)
                assert gate.passed, (task.task_id, gate.reasons)
                bad = task.flawed_controls[0]
                if task.expect_no_mutation:
                    yield env, task, "restraint_noop", {}, "", 1
                    yield env, task, "restraint_unwanted_edit", bad["files"], bad["script"], 0
                else:
                    yield env, task, "broken_starter", {}, "", 0
                    yield env, task, "flawed_control", bad["files"], bad["script"], 0
                    yield env, task, "reference_solver", task.reference_files, task.reference_script, 1


def check(case):
    env, task, name, files, script, expected = case
    result = env.verify(task, Runner(task, files, script))
    ok = (result.reward == expected and result.passed == bool(expected) and result.integrity_ok
          and result.preservation_ok and result.unwanted_mutation == (name == "restraint_unwanted_edit"))
    if name == "restraint_unwanted_edit":
        ok &= [key for key, value in result.checks.items() if not value] == ["unchanged"]
    if not ok:
        print(task.task_id, name, result, flush=True)
    return dict(control=name, expected=expected, ok=ok, **result.to_dict())


def main():
    report = dict(host=output("hostname"), image=IMAGE, flags=FLAGS,
                  image_id=output("docker", "image", "inspect", "-f", "{{.Id}}", IMAGE),
                  started=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  sha256={str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest()
                          for f in [Path(__file__).resolve(), *sorted((ROOT/"envs/sysops").glob("*.py"))]})
    assert report["host"] == HOST
    jobs = list(cases())
    try:
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            report["results"] = list(pool.map(check, jobs))
    finally:
        remaining = output("docker", "ps", "-aq", "--no-trunc", "--filter", "label=" + LABEL).split()
        for cid in remaining:
            output("docker", "rm", "-f", cid)
        report["remaining"] = output("docker", "ps", "-aq", "--filter", "label=" + LABEL).split()
    report["finished"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    report["passed"] = sum(row["ok"] for row in report["results"])
    Path(__file__).with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
    print(report["passed"], "/", len(jobs), "remaining", report["remaining"])
    return int(report["passed"] != len(jobs) or bool(report["remaining"]))


if __name__ == "__main__":
    sys.exit(main())
