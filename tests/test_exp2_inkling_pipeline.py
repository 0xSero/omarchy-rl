"""Exp 2 CPU integration tests. No Docker, weights, network, or GPU required."""

import asyncio
import json
import math
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
import torch
import yaml

from trainer import inkling_export, inkling_r3, native
from trainer.async_grpo_engine import PolicyVersionError, RolloutClient, TokenStreamError, Trajectory
from trainer.curriculum import Curriculum, Task

TRAINER = Path(native.__file__).parent
TASK = Task("fixture", 100000, 1)


def routes(start, end):
    return torch.arange(start * 8, end * 8, dtype=torch.int32).reshape(-1, 1, 8)


def reply(version, payload=None):
    return dict(
        output_ids=[3],
        meta_info=dict(
            finish_reason={"type": "stop"},
            completion_tokens=1,
            output_token_logprobs=[[-0.2, 3]],
            weight_version=version,
            weight_versions=[{"version": version}],
            routed_experts=payload,
        ),
    )


def test_authenticated_disk_sync_and_multiturn_routes(monkeypatch):
    monkeypatch.setenv("SGLANG_ADMIN_API_KEY", "fixture")
    requests = []
    payloads = [inkling_r3.encode_routed_experts(routes(a, b)) for a, b in [(0, 2), (2, 5)]]

    def handle(req):
        body = json.loads(req.content)
        assert req.headers["authorization"] == "Bearer fixture"
        if req.url.path == "/update_weights_from_disk":
            assert body == dict(model_path="/merged", weight_version="v2", flush_cache=True)
            return httpx.Response(200, json={"success": True})
        assert req.url.path == "/generate" and "lora_path" not in body
        assert body["return_routed_experts"] is True
        requests.append(body["routed_experts_start_len"])
        return httpx.Response(200, json=reply("v2", payloads[len(requests) - 1]))

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as http:
            client = RolloutClient(
                http,
                SimpleNamespace(decode=lambda *a, **k: "ok"),
                "http://env",
                "http://engine",
                return_routed_experts=True,
            )
            await client.update_weights_from_disk(Path("/merged"), "v2")
            trace = Trajectory(TASK, [1, 2], 2)
            params = {"max_new_tokens": 1}
            await client.generate(trace, params)
            trace.append([4, 5])  # observation between two sampled turns
            await client.generate(trace, params)
            assert requests == [0, 2]
            assert trace.routed_experts == list(zip([2, 5], payloads))
            assert torch.equal(native.trace_routes(trace), routes(0, 5))
            with pytest.raises(PolicyVersionError):
                client.consume(Trajectory(TASK, [1], 1), reply("stale", payloads[0]), params)
            with pytest.raises(TokenStreamError, match="routed_experts"):
                client.consume(Trajectory(TASK, [1], 1), reply("v2"), params)

    asyncio.run(run())


@pytest.mark.parametrize("response", [{}, {"success": False}, {"success": 1}, {"success": "true"}, None])
def test_disk_rejects_non_boolean_success(response, monkeypatch):
    client = RolloutClient(None, None, "env", "engine", admin_api_key="fixture")

    async def post(*args):
        return response

    monkeypatch.setattr(client, "post", post)
    with pytest.raises(RuntimeError, match="update_weights_from_disk"):
        asyncio.run(client.update_weights_from_disk("/merged", "step-1"))
    assert client.weight_version is None


def test_disk_needs_admin_key(monkeypatch):
    monkeypatch.delenv("SGLANG_ADMIN_API_KEY", raising=False)
    client = RolloutClient(None, None, "env", "engine")
    with pytest.raises(ValueError, match="SGLANG_ADMIN_API_KEY"):
        asyncio.run(client.update_weights_from_disk("/merged", "v2"))


def test_replay_during_update_only_for_rollouts():
    from trainer.test_trainer import Tiny

    seen = []

    class Gate(torch.nn.Module):
        def forward(self, logits):
            return logits, *logits.topk(8)

    class Model(Tiny):
        def __init__(self):
            super().__init__()
            self.router = Gate()

        def forward(self, input_ids, **kwargs):
            logits = torch.arange(128.0).expand(input_ids.numel(), -1)
            seen.append(self.router(logits)[2])
            return super().forward(input_ids, **kwargs)

    model = Model()
    cfg = dict(
        groups=2, k=2, beta=0.04, algorithm="dapo", grad_checkpointing=False, return_routed_experts=True
    )
    payload = inkling_r3.encode_routed_experts(routes(0, 3))
    batch = [
        [
            Trajectory(
                task,
                [1, i, 4, 6],
                1,
                [1, 0, 1],
                [-math.log(8), 0, -math.log(8)],
                float(i == 2),
                routed_experts=[(3, payload)],
            )
            for i in (2, 3)
        ]
        for task in Curriculum(["f"]).batch(2)
    ]
    anchor = dict(prompt_ids=[7], completion_ids=[5], seed=200000, split="train")
    opt = torch.optim.SGD(model.parameters(), lr=0.1)
    with pytest.raises(ValueError, match="checkpointing"):
        native.update(model, opt, batch, anchor, dict(cfg, grad_checkpointing=True))
    assert not seen
    stats = native.update(model, opt, batch, anchor, cfg)
    assert stats["grad_norm"] > 0 and model.weight[1, 2] > 0
    assert len(seen) == 9  # reference and policy for each trace, then a free-routing anchor
    assert all(torch.equal(ids, routes(0, 3)[:, 0]) for ids in seen[:-1])
    assert seen[-1][0, 0] == 127 and not model.router._forward_hooks
    batch[0][0].routed_experts.clear()
    with pytest.raises(ValueError, match="routed_experts"):
        native.update(model, opt, batch, anchor, cfg)


@pytest.mark.parametrize("end,payload", [(2, "???"), (1, "AAAA"), (2, "AAAA")])
def test_bad_route_coverage(end, payload):
    with pytest.raises(ValueError):
        native.trace_routes(Trajectory(TASK, [1, 2, 3], 2, routed_experts=[(end, payload)]))


@pytest.mark.parametrize("reject", [False, True])
def test_native_disk_steps(tmp_path, monkeypatch, reject):
    import transformers

    cfg = native.resolve_config(yaml.safe_load(native.CONFIG.read_text()), "Inkling-2-Mini")
    assert cfg["sync"] == "update_weights_from_disk" and cfg["algorithm"] == "dapo"
    assert cfg["return_routed_experts"] and not cfg["grad_checkpointing"]
    root = tmp_path / "exports"
    monkeypatch.setattr(native, "RL_EXPORTS", root)
    monkeypatch.setenv("SGLANG_ADMIN_API_KEY", "fixture")
    args = SimpleNamespace(
        model="Inkling-2-Mini",
        config=native.CONFIG,
        init_adapter=tmp_path / "sft0",
        checkpoint=tmp_path / "base",
        chat_template=tmp_path / "template",
        lr=None,
        start_seed=None,
        device="cpu",
        steps=2,
        env_url=None,
        engine_url=None,
        protocol_mode="pi_bash",
        anchors=tmp_path / "anchors",
        output=tmp_path / "rl",
    )
    args.anchors.write_text("{}\n" * 8)
    args.chat_template.write_text("custom")
    events = []
    monkeypatch.setattr(transformers.AutoTokenizer, "from_pretrained", lambda *a, **k: SimpleNamespace())
    model = SimpleNamespace(
        save_pretrained=lambda path, selected_adapters: events.append(("save", path.name))
    )
    monkeypatch.setattr(native, "learner", lambda *a: (model, None))
    monkeypatch.setattr(native, "update", lambda *a: {})

    async def batch(self, *args):
        assert self.return_routed_experts and self.tokenizer.chat_template == "custom"
        assert self.model == "inkling2-mini-rl" and self.adapter is None
        events.append(("batch", self.weight_version))
        return [[Trajectory(TASK, [], 0, version=self.weight_version)]]

    def export(base, adapter, path):
        assert base == args.checkpoint and adapter == args.output / path.name
        assert path == root / adapter.name
        path.mkdir(parents=True)
        events.append(("export", path.name))

    async def post(self, url, body):
        assert url.endswith("/update_weights_from_disk")
        version = body["weight_version"]
        assert Path(body["model_path"]) == root / version
        assert (root / "step-000001").is_dir()  # still live until ACK
        events.append(("swap", version))
        return {"success": not (reject and version == "step-000002")}

    monkeypatch.setattr(RolloutClient, "batch", batch)
    monkeypatch.setattr(RolloutClient, "post", post)
    monkeypatch.setattr(inkling_export, "merge_export", export)
    with pytest.raises(ValueError, match="checkpointing"):
        asyncio.run(native.run(SimpleNamespace(**vars(args), grad_checkpointing=True)))
    if reject:
        with pytest.raises(RuntimeError, match="update_weights_from_disk"):
            asyncio.run(native.run(args))
    else:
        asyncio.run(native.run(args))
    assert events == [
        ("batch", "sft0"),
        ("save", "step-000001"),
        ("export", "step-000001"),
        ("swap", "step-000001"),
        ("batch", "step-000001"),
        ("save", "step-000002"),
        ("export", "step-000002"),
        ("swap", "step-000002"),
    ]
    assert (root / "step-000001").exists() == reject
    assert (root / "step-000002").is_dir()
    assert len(list(args.output.glob("*/metrics.json"))) == 2


@pytest.mark.parametrize("phase", ["sft", "rl"])
def test_runner_syntax(phase):
    runner = TRAINER / f"run_exp2_{phase}_inkling.sh"
    subprocess.run(["bash", "-n", str(runner)], check=True)
    for code in runner.read_text().split("<<'PY'")[1:]:
        compile(code.split("\n", 1)[1].split("\nPY\n", 1)[0], str(runner), "exec")


def test_sft_gate_counts_nonempty_conversations(tmp_path, monkeypatch):
    runner = TRAINER / "run_exp2_sft_inkling.sh"
    gate = runner.read_text().split("<<'PY'\n")[1].split("\nPY\n")[0]
    rows = tmp_path / "teacher"
    monkeypatch.setattr(sys, "argv", ["-", str(rows), "480"])
    row = '{"messages":[{"role":"assistant","content":"ok"}]}\n'
    rows.write_text(row * 479 + '\n{"messages":[]}\n')
    with pytest.raises(SystemExit, match="479"):
        exec(gate, {})
    rows.write_text(row * 480)
    exec(gate, {})


def test_pinned_server_capture_overrides(tmp_path, monkeypatch):
    """Run the exact CPU preflight on small source fixtures matching bba82113."""
    runner = TRAINER / "run_exp2_rl_inkling.sh"
    preflight = runner.read_text().split("<<'PY'\n")[1].split("\nPY\n")[0]
    ns = {}
    exec(preflight.split("\npatch(Path")[0], ns)
    root, dest = tmp_path / "srt", tmp_path / "out"
    dest.mkdir()
    (root / "models/inkling_common").mkdir(parents=True)
    (root / "state_capturer").mkdir()
    (root / "state_capturer/routed_experts.py").write_text(
        "num_layers = model_config.hf_text_config.num_hidden_layers\n"
    )
    (root / "models/inkling2.py").write_text("""
class Layer:
    def forward(self, pass_idx, x):
        mlp = self.mlp(x)
""")
    (root / "models/inkling_common/inkling2_moe.py").write_text("""
class Inkling2MoE(nn.Module):
    def forward(self, x):
        if self.fused:
            ids = x
            return self.experts._forward_sm120_lowm(ids)
        weights, ids = self.gate(x)
        return ids
""")
    ns["patch"](root, dest)
    calls = []
    cap = SimpleNamespace(capture=lambda visit, ids: calls.append((visit, ids)))
    monkeypatch.setitem(
        sys.modules,
        "sglang.srt.state_capturer.routed_experts",
        SimpleNamespace(get_global_experts_capturer=lambda: cap),
    )
    ns.update(nn=torch.nn, model_config=SimpleNamespace(hf_text_config=SimpleNamespace(num_layer_visits=6)))
    for file in dest.glob("*.py"):
        exec(file.read_text(), ns)
    layer = ns["Layer"]()
    layer.config = SimpleNamespace(loop_core_layers=range(1, 3), loop_config={"num_passes": 2})
    layer.mlp = ns["Inkling2MoE"]()
    layer.mlp.experts = SimpleNamespace(_forward_sm120_lowm=lambda ids: ids)
    layer.mlp.gate = lambda x: (None, x)
    for i, (layer.layer_id, pass_idx) in enumerate([(0, 0), (1, 0), (2, 0), (1, 1), (2, 1), (3, 0)]):
        layer.mlp.fused = i % 2
        layer.forward(pass_idx, 100 + i)
    assert calls == [(i, 100 + i) for i in range(ns["num_layers"])]
    (root / "models/inkling2.py").write_text("changed")
    with pytest.raises(RuntimeError, match="unexpected SGLang source"):
        ns["patch"](root, dest)
