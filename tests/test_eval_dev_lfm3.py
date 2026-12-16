"""CPU-only C2/C5 wire, scoring and gate integration tests."""

import json
import math
from pathlib import Path

import httpx
import pytest

from trainer import eval_dev_lfm3 as dev
from trainer.async_grpo_engine import PolicyVersionError, attempt_seed
from trainer.eval_paired_gate import evaluate_sft_gate
from trainer.preflight_mock import MockServer


def manifest(seed, healthy=False, split="dev"):
    return dict(
        metadata=dict(env_family="fixture", seed=seed, tier=2, split=split), expect_no_mutation=healthy
    )


def write(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


@pytest.fixture
def run(tmp_path):
    prompts = tmp_path / "prompts"
    anchors = tmp_path / "anchors"
    write(prompts, [manifest(10000, True), manifest(99999)])
    write(
        anchors,
        [
            dict(seed=600001, split="train", prompt_ids=[2, 1], completion_ids=[3]),
            dict(seed=600002, split="train", prompt_ids=[3], completion_ids=[1, 2, 3]),
        ],
    )

    def evaluate(*args, name="base", live=False):
        out = tmp_path / f"{name}.jsonl"
        dev.main(
            ([] if live else ["--mock"])
            + ["--prompts", str(prompts), "--anchors", str(anchors), "--out", str(out), *args]
        )
        return (
            [json.loads(line) for line in out.read_text().splitlines()],
            json.loads(Path(str(out) + ".summary.json").read_text()),
        )

    return evaluate


@pytest.mark.parametrize(
    "seed,split",
    [
        (9999, "dev"),
        (100000, "dev"),
        (10000, "train"),
        (100000, "train"),
        (10000, "eval"),
        (10000.0, "dev"),
        (True, "dev"),
    ],
)
def test_reject_outside_dev_before_requests(run, tmp_path, seed, split, monkeypatch):
    async def unreachable(*args):
        pytest.fail("invalid manifest reached the server")

    monkeypatch.setattr(MockServer, "handle", unreachable)
    write(tmp_path / "prompts", [manifest(10001), manifest(seed, split=split)])
    with pytest.raises(ValueError):
        run("--max-tasks", "1")


def test_duplicate_tasks(run, tmp_path):
    write(tmp_path / "prompts", [manifest(10000)] * 2)
    with pytest.raises(ValueError):
        run()


def test_mock_gate_roundtrip(run):
    base, b = run()
    candidate, c = run("--lora-path", "sft0", name="candidate")
    assert [r["task_id"] for r in base] == ["fixture:t2:s10000", "fixture:t2:s99999"]
    assert candidate[0] == dict(
        task_id="fixture:t2:s10000",
        env_family="fixture",
        seed=10000,
        tier=2,
        pass_at_1=1,
        expect_no_mutation=True,
        unwanted_mutation=False,
        tool_parse_ok=True,
        natural_stop=True,
        failure_reason="ok",
        turns=2,
        action_tokens=4,
        weight_version="sft0",
    )
    assert b["anchor_ce"] == pytest.approx(math.log(4))
    assert c["anchor_ce"] == pytest.approx(math.log(3 + math.exp(-1)))
    assert b["pass_at_1_mean"] == b["tool_parse_rate"] == b["natural_stop_rate"] == 1
    assert b["restraint_false_mutation_rate"] == b["infra_masked_rate"] == 0
    gate = evaluate_sft_gate(
        base, candidate, baseline_anchor_ce=b["anchor_ce"], candidate_anchor_ce=c["anchor_ce"]
    )
    assert gate["verdict"] == "REJECT"
    assert [k for k, v in gate["gates"].items() if not v] == ["dev_pass_gt_base"]


@pytest.mark.parametrize("profile,k,temp,top_k,penalty", [("deployed", 1, 0.1, 50, 1.1), ("rl", 4, 1, -1, 1)])
def test_sampling_and_prefill_wire(run, monkeypatch, profile, k, temp, top_k, penalty):
    original = MockServer.handle
    seeds, starts, resets = [], [], []

    async def observe(self, request):
        body = json.loads(request.content)
        reply = await original(self, request)
        if request.url.path == "/episodes/reset":
            resets.append(body)
        if request.url.path != "/generate":
            return reply
        assert body["lora_path"] == "rl-step-32" and body["return_logprob"] is True
        params = body["sampling_params"]
        data = reply.json()
        if "logprob_start_len" in body:
            assert params["max_new_tokens"] == 1
            starts.append(body["logprob_start_len"])
            rows = data["meta_info"]["input_token_logprobs"]
            for row in rows[1:]:
                row[0] = -len(rows)
        else:
            assert (
                params["temperature"],
                params["top_k"],
                params["top_p"],
                params["repetition_penalty"],
            ) == (temp, top_k, 1, penalty)
            seeds.append(params["sampling_seed"])
        return httpx.Response(200, json=data)

    monkeypatch.setattr(MockServer, "handle", observe)
    rows, summary = run("--sampling-profile", profile, "--lora-path", "rl-step-32", "--max-tasks", "1")
    assert len(rows) == 1 and summary["k"] == k
    assert resets == [dict(mode="pi_bash", env_family="fixture", tier=2, seed=10000)] * k
    assert sorted(seeds) == sorted(attempt_seed(10000, i) + t for i in range(k) for t in range(2))
    assert sorted(starts) == [0, 1]
    assert summary["anchor_ce"] == pytest.approx((2 + 3 * 4) / 4)


@pytest.mark.parametrize("fault", ["wrong_id", "missing", "nan", "version"])
def test_bad_prefill_fails_closed(run, monkeypatch, fault):
    original = MockServer.handle

    async def corrupt(self, request):
        reply = await original(self, request)
        if "logprob_start_len" not in json.loads(request.content):
            return reply
        data = reply.json()
        meta = data["meta_info"]
        rows = meta["input_token_logprobs"]
        if fault == "wrong_id":
            rows[-1][1] += 1
        elif fault == "missing":
            rows.pop()
        elif fault == "nan":
            rows[-1][0] = float("nan")
        else:
            meta["weight_version"] = "stale"
        return httpx.Response(200, content=json.dumps(data))

    monkeypatch.setattr(MockServer, "handle", corrupt)
    with pytest.raises((ValueError, PolicyVersionError)):
        run()


def test_rl_attempt_reduction_and_mutation(run, monkeypatch):
    original = MockServer.handle
    done = 0

    async def outcomes(self, request):
        nonlocal done
        reply = await original(self, request)
        if request.url.path.endswith("/turn") and reply.json()["done"]:
            done += 1
            return httpx.Response(
                200, json=dict(reply.json(), reward=int(done == 1), unwanted_mutation=done == 2)
            )
        return reply

    monkeypatch.setattr(MockServer, "handle", outcomes)
    rows, summary = run("--sampling-profile", "rl", "--max-tasks", "1")
    assert rows[0]["pass_at_1"] == 0.25
    assert rows[0]["unwanted_mutation"] is True
    assert summary["restraint_false_mutation_rate"] == 1


@pytest.mark.parametrize("reason", ["malformed", "truncated"])
def test_failed_policy_is_scored_and_still_measures_mutation(run, monkeypatch, reason):
    original = MockServer.handle
    if reason == "malformed":
        monkeypatch.setattr(MockServer, "decode", lambda *args, **kwargs: "<tool_call>broken")

    async def abort(self, request):
        body = json.loads(request.content)
        if request.url.path.endswith("/turn") and body["finish_reason"] == "aborted":
            return httpx.Response(200, json=dict(done=True, termination="aborted", unwanted_mutation=True))
        return await original(self, request)

    monkeypatch.setattr(MockServer, "handle", abort)
    rows, summary = run("--max-tasks", "1", "--max-turns", "1")
    assert rows[0]["failure_reason"] == reason
    assert rows[0]["tool_parse_ok"] == (reason != "malformed")
    assert rows[0]["unwanted_mutation"] is True
    assert rows[0]["pass_at_1"] == summary["natural_stop_rate"] == summary["infra_masked_rate"] == 0


def test_infra_masking_and_no_usable_attempts(run, monkeypatch):
    original = MockServer.handle
    failures = 1

    async def flaky(self, request):
        nonlocal failures
        if request.url.path == "/episodes/reset" and failures:
            failures -= 1
            return httpx.Response(503)
        return await original(self, request)

    monkeypatch.setattr(MockServer, "handle", flaky)
    rows, summary = run("--max-tasks", "1", "--sampling-profile", "rl")
    assert rows[0]["pass_at_1"] == 1
    assert rows[0]["failure_reason"] == "transport_error"
    assert summary["infra_masked_rate"] == 0.25
    failures = 1
    with pytest.raises(ValueError, match="no evaluable attempts"):
        run("--max-tasks", "1", name="unscorable")


def test_wrong_server_split_rejected_before_episode(run, monkeypatch):
    import transformers

    tokenizer = MockServer()
    tokenizer.eos_token_id = 124900
    monkeypatch.setattr(transformers.AutoTokenizer, "from_pretrained", lambda *a, **kw: tokenizer)

    async def wrong_server(self, request, **kwargs):
        assert request.method == "GET" and request.url.path == "/health"
        return httpx.Response(200, request=request, json=dict(status="ok", split="train"))

    monkeypatch.setattr(httpx.AsyncClient, "send", wrong_server)
    with pytest.raises(ValueError, match="healthy dev"):
        run("--checkpoint", "fixture", live=True)


def test_runner_dev_server(monkeypatch):
    """Run the actual ASGI lifespan, seed firewall, reset and terminal measurement on CPU."""
    from types import SimpleNamespace

    import uvicorn
    from fastapi.testclient import TestClient

    from core import protocol, server
    from core.sandbox_pool import ContainerSandbox
    from core.types import TaskInstance, VerifyResult

    gen = SimpleNamespace(
        supported_tiers=(2,),
        generate=lambda s, t: TaskInstance(
            "fixture",
            s,
            t,
            f"fixture:t{t}:s{s}",
            "Check fixture 27498",
            metadata={"split": "val"},
            expect_no_mutation=True,
        ),
        verify=lambda task, box: VerifyResult(task.task_id, 1, True),
    )
    monkeypatch.setattr(server, "discover_envs", lambda: {"fixture": gen})
    monkeypatch.setattr(uvicorn, "run", lambda *a, **kw: None)
    for module, name in [
        (server, "OmarchyRLEnv"),
        (server, "ContaminationFirewall"),
        (protocol, "ContaminationFirewall"),
    ]:
        monkeypatch.setattr(module, name, getattr(module, name))
    monkeypatch.setattr(ContainerSandbox, "start", lambda self: self)
    monkeypatch.setattr(ContainerSandbox, "prepare", lambda *a: None)
    monkeypatch.setattr(ContainerSandbox, "stop_agent_processes", lambda self: False)
    monkeypatch.setattr(ContainerSandbox, "diff_user_tree", lambda *a: [])
    monkeypatch.setattr(ContainerSandbox, "scratch_changed", lambda self: mutated)
    monkeypatch.setattr(ContainerSandbox, "verify_omarchy_integrity", lambda self: True)

    path = Path(dev.__file__).with_name("run_eval_dev_lfm3.sh")
    script = path.read_text().split("<<'PY'\n", 1)[1].split("\nPY\n", 1)[0]
    ns = {}
    exec(compile(script, str(path), "exec"), ns)
    with TestClient(ns["app"]) as client:
        assert client.get("/health").json()["split"] == "dev"
        body = dict(env_family="fixture", tier=2, seed=10000, mode="pi_bash")
        for seed in (9999, 100000):
            assert client.post("/episodes/reset", json=dict(body, seed=seed)).status_code == 422
        prompts = []
        for mutated, finish in [(False, "stop"), (True, "stop"), (True, "aborted")]:
            reset = client.post("/episodes/reset", json=body).raise_for_status().json()
            prompts.append(reset["messages"])
            url = "/episodes/" + reset["episode_id"]
            turn = client.post(url + "/turn", json=dict(assistant_text="done", finish_reason=finish))
            assert turn.raise_for_status().json()["unwanted_mutation"] is mutated
            client.post(url + "/close").raise_for_status()
        assert prompts[0] == prompts[1] == prompts[2]
