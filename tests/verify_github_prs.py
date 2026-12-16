"""Run from the gym with python3 -B tests/verify_github_prs.py."""

import os
import datetime
import hashlib
import json
import shlex
import subprocess
import socket
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.firewall import PIN, ContaminationFirewall  # noqa: E402
from core.registry import discover_envs  # noqa: E402
from core.sandbox_pool import IMAGE, ContainerSandbox  # noqa: E402
from envs.github_prs._base import KeyedRepair  # noqa: E402
from envs.github_prs.pr_miner import CATALOG, exclusion, validate  # noqa: E402

HOST = os.getenv("OMARCHY_HOST", socket.gethostname())
DIR = CATALOG.parent
CONTROLS = dict(starter=0, flawed=0, reference=1, healthy=1, unwanted_edit=0)


def remote(*args):
    return subprocess.check_output(
        ["ssh", "-oBatchMode=yes", "-oConnectTimeout=8", HOST, shlex.join(args)], timeout=25, text=True
    ).strip()


def inventory():
    return remote("docker", "ps", "-a", "--filter", "ancestor=" + IMAGE, "--format", "{{.Names}}").split()


def audit():
    gate = ContaminationFirewall()
    rows = json.loads(CATALOG.read_text())
    for row in rows:
        validate(row)
    row = rows[0]
    for changes in (
        dict(pr=22162),
        dict(issues=[dict(row["issues"][0], number=22225)]),
        dict(parent_sha=gate.data["commits"][0]),
        dict(title="Battery sleep"),
        dict(touched_files=["bin/omarchy-update-system-pkgs"]),
    ):
        assert exclusion(dict(row, **changes)), changes
    envs = discover_envs(DIR)
    registry = discover_envs()
    assert len(envs) >= 8 and len(registry) >= 24 and envs.keys() <= registry.keys()
    checks, jobs = [], []
    for name in sorted(envs):
        env = registry[name]
        assert env.supported_tiers == (1, 2, 3, 4)
        for tier in env.supported_tiers:
            for split, start in (("train", 100000), ("val", 10000)):
                gate = ContaminationFirewall(split)
                selected = False
                for seed in range(start, start + 100):
                    task = env.generate(seed, tier)
                    assert task == env.generate(seed, tier)
                    if isinstance(env, KeyedRepair):
                        assert str(seed) not in "\n".join(
                            [task.prompt, *task.setup_files, *task.setup_files.values()]
                        )
                    verdict = gate.check_instance(task)
                    assert verdict.passed, (task.task_id, verdict)
                    checks.append(dict(task=task.task_id, split=split, max_jaccard=verdict.max_jaccard))
                    if not selected and task.expect_no_mutation == (split == "val"):
                        controls = (
                            ("healthy", "unwanted_edit")
                            if task.expect_no_mutation
                            else ("starter", "flawed", "reference")
                        )
                        jobs.extend((env, task, c) for c in controls)
                        selected = True
                    if selected and seed >= start + 4:
                        break
                assert selected
    assert len(checks) >= len(envs) * 40 and len(jobs) == len(envs) * 20
    return sorted(registry), checks, jobs


def exercise(job):
    env, task, control, box = job
    with box:
        config = json.loads(remote("docker", "inspect", "-f", "{{json .HostConfig}}", box.name))
        assert config["NetworkMode"] == "none" and config["AutoRemove"] and config["Runtime"] == "runc"
        assert not config["DeviceRequests"] and not config["Devices"] and config["NanoCpus"] == 10**9
        rc, _, _ = box.exec(
            "test ! -e /dev/nvidiactl && test ! -e /dev/dri && test ! -e /dev/kfd && test ! -e /dev/nvidia0"
        )
        assert rc == 0
        box.prepare(task.setup_files, task.setup_script)
        if control == "unwanted_edit":
            path = task.metadata["root"] + "/" + env.target
            box.write_file(path, task.setup_files[path] + "\n# cosmetic edit\n")
        elif control == "flawed":
            box.write_files(task.flawed_controls[0]["files"])
        elif control == "reference":
            box.write_files(task.reference_files)
        assert not box.stop_agent_processes()
        result = env.verify(task, box)
    expected = CONTROLS[control]
    ok = (
        result.reward == expected
        and result.passed == bool(expected)
        and result.preservation_ok
        and result.integrity_ok
        and result.unwanted_mutation == (control == "unwanted_edit")
        and result.checks["behavior"] == (control not in ("starter", "flawed"))
    )
    if not ok:
        print(control, result, flush=True)
    return dict(control=control, expected=expected, ok=ok, container=box.name, **result.to_dict())


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def main():
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    assert IMAGE == "omarchy-sandbox:4.6" and remote("hostname") == HOST
    registry, checks, jobs = audit()
    jobs = [(*job, ContainerSandbox(mode="ssh", host=HOST)) for job in jobs]
    names = {box.name for *_, box in jobs}
    sources = [
        Path(__file__).resolve(),
        CATALOG,
        DIR.parent / "_sampling.py",
        *sorted(DIR.glob("*.py")),
        *(ROOT / "core" / name for name in ("firewall.py", "registry.py", "sandbox_pool.py", "types.py")),
    ]
    report = dict(
        start=now(),
        host=HOST,
        verified_per_container=dict(network="none", auto_remove=True, runtime="runc", cpus=1, gpu_devices=0),
        image=IMAGE,
        manifest_sha256=PIN,
        registry=registry,
        image_id=remote("docker", "image", "inspect", "-f", "{{.Id}}", IMAGE),
        before=inventory(),
        firewall=checks,
        firewall_passed=len(checks),
        sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
    )
    print("firewall", len(checks), "registry", len(registry), "starting", len(jobs), flush=True)
    try:
        with ThreadPoolExecutor(4) as pool:
            report["results"] = list(pool.map(exercise, jobs))
    finally:
        report["after"] = inventory()
        report["remaining"] = sorted(names.intersection(report["after"]))
        print("remaining", report["remaining"], flush=True)
    report["finished"] = now()
    report["passed"] = sum(row["ok"] for row in report["results"])
    Path(__file__).with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
    print(report["passed"], "/", len(jobs))
    return int(report["passed"] != len(jobs) or bool(report["remaining"]))


if __name__ == "__main__":
    sys.exit(main())
