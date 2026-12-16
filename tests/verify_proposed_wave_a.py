"""Run --audit with scikit-learn and --live on the offline Docker host. No report files."""
import os
import argparse
import json
import socket
import subprocess
import sys
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.firewall import ContaminationFirewall
from core.protocol import OmarchyRLEnv
from core.registry import discover_envs
from core.sandbox_pool import ContainerSandbox, IMAGE, SandboxPool
from envs._sampling import is_healthy

FAMILIES = (
    "soundwire_enumeration_wait", "camera_access_wait", "device_tree_compatibility",
    "graphical_slice_budget", "pci_class_filter", "console_font_sizing",
    "mise_declaration_optout", "node_declaration_handoff",
)
SPLITS = {"train": 100000, "val": 10000}
PREFIX = "wave-a-" + uuid.uuid4().hex + "-"


def audit(name):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.pipeline import make_union

    gen = discover_envs()[name]
    assert gen.supported_tiers == (1, 2, 3, 4)
    states, rows = {}, {}
    maximum = 0
    for split, start in SPLITS.items():
        gate = ContaminationFirewall(split)
        states[split], rows[split] = set(), []
        for tier in gen.supported_tiers:
            for seed in range(start, start + 100):
                t = gen.generate(seed, tier)
                assert t == gen.generate(seed, tier)
                assert t.expect_no_mutation == is_healthy(name, seed, tier)
                assert t.task_id == f"{name}:t{tier}:s{seed}"
                assert t.expect_no_mutation == (not t.reference_files)
                report = gate.check_instance(t)
                assert report.passed, (t.task_id, report)
                maximum = max(maximum, report.max_jaccard)
                if not t.expect_no_mutation:
                    path, = t.reference_files
                    script = t.setup_files[path]
                    canonical = " ".join(line.strip() for line in script.splitlines()
                                         if not line.lstrip().startswith("#"))
                    states[split].add(canonical)
                rows[split].append((t.prompt, t.expect_no_mutation))
    assert states["train"].isdisjoint(states["val"])
    x, y = zip(*rows["train"])
    held, truth = zip(*rows["val"])
    features = make_union(TfidfVectorizer(ngram_range=(1, 2), min_df=2),
                          TfidfVectorizer(analyzer="char", ngram_range=(3, 4), min_df=3))
    model = LogisticRegression(solver="liblinear", random_state=0).fit(features.fit_transform(x), y)
    auc = roc_auc_score(truth, model.decision_function(features.transform(held)))
    assert 0.45 <= auc <= 0.55
    print(name, "firewall", len(x) + len(held), "max_jaccard", round(maximum, 5),
          "healthy", sum(y + truth), "states", [len(v) for v in states.values()],
          "overlap 0 AUC", auc, flush=True)


def controls(gen):
    for split, start in SPLITS.items():
        for tier in gen.supported_tiers:
            for healthy in (False, True):
                seed = next(s for s in range(start, start + 100)
                            if is_healthy(gen.env_family, s, tier) == healthy)
                t = gen.generate(seed, tier)
                if healthy:
                    yield t, "healthy", {}, True
                    yield t, "unwanted", t.flawed_controls[0]["files"], False
                else:
                    yield t, "broken", {}, False
                    yield t, "partial", t.flawed_controls[0]["files"], False
                    yield t, "reference", t.reference_files, True
                    yield t, "review", t.flawed_controls[1]["files"], False
                    if tier > 1:
                        path, = t.reference_files
                        isolated = gen.faults[tier - 1](t.reference_files[path])
                        yield t, "isolated", {path: isolated}, False


def check(job):
    t, control, files, expected = job
    gen = REGISTRY[t.env_family]
    box = ContainerSandbox(mode="local")
    box.name = PREFIX + uuid.uuid4().hex
    with box:
        assert box.exec('test ! -e /dev/dri && test ! -e /dev/nvidiactl && test "$(ls /sys/class/net)" = lo')[0] == 0
        box.prepare(t.setup_files, t.setup_script)
        box.write_files(files)
        assert not box.stop_agent_processes()
        v = gen.verify(t, box)
        assert v.task_id == t.task_id and v.integrity_ok and v.preservation_ok, v
        assert v.unwanted_mutation == (control == "unwanted"), v
        assert v.passed == expected and v.reward == float(expected), (t.task_id, control, v)
        if expected or control == "unwanted":
            assert v.checks["behavior"], v
        else:
            assert not v.checks["behavior"], v
            failed = json.loads(v.diagnostics)
            assert failed["failed_cases"] and failed["first"][0], v
            for rc, out, err, trace, delta, publication in failed["first"][0]:
                assert rc not in (126, 127) and not err, v
    return control


def docker(*args):
    return subprocess.check_output(["docker", *args], timeout=30, text=True).strip()


def protocol(gen):
    # Also exercise the actual submit gate, including scratch-only mutations.
    with SandboxPool(max_size=1, mode="local") as pool:
        env = OmarchyRLEnv(pool=pool, registry=REGISTRY)
        for healthy in (False, True):
            seed = next(s for s in range(100000, 100100) if is_healthy(gen.env_family, s, 4) == healthy)
            try:
                env.reset(gen.env_family, seed, 4)
                if healthy:
                    env.runner.write_file("/tmp/unwanted", "edited")
                else:
                    env.runner.write_files(env.task.reference_files)
                result = env.step({"name": "submit", "arguments": {}})
                assert result.terminated and result.reward == float(not healthy), result
            finally:
                env.close()


def live():
    assert os.getenv("OMARCHY_HOST", "localhost") in ("localhost", socket.gethostname().split(".")[0])
    print(PREFIX, IMAGE, docker("image", "inspect", "-f", "{{.Id}}", IMAGE), flush=True)
    try:
        with ThreadPoolExecutor(6) as pool:
            for name in FAMILIES:
                gen = REGISTRY[name]
                counts = Counter(pool.map(check, controls(gen)))
                assert counts == dict(broken=8, partial=8, reference=8, review=8,
                                      healthy=8, unwanted=8, isolated=6)
                protocol(gen)
                print(name, sum(counts.values()) + 2, dict(counts), "protocol 2", flush=True)
    finally:
        def inventory():
            return docker("ps", "-aq", "--filter", "name=^/" + PREFIX).split()
        for cid in inventory():
            docker("rm", "-f", cid)
        remaining = inventory()
        print(PREFIX, "remaining", remaining, flush=True)
        assert not remaining


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--family", choices=FAMILIES, action="append")
    args = parser.parse_args()
    if args.family:
        FAMILIES = tuple(args.family)
    REGISTRY = discover_envs()
    if args.audit or not args.live:
        for name in FAMILIES:
            audit(name)
    if args.live:
        live()
