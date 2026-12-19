"""Run python3 -B tests/verify_desktop_dev.py. No remote files or bind mounts."""

import os
import datetime
import hashlib
import json
import shlex
import subprocess
import socket
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.firewall import ContaminationFirewall  # noqa: E402
from core.registry import discover_envs  # noqa: E402
from envs._sampling import is_healthy  # noqa: E402

HOST = os.getenv("OMARCHY_HOST", socket.gethostname())
IMAGE = "omarchy-sandbox:4.6"
LABEL = "gym.desktop_dev=" + uuid.uuid4().hex
FLAGS = [
    "--rm",
    "--network=none",
    "--pull=never",
    "--runtime=runc",
    "--cpus=1",
    "--memory=512m",
    "--pids-limit=100",
    "--cap-drop=ALL",
    "--security-opt=no-new-privileges",
    "-e",
    "NVIDIA_VISIBLE_DEVICES=void",
    "--user=omarchy",
    "--workdir=/home/omarchy",
    "--entrypoint=/usr/bin/timeout",
    "--label",
    LABEL,
]
SEEDS = (100111, 100274, 100230, 100453, 100982, 12000, 12001, 12002, 12003, 12004)


def remote(*args, stdin=""):
    result = subprocess.run(
        ["ssh", "-oBatchMode=yes", "-oConnectTimeout=8", HOST, shlex.join(args)],
        input=stdin,
        text=True,
        capture_output=True,
        timeout=55,
    )
    if result.returncode:
        raise RuntimeError(result.stderr[-1400:] or f"remote exit {result.returncode}")
    return result.stdout.strip()


def install(files, script):
    return f"""python3 -IB - <<'FILES'
from pathlib import Path
for name, text in {files!r}.items():
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
FILES
bash -ec {shlex.quote(script or ":")} >/dev/null
"""


class Runner:
    def __init__(self, task, files, script):
        self.payload = (
            "set -euo pipefail\ntest ! -e /dev/nvidiactl\n"
            "test \"$(pacman -Q omarchy)\" = 'omarchy 4.6.0-1'\n"
            + install(task.setup_files, task.setup_script)
            + install(files, script)
        )

    def exec(self, cmd):
        out = remote(
            "docker", "run", *FLAGS, "-i", IMAGE, "40", "bash", "-se", stdin=self.payload + cmd + "\n"
        )
        return 0, out, ""


def cases(env, tier):
    probe_done = False
    for seed in (100111, 12002, 100230):
        task = env.generate(seed, tier)
        bad = task.flawed_controls[0]
        if task.expect_no_mutation:
            yield env, task, "healthy_noop", {}, "", 1
            yield env, task, "unwanted_edit", bad["files"], bad["script"], 0
        else:
            yield env, task, "broken_starter", {}, "", 0
            yield env, task, "flawed_control", bad["files"], bad["script"], 0
            yield env, task, "reference_solver", task.reference_files, task.reference_script, 1
            if tier == 4 and not probe_done:
                probe_done = True
                name = task.metadata["protected"][0]
                path = task.metadata["root"] + "/" + name
                yield (
                    env,
                    task,
                    "preservation",
                    {**task.reference_files, path: task.setup_files[path] + "\n"},
                    task.reference_script,
                    0,
                )
                if env.env_family == "git_history_conflict_lab":
                    squash = (
                        task.reference_script + "\ngit reset --soft HEAD~2\ngit commit -qm 'Fold changes'"
                    )
                    yield env, task, "lost_history", {}, squash, 0
                if len(task.reference_files) > 1:
                    for path in task.reference_files:
                        partial = {**task.reference_files, path: task.setup_files[path]}
                        yield env, task, "omit_" + Path(path).name, partial, task.reference_script, 0


def check(case):
    env, task, name, files, script, expected = case
    result = env.verify(task, Runner(task, files, script))
    failed = {k for k, v in result.checks.items() if not v}
    ok = (
        result.reward == expected
        and result.passed == bool(expected)
        and result.integrity_ok
        and result.preservation_ok == (name != "preservation")
        and result.unwanted_mutation == (name == "unwanted_edit")
    )
    if name == "unwanted_edit":
        ok &= failed == {"unchanged"}
    if name == "lost_history":
        ok &= {"ancestry", "merge"} <= failed and result.checks["suite"]
    if not ok:
        print(task.task_id, name, result, flush=True)
    return dict(control=name, expected=expected, ok=ok, **result.to_dict())


def remaining():
    return remote("docker", "ps", "-aq", "--filter", "label=" + LABEL).split()


def main():
    from envs.desktop_dev import DESKTOP_DEV_ENVS

    registry = discover_envs()
    families = [env.env_family for env in DESKTOP_DEV_ENVS]
    assert len(set(families)) == 4 and all(type(registry[e.env_family]) is type(e) for e in DESKTOP_DEV_ENVS)
    report = dict(
        host=remote("hostname"),
        image=IMAGE,
        flags=FLAGS,
        discovered=families,
        image_id=remote("docker", "image", "inspect", "-f", "{{.Id}}", IMAGE),
        started=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        sha256={
            str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in [Path(__file__).resolve(), *sorted((ROOT / "envs/desktop_dev").glob("*.py"))]
        },
    )
    assert report["host"] == HOST
    scan = []
    jobs = []
    for family in families:
        env = registry[family]
        assert env.supported_tiers == (1, 2, 3, 4)
        for tier in env.supported_tiers:
            for seed in SEEDS:
                task = env.generate(seed, tier)
                assert task == env.generate(seed, tier) and task.expect_no_mutation == is_healthy(env.env_family, seed, tier)
                split = "train" if seed >= 100000 else "val"
                gate = ContaminationFirewall(split).check_instance(task)
                assert gate.passed, (task.task_id, gate)
                scan.append(
                    dict(task_id=task.task_id, split=split, max_jaccard=gate.max_jaccard, passed=gate.passed)
                )
            jobs.extend(cases(env, tier))
    report["firewall"] = scan
    print("firewall", len(scan), "live controls", len(jobs), flush=True)
    try:
        with ThreadPoolExecutor(3) as pool:
            report["results"] = list(pool.map(check, jobs))
    finally:
        report["remaining"] = remaining()
    report["finished"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    report["passed"] = sum(row["ok"] for row in report["results"])
    Path(__file__).with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
    print(report["passed"], "/", len(jobs), "remaining", report["remaining"])
    return int(report["passed"] != len(jobs) or bool(report["remaining"]) or len(scan) != 160)


if __name__ == "__main__":
    sys.exit(main())
