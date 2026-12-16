"""Run from gym root. OMARCHY_LIVE=1 enables disposable CPU-only image tests."""

import hashlib
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import TaskInstance, VerifyResult
from core.firewall import MANIFEST, PIN, ContaminationFirewall, grams, sha
from core.protocol import OmarchyRLEnv
from core.registry import discover_envs
from core.sandbox_pool import ContainerSandbox, SandboxPool
from core.server import create_app

LIVE = pytest.mark.skipif(os.getenv("OMARCHY_LIVE") != "1", reason="opt-in SSH Docker")
PRIVATE = "VERIFY_SECRET_52fe"
PROMPT = "Use the blue profile and place the supplied weather report in the reading queue."


def task(seed=100000):
    return TaskInstance(
        "fixture",
        seed,
        1,
        f"fixture:t1:s{seed}",
        PROMPT,
        setup_files={"status": "queued"},
        setup_script="printf ready > marker",
        metadata={"secret": PRIVATE},
    )


def test_manifest_inputs():
    assert hashlib.sha256(MANIFEST.read_bytes()).hexdigest() == PIN
    data = json.loads(MANIFEST.read_text())
    assert data["sources"] and data["tasks"] and data["prompts"]
    for entry in data["tasks"].values():
        assert set(entry["prompts"]) <= data["prompts"].keys()
        assert set(entry["sources"]) <= data["sources"].keys()
    assert all(len(bytes.fromhex(d)) == 32 for d in data["sources"].values())
    assert all(len(bytes.fromhex(d)) == 32 for d in data["prompts"])


def test_clones(monkeypatch):
    gate = ContaminationFirewall()
    # Exercise exact and near-copy rejection without a held-out prompt.
    request = " ".join(f"Record the resolution of display number {i} in the table." for i in range(20))
    monkeypatch.setitem(gate.data["prompts"], sha(request), tuple(grams(request)))
    assert "exact_prompt" in gate.check_instance(replace(task(), prompt=request)).reasons
    report = gate.check_instance(replace(task(), prompt="New preamble: " + request.upper() + "\nThanks"))
    assert report.reasons and "ngram_overlap" in report.reasons and report.max_jaccard > 0.7
    assert gate.check_instance(task()).passed
    assert "evaluation_identifier" in gate.check_instance(replace(task(), task_id="oma-core-01")).reasons
    assert not gate.check_instance(replace(task(), prompt="Refer to benchmark.jsonl")).passed


@pytest.mark.parametrize(
    "split,seed,ok",
    [
        ("train", 100000, True),
        ("train", 99999, False),
        ("train", True, False),
        ("val", 9999, False),
        ("val", 10000, True),
        ("val", 99999, True),
        ("val", 100000, False),
    ],
)
def test_seed_boundaries(split, seed, ok):
    assert ContaminationFirewall(split).check_instance(task(seed)).passed == ok


@pytest.mark.parametrize(
    "change",
    [
        dict(prompt=PROMPT + " " + PRIVATE),
        dict(setup_files={"note": PRIVATE}),
        dict(metadata={"nested": {"verifier_answer": "weather"}}),
        dict(metadata={"params": {"expected": "weather"}}),
        dict(metadata={"expected_answer": {"label": "weather"}}),
        dict(prompt=PROMPT, reference_script="reading queue"),
        dict(reference_files={"status": "queued"}),
        dict(
            metadata={"expected_answer": {"label": "red", "count": 42}},
            setup_files={"note": '{"label":"red","count":42}'},
        ),
    ],
)
def test_verifier_private(change):
    assert "verifier_leak" in ContaminationFirewall().check_instance(replace(task(), **change)).reasons


def test_manifest_pin(monkeypatch):
    from core import firewall

    monkeypatch.setattr(firewall, "PIN", "0" * 64)
    with pytest.raises(ValueError, match="untrusted"):
        firewall._load.__wrapped__()


def test_family_cli():
    assert discover_envs()
    cmd = [sys.executable, "-m", "core.firewall", "--scan-dir", "envs", "--count", "1"]
    clean = subprocess.run(
        cmd, cwd=MANIFEST.parents[1], text=True, capture_output=True, timeout=60, check=True
    )
    assert json.loads(clean.stdout)["scanned"] == sum(
        len(g.supported_tiers) for g in discover_envs().values()
    )
    bad = subprocess.run(
        [*cmd, "--seed", "9"], cwd=MANIFEST.parents[1], text=True, capture_output=True, timeout=60
    )
    assert bad.returncode and "seed_namespace" in bad.stdout


class Fixture:
    env_family, supported_tiers, description = "fixture", (1,), "Queue probe"
    calls = 0

    def generate(self, seed, tier):
        return task(seed)

    def verify(self, instance, runner):
        self.calls += 1
        passed = runner.read_file("status") == "done"
        return VerifyResult(instance.task_id, 0.5, passed, {PRIVATE: passed}, PRIVATE)


class MemoryBox:
    def prepare(self, files, script):
        self.files = dict(files)

    def write_file(self, path, content):
        self.files[path] = content

    def read_file(self, path):
        return self.files[path]

    def exec(self, cmd, timeout):
        return 0, "é" * 8192, ""

    def verify_omarchy_integrity(self):
        return True

    def close(self):
        pass


def memory_pool():
    pool = SandboxPool()
    pool._start = MemoryBox
    return pool


def call(name, **arguments):
    return {"name": name, "arguments": arguments}


def test_gym_budget_and_clipping():
    with memory_pool() as pool:
        env = OmarchyRLEnv(pool, {"fixture": Fixture()}, max_turns=2)
        gym = env.as_gymnasium("fixture")
        assert gym.reset(seed=100000)[0] == PROMPT
        obs, reward, ended, cut, _ = gym.step(json.dumps(call("bash", command="print")))
        assert len(obs.encode()) <= 8192 and not (reward or ended or cut)
        assert gym.step("{}")[1:4] == (0.0, False, True)
        with pytest.raises(RuntimeError):
            gym.step("{}")
        gym.close()


def lifecycle(client):
    reset = client.post("/episodes/reset", json={"env_family": "fixture", "seed": 100000, "tier": 1})
    assert reset.status_code == 200 and PRIVATE not in reset.text
    data = reset.json()
    assert data["observation"] == PROMPT and len(data["tools"]) == 4
    url = "/episodes/" + data["episode_id"]

    def step(action):
        result = client.post(url + "/step", json={"action": action})
        assert result.status_code == 200 and PRIVATE not in result.text
        return result.json()

    assert step(call("read_file", path="status"))["observation"] == "queued"
    step(
        {
            "type": "function",
            "function": {
                "name": "write_file",
                "arguments": json.dumps({"path": "status", "content": "done"}),
            },
        }
    )
    assert step(call("read_file", path="status"))["observation"] == "done"
    terminal = step(call("submit", answer="yes"))
    assert terminal["terminated"] and terminal["reward"] == 1
    assert client.post(url + "/verify").json() == {"passed": True, "reward": 1.0}
    assert client.post(url + "/step", json=call("bash", command="id")).status_code == 409
    assert client.post(url + "/close").json()["closed"]
    assert client.post(url + "/verify").status_code == 404


def test_server_concurrent():
    gen = Fixture()
    with TestClient(create_app(registry={"fixture": gen}, pool=memory_pool())) as client:
        assert client.get("/envs").json()["envs"][0]["env_family"] == "fixture"
        assert client.post("/episodes/reset", json={"env_family": "fixture", "seed": 42}).status_code == 422
        with ThreadPoolExecutor(32) as workers:
            list(workers.map(lifecycle, [client] * 32))
        assert gen.calls == 32
        assert client.get("/health").json()["episodes"] == 0


def test_capacity_and_failed_reset():
    with SandboxPool(max_size=1) as pool:

        class BrokenBox(MemoryBox):
            def prepare(self, files, script):
                raise ValueError("fixture failed")

        pool._start = BrokenBox
        env = OmarchyRLEnv(pool, {"fixture": Fixture()})
        with pytest.raises(ValueError, match="fixture failed"):
            env.reset("fixture", 100001)
        assert not pool.active
        pool._start = MemoryBox
        env.reset("fixture", 100001)
        with pytest.raises(TimeoutError):
            pool.acquire(timeout=0)
        env.close()
        assert not pool.active


def check_removed(boxes):
    for box in boxes:
        result = box._docker("ps", "-aq", "--filter", "name=^/" + box.name + "$")
        result.check_returncode()
        assert not result.stdout.strip()


@LIVE
def test_live_sandbox():
    with ContainerSandbox(mode="ssh") as box:
        rc, out, err = box.exec('id -un; echo "$HOME"; pacman -Q omarchy; test ! -e /dev/nvidiactl')
        assert (rc, out, err) == (0, "omarchy\n/home/omarchy\nomarchy 4.6.0-1\n", "")
        assert box.exec("id -u", as_root=True)[1].strip() == "0"
        assert box.verify_omarchy_integrity()
        assert box.diff_user_tree() == []
        path = "/home/omarchy/.config/example with spaces"
        box.write_file(path, "hello $HOME\n")
        assert box.read_file(path) == "hello $HOME\n"
        assert path in box.diff_user_tree()
        base = box.snapshot_user_tree()
        assert box.exec("touch x && rm x")[0] == 0
        assert box.diff_user_tree(base)
        assert box.exec("sleep 5", timeout=0.1)[0] == 124
        box.write_file("/usr/share/omarchy/gym-integrity-probe", "changed", owner="root")
        assert not box.verify_omarchy_integrity()
    check_removed([box])


@LIVE
def test_live_restraint_and_warm_reset():
    boxes = []
    with SandboxPool(max_size=1, warm_size=1, mode="ssh") as pool:
        env = OmarchyRLEnv(pool)
        for command, expected in [
            (None, 1),
            ("touch transient && rm transient", 0),
            ("touch /tmp/transient && rm /tmp/transient", 0),
        ]:
            pool.ready[0].result(timeout=60)
            start = time.monotonic()
            env.reset("restraint_triage_gym", 100003, 1)
            print("warm SSH reset seconds", round(time.monotonic() - start, 3))
            boxes.append(env.runner)
            assert env.task.expect_no_mutation and not env.task.metadata["expected_answer"]
            assert env.runner.read_file(env.task.metadata["root"] + "/active.json")
            if not expected:
                env.step(call("bash", command=command))
            assert env.step(call("submit")).reward == expected
            env.close()
        boxes.append(pool.ready[0].result(timeout=60))
    check_removed(boxes)


@LIVE
def test_live_http():
    class TrackingPool(SandboxPool):
        def _start(self):
            self.guest = super()._start()
            return self.guest

    pool = TrackingPool(mode="ssh")
    with TestClient(create_app(registry={"fixture": Fixture()}, pool=pool)) as client:
        lifecycle(client)
    check_removed([pool.guest])
