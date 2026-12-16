"""Offline R3 and bf16 sync contracts. Never launch the swap window."""

import asyncio
import base64
import hashlib
import json
import struct
import subprocess
from pathlib import Path

import httpx
import pytest
import torch
from peft import LoraConfig, PeftModel, get_peft_model
from safetensors.torch import load_file, save_file
from torch import nn

from trainer.inkling_export import merge_export
from trainer.preflight_mock import MockServer
from trainer.inkling_r3 import decode_routed_experts, encode_routed_experts, replay_routed_experts

RUNNER = Path(__file__).resolve().parents[1] / "trainer/run_step_a5_inkling.sh"


def test_wire_format():
    routes = torch.arange(128).view(8, 2, 8).transpose(0, 1)
    payload = encode_routed_experts(routes)
    assert base64.b64decode(payload) == struct.pack("<128i", *routes.flatten().tolist())
    result = decode_routed_experts(payload, num_tokens=2, num_layers=8)
    assert result.dtype == torch.int32 and torch.equal(result, routes)


@pytest.mark.parametrize("payload", ["!", "", "AA==", "AAAA" * 12, "AAAA" * 11 + "!"])
def test_bad_payload(payload):
    with pytest.raises(ValueError):
        decode_routed_experts(payload, num_tokens=1, num_layers=1)


@pytest.mark.parametrize("value", [-1, 128, 2**31 - 1])
def test_out_of_bounds(value):
    with pytest.raises(ValueError):
        decode_routed_experts(base64.b64encode(struct.pack("<i", value)), num_tokens=1, num_layers=1, top_k=1)
    with pytest.raises(ValueError):
        encode_routed_experts(torch.tensor([[[value]]]))


@pytest.mark.parametrize(
    "routes",
    [
        torch.zeros(1, 1, 8),
        torch.ones(8, dtype=torch.long),
        torch.tensor([[[2**32]]]),
        torch.tensor([[[1, 1]]]),
    ],
)
def test_invalid_routes(routes):
    with pytest.raises(ValueError):
        encode_routed_experts(routes)


class Router(nn.Module):
    def forward(self, logits):
        scores, indices = logits.topk(8)
        return logits, scores.softmax(-1), indices


def test_replay_loop_and_gradients():
    model = nn.Module()
    model.gate = Router()
    x = (torch.arange(128, dtype=torch.float32) / 10).repeat(2, 1).requires_grad_()
    routes = torch.arange(32, dtype=torch.int32).reshape(2, 2, 8).flip(-1)
    before = model.gate(x)[2]
    with replay_routed_experts(model, routes, layer_attr="gate"):
        for expected in routes.unbind(1):
            logits, weights, ids = model.gate(x)
            assert logits is x and torch.equal(ids, expected)
            assert not torch.equal(before, ids)
            torch.testing.assert_close(weights, x.gather(1, expected.long()).softmax(-1))
            weights[:, 0].sum().backward()
    assert torch.equal(before, model.gate(x)[2])
    selected = torch.zeros_like(x, dtype=torch.bool).scatter_(1, routes.long().flatten(1), True)
    assert torch.isfinite(x.grad).all() and torch.equal(x.grad.ne(0), selected)


def test_replay_cleanup_and_alignment():
    model = nn.Module()
    routes = torch.arange(8).view(1, 1, 8)
    with pytest.raises(ValueError):
        with replay_routed_experts(model, routes):
            pass
    model.router = Router()
    x = torch.arange(128.0).view(1, -1)
    with pytest.raises(ValueError):
        with replay_routed_experts(model, routes):
            model.router(x.expand(2, -1))
    with pytest.raises(ValueError):
        with replay_routed_experts(model, routes.repeat(1, 2, 1)):
            model.router(x)
    assert model.router(x)[2].min() == 120


class Projections(nn.Module):
    def __init__(self):
        super().__init__()
        self.q_proj = nn.Linear(4, 3, bias=False)
        self.v_proj = nn.Linear(4, 3, bias=False)

    def forward(self, x):
        return torch.cat([self.q_proj(x), self.v_proj(x)], dim=-1)


@pytest.fixture
def checkpoint(tmp_path):
    base, adapter = tmp_path / "base", tmp_path / "adapter"
    base.mkdir()
    model = Projections()
    with torch.no_grad():
        for param in model.parameters():
            param.copy_(torch.arange(12).reshape(3, 4) / 16)
    for name, weight in model.state_dict().items():
        save_file(
            {name: weight.bfloat16(), name + ".aux": torch.arange(3)},
            base / (name + ".safetensors"),
            metadata={"format": "pt"},
        )
    (base / "chat_template.jinja").write_text("template")
    policy = get_peft_model(model, LoraConfig(r=2, lora_alpha=3, target_modules=["q_proj", "v_proj"]))
    with torch.no_grad():
        for param in policy.parameters():
            if param.requires_grad:
                param.copy_((torch.arange(param.numel()).reshape_as(param) - 2) / 17)
    policy.save_pretrained(adapter)
    return base, adapter, tmp_path / "merged", policy


def test_export_peft(checkpoint):
    base, adapter, out, policy = checkpoint
    assert isinstance(policy, PeftModel)
    original = {p: p.read_bytes() for p in base.iterdir()}
    manifest = merge_export(base, adapter, out)
    assert json.loads((out / "export_manifest.json").read_text()) == manifest
    assert (out / "chat_template.jinja").read_text() == "template"
    expected = policy.eval()(torch.eye(4)).detach().T.bfloat16()
    assert len(manifest["patched"]) == 2
    for name, target in zip(["q_proj.weight", "v_proj.weight"], expected.chunk(2)):
        shard = name + ".safetensors"
        before, after = load_file(base / shard), load_file(out / shard)
        assert torch.equal(after[name + ".aux"], before[name + ".aux"])
        assert after[name].dtype == torch.bfloat16 and torch.equal(after[name], target)
        delta = (target.float() - before[name].float()).abs()
        stats = manifest["patched"][name]
        assert stats["max_abs_delta"] == delta.max().item() > 0
        assert stats["mean_abs_delta"] == delta.mean().item()
        assert stats["sha256"] == hashlib.sha256(target.contiguous().view(torch.uint8).numpy()).hexdigest()
        assert manifest["shards"][shard] == hashlib.sha256((out / shard).read_bytes()).hexdigest()
    assert original == {p: p.read_bytes() for p in base.iterdir()}


def test_inkling_mapping(checkpoint):
    base, adapter, out, _ = checkpoint
    path = adapter / "adapter_model.safetensors"
    prefix = "model.language_model.layers.22.self_attn."
    mapping = {}
    state, tensors = {}, {}
    for kind, key in [("q", "wq_du"), ("v", "wv_dv")]:
        name = prefix + kind + "_proj.linear"
        target = f"model.llm.layers.22.attn.{key}.weight"
        mapping[name] = [target, "same"]
        tensors[target] = torch.zeros(3, 4, dtype=torch.bfloat16)
        for side, shape in [("A", (2, 4)), ("B", (3, 2))]:
            tensors_key = f"base_model.model.{name}.lora_{side}.weight"
            state[tensors_key] = torch.ones(shape)
    save_file(state, path)
    save_file(tensors, base / "model-00001-of-00001.safetensors")
    (adapter / "adapter_config.json").write_text(
        json.dumps(dict(r=2, lora_alpha=3, target_modules=list(mapping)))
    )
    spec = adapter / "map.json"
    spec.write_text(json.dumps(mapping))
    manifest = merge_export(base, adapter, out, key_map=spec)
    assert set(manifest["patched"]) == {v[0] for v in mapping.values()}
    assert all(v["mean_abs_delta"] == 3 for v in manifest["patched"].values())


@pytest.mark.parametrize(
    "fault",
    [
        "pair",
        "module",
        "nan",
        "shape",
        "rank",
        "unknown",
        "unmapped",
        "transpose",
        "alias",
        "missing_key",
        "in_place",
    ],
)
def test_reject_bad_merge(checkpoint, fault):
    base, adapter, out, _ = checkpoint
    original = {p: p.read_bytes() for p in base.iterdir()}
    path = adapter / "adapter_model.safetensors"
    state = load_file(path)
    name = next(k for k in state if "q_proj.lora_A" in k)
    mapping = dict(q_proj="q_proj.weight", v_proj="v_proj.weight")
    if fault == "pair":
        del state[name]
    elif fault == "module":
        state = {k: v for k, v in state.items() if "q_proj" not in k}
    elif fault == "nan":
        state[name][0, 0] = torch.nan
    elif fault == "shape":
        state[name] = state[name][:, :-1].contiguous()
    elif fault == "rank":
        state[name] = state[name][:1]
    elif fault == "unknown":
        state["unmapped"] = torch.ones(1)
    elif fault == "unmapped":
        del mapping["q_proj"]
    elif fault == "transpose":
        mapping["q_proj"] = ["q_proj.weight", "transpose"]
    elif fault == "alias":
        mapping["q_proj"] = "v_proj.weight"
    elif fault == "missing_key":
        mapping["q_proj"] = "missing.weight"
    else:
        out = base
    save_file(state, path)
    with pytest.raises(ValueError):
        merge_export(base, adapter, out, key_map=mapping)
    assert original == {p: p.read_bytes() for p in base.iterdir()}
    assert out == base or not out.exists()


def test_swap_script():
    subprocess.run(["bash", "-n", str(RUNNER)], check=True)


def test_replay_hf_gate_and_checkpoint_guard():
    model = nn.Module()
    model.gate = type("Inkling2LoopTopKRouter", (Router,), {})()
    x = torch.arange(128.0).view(1, -1)
    ids = torch.arange(8).view(1, 1, 8)
    with replay_routed_experts(model, ids):
        assert torch.equal(model.gate(x)[2], ids[:, 0])
    model.is_gradient_checkpointing = True
    with pytest.raises(ValueError, match="checkpointing"):
        with replay_routed_experts(model, ids):
            model.gate(x)


@pytest.mark.parametrize("fault", [None, "no_change", "rollback_drift", "rejected", "wrong_version"])
def test_canary_protocol(fault):
    # Only the client coroutine, with an in-memory HTTP transport. Never run shell or main.
    scripts = [part.split("\nPY\n", 1)[0] for part in RUNNER.read_text().split("<<'PY'\n")[1:]]
    assert len(scripts) == 2
    for script in scripts:
        compile(script, str(RUNNER), "exec")
    ns = {}
    exec(scripts[1].split("async def main():")[0], ns)
    server = MockServer()
    server.version = "ink-base"
    loads = []
    report = {"passed": False, "sync": "relaunch"}

    async def handle(req):
        assert req.headers["authorization"] == "Bearer fixture"
        if req.url.path == "/update_weights_from_disk":
            body = json.loads(req.content)
            assert body["flush_cache"] is True
            loads.append((body["model_path"], body["weight_version"]))
            if fault == "rejected" and len(loads) == 1:
                return httpx.Response(200, json={"success": False})
            server.version = body["weight_version"]
            if fault == "wrong_version" and len(loads) == 1:
                server.version = "stale"
            return httpx.Response(200, json={"success": True})
        assert req.url.path == "/generate"
        result = (await server.handle(req)).json()
        if (len(loads) == 1 and fault != "no_change") or (len(loads) == 2 and fault == "rollback_drift"):
            result["meta_info"]["input_token_logprobs"][-1][0] -= 0.3
        return httpx.Response(200, json=result)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as http:
            client = ns["RolloutClient"](http, server, "http://env", "http://engine", admin_api_key="fixture")
            await ns["canary"](client, [[1, 2, 3]], report)

    if fault:
        with pytest.raises((ValueError, RuntimeError)):
            asyncio.run(run())
        assert not report["passed"] and report["sync"] == "relaunch"
    else:
        asyncio.run(run())
        assert report["passed"] and report["sync"] == "update_weights_from_disk"
    assert loads == [("/canary", "ink-canary"), ("/model", "ink-restored")]


def test_missing_regex_target(checkpoint):
    base, adapter, out, _ = checkpoint
    (adapter / "adapter_config.json").write_text(
        json.dumps(dict(r=2, lora_alpha=3, target_modules="[qv]_proj"))
    )
    path = adapter / "adapter_model.safetensors"
    save_file({k: v for k, v in load_file(path).items() if "q_proj" in k}, path)
    with pytest.raises(ValueError, match="target"):
        merge_export(base, adapter, out)
    assert not out.exists()


def test_canary_export(tmp_path):
    base = tmp_path / "model"
    base.mkdir()
    shard = base / "model-00001-of-00001.safetensors"
    packed = torch.arange(64, dtype=torch.uint8)
    weights = {
        f"model.llm.layers.22.attn.{proj}.weight": torch.zeros(4, 6, dtype=torch.bfloat16)
        for proj in ("wq_du", "wv_dv")
    }
    save_file(dict(weights, packed=packed), shard)
    before = shard.read_bytes()
    script = RUNNER.read_text().split("<<'PY'\n")[1].split("\nPY\n")[0]
    for folder in ("model", "scratch", "out"):
        (tmp_path / folder).mkdir(exist_ok=True)
        script = script.replace(f'"/{folder}', f'"{tmp_path}/{folder}')
    with torch.random.fork_rng(devices=[]):
        exec(script, {})
    report = json.loads((tmp_path / "out/export_manifest.json").read_text())
    assert set(report["patched"]) == set(weights)
    assert shard.read_bytes() == before
    after = load_file(tmp_path / "scratch/canary" / shard.name)
    assert torch.equal(after["packed"], packed)
    assert all(after[k].abs().max() > 0 for k in weights)


@pytest.mark.parametrize("eos, expected", [(200006, [200000, 200010]), (124900, [200000, 200010, 200001])])
def test_inkling_samples_its_own_header(eos, expected):
    from trainer.chat import render

    class Template:
        eos_token_id = eos

        def apply_chat_template(self, messages, *, add_generation_prompt, **kwargs):
            return [200000, 200010] + ([200001] if add_generation_prompt else [])

    assert render(Template(), [], []) == expected
    assert render(Template(), [], [], prompt=False) == [200000, 200010]


@pytest.mark.parametrize("actual, expected", [([], "end"), ([42], "42")])
def test_prompt_first_difference(actual, expected):
    from trainer.preflight_sglang_lora import check_prompt

    with pytest.raises(ValueError, match=rf"S1/0 prompt mismatch at token 1: server={expected} learner=200001"):
        check_prompt("S1/0", [200010] + actual, [200010, 200001])
