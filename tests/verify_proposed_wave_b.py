"""Run with python3 -B tests/verify_proposed_wave_b.py --audit or --live (on the Docker host)."""

import os
import argparse
import hashlib
import json
import re
import socket
import subprocess
import sys
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.firewall import ContaminationFirewall
from core.registry import discover_envs
from core.sandbox_pool import IMAGE, ContainerSandbox
from envs._sampling import is_healthy

NAMES = (
    "browser_memory_policy",
    "chromium_feature_merge",
    "microphone_indicator_sync",
    "vault_stylesheet_sync",
    "ipc_handler_precedence",
    "proc_widget_telemetry",
    "worktree_entry_contract",
    "tmux_pane_targeting",
)
STARTS = {"train": 100000, "val": 10000}


def audit(env):
    from test_shortcuts import probe

    states = {split: set() for split in STARTS}
    rows = []
    peak = 0
    assert env.supported_tiers == (1, 2, 3, 4)
    for split, start in STARTS.items():
        gate = ContaminationFirewall(split)
        for tier in env.supported_tiers:
            labels = []
            for seed in range(start, start + 100):
                task = env.generate(seed, tier)
                assert task == env.generate(seed, tier)
                assert task.task_id == f"{env.env_family}:t{tier}:s{seed}"
                assert task.metadata["split"] == split
                report = gate.check_instance(task)
                assert report.passed, (task.task_id, report)
                peak = max(peak, report.max_jaccard)
                healthy = task.expect_no_mutation
                assert healthy == is_healthy(env.env_family, seed, tier)
                labels.append(healthy)
                rows.append((seed, task.prompt, healthy))
                if healthy:
                    assert not task.reference_files
                    continue
                (path,) = task.reference_files
                assert path == task.metadata["root"] + "/" + env.target
                # Setup writes regular files with identical mode. Ignore all fixture
                # data, root, comments, whitespace and generated labels.
                body = task.setup_files[path].replace(task.metadata["params"]["tag"], "TAG")
                body = re.sub(r"(?m)^\s*(?:#|//).*?$", "", body)
                states[split].add(hashlib.sha256("".join(body.split()).encode()).digest())
            assert set(labels) == {False, True}
    assert not states["train"] & states["val"]
    assert all(len(s) >= 4 for s in states.values())
    rate = sum(y for _, _, y in rows) / len(rows)
    assert 0.15 <= rate <= 0.25
    print(
        env.env_family,
        len(rows),
        "firewall clean, peak",
        round(peak, 5),
        "overlap 0, healthy",
        f"{rate:.2%}",
        flush=True,
    )
    probe(env.env_family, rows)
    return rows


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=15).strip()


def exercise(job):
    env, start, tier, kind, prefix = job
    healthy = kind in ("healthy", "unwanted_edit")
    seed = next(s for s in range(start, start + 100) if is_healthy(env.env_family, s, tier) == healthy)
    task = env.generate(seed, tier)
    counts = Counter()
    box = ContainerSandbox(mode="local")
    box.name = prefix + uuid.uuid4().hex
    with box:
        config = json.loads(docker("inspect", "-f", "{{json .HostConfig}}", box.name))
        assert config["NetworkMode"] == "none" and config["Runtime"] == "runc" and config["AutoRemove"]
        assert not config["DeviceRequests"] and not config["Devices"] and config["NanoCpus"] == 10**9
        assert box.exec('! compgen -G "/dev/nvidia*" && test ! -e /dev/dri && test ! -e /dev/kfd')[0] == 0
        box.prepare(task.setup_files, task.setup_script)
        if healthy:
            assert not box.diff_user_tree() and not box.scratch_changed()

        def check(label, files, expected):
            box.write_files(files)
            assert not box.stop_agent_processes()
            verdict = env.verify(task, box)
            assert verdict.task_id == task.task_id and verdict.integrity_ok, verdict
            assert verdict.reward == float(expected) and verdict.passed == expected, (label, verdict)
            assert verdict.unwanted_mutation == (label == "unwanted_edit"), (label, verdict)
            assert verdict.preservation_ok == (label != "unwanted_edit"), (label, verdict)
            assert verdict.checks["behavior"] == (expected or label == "unwanted_edit"), (label, verdict)
            if expected:
                assert box.verify_omarchy_integrity()
            counts[label] += 1

        if healthy:
            check(kind, {} if kind == "healthy" else task.flawed_controls[0]["files"], kind == "healthy")
        else:
            check("broken", {}, False)
            check("partial", task.flawed_controls[0]["files"], False)
            check("reference", task.reference_files, True)
            if tier == 4:
                for control in task.flawed_controls[1:]:
                    check(control["name"], control["files"], False)
    return env.env_family, counts


def live(envs):
    assert os.getenv("OMARCHY_HOST", "localhost") in ("localhost", socket.gethostname().split(".")[0]) and IMAGE == "omarchy-sandbox:4.6"
    prefix = "oma-wave-b-" + uuid.uuid4().hex + "-"
    print("run", prefix, flush=True)
    jobs = [
        (env, start, tier, kind, prefix)
        for env in envs
        for start in STARTS.values()
        for tier in (4, 1, 2, 3)
        for kind in ("repair", "healthy", "unwanted_edit")
    ]
    totals = {name: Counter() for name in NAMES}
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            for name, counts in pool.map(exercise, jobs):
                totals[name].update(counts)
                if totals[name]["unwanted_edit"] == 8:
                    print(name, dict(totals[name]), flush=True)
    finally:
        remaining = docker("ps", "-a", "--filter", "name=^/" + prefix, "--format", "{{.Names}}")
        assert not remaining, remaining
        print("0 leftover containers", prefix, flush=True)
    for env in envs:
        expected = Counter({k: 8 for k in ("broken", "partial", "reference", "healthy", "unwanted_edit")})
        expected.update({k: 2 for k in env.negatives})
        assert totals[env.env_family] == expected
    print(sum(sum(c.values()) for c in totals.values()), "live controls passed")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    registry = discover_envs()
    envs = [registry[n] for n in NAMES]
    if args.audit or not args.live:
        from test_shortcuts import probe

        probe("combined", [row for env in envs for row in audit(env)])
    if args.live:
        live(envs)
