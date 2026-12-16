"""Inkling-2-Mini R3. Routes are [flattened tokens, ordered MoE visits, top-k]."""

import base64
import binascii
from contextlib import contextmanager

import torch

NUM_EXPERTS = 128


def _validate(routes):
    if (
        routes.ndim != 3
        or min(routes.shape) < 1
        or routes.size(-1) > NUM_EXPERTS
        or routes.dtype not in (torch.int32, torch.int64)
    ):
        raise ValueError("expected nonempty integer [tokens, visits, top_k] routes")
    if (routes < 0).any() or (routes >= NUM_EXPERTS).any():
        raise ValueError("expert index outside [0, 128)")
    if (routes.sort(dim=-1).values.diff(dim=-1) == 0).any():
        raise ValueError("repeated expert within top_k")


def decode_routed_experts(b64_payload, *, num_tokens, num_layers, top_k=8) -> torch.Tensor:
    shape = (num_tokens, num_layers, top_k)
    if any(type(n) is not int or n <= 0 for n in shape) or top_k > NUM_EXPERTS:
        raise ValueError("invalid route dimensions")
    try:
        raw = base64.b64decode(b64_payload, validate=True)
    except (binascii.Error, TypeError) as exc:
        raise ValueError("invalid base64 routes") from exc
    if len(raw) != 4 * num_tokens * num_layers * top_k:
        raise ValueError("incorrect int32 route byte length")
    routes = torch.frombuffer(bytearray(raw), dtype=torch.int32).reshape(shape)
    _validate(routes)
    return routes


def encode_routed_experts(tensor) -> str:
    _validate(tensor)
    raw = tensor.to(device="cpu", dtype=torch.int32).contiguous().numpy().tobytes()
    return base64.b64encode(raw).decode("ascii")


@contextmanager
def replay_routed_experts(model, expert_indices, *, layer_attr="router"):
    """Replay one full forward, including repeated calls to the loop's shared gates.

    HF Inkling2LoopTopKRouter is named mlp.gate and returns (logits, weights, ids).
    Pass routes for every input token in execution order. Disable checkpointing:
    a backward recomputation outside this context would silently reroute tokens.
    """
    _validate(expert_indices)
    if model.training and getattr(model, "is_gradient_checkpointing", False):
        raise ValueError("disable gradient checkpointing for routing replay")
    routers = {
        m
        for name, m in model.named_modules()
        if name.split(".")[-1] == layer_attr
        or (layer_attr == "router" and type(m).__name__ == "Inkling2LoopTopKRouter")
    }
    tokens, visits, k = expert_indices.shape
    if not routers or len(routers) > visits:
        raise ValueError("router count incompatible with route visits")
    seen = set()
    visit = 0

    def replay(module, args, output):
        nonlocal visit
        if visit >= visits:
            raise ValueError("missing route for extra router visit")
        if not isinstance(output, tuple) or len(output) != 3:
            raise ValueError("expected router (logits, weights, indices)")
        logits, weights, indices = output
        if (
            logits.shape[-1] != NUM_EXPERTS
            or logits.numel() != tokens * NUM_EXPERTS
            or weights.shape != indices.shape
            or weights.shape != (*logits.shape[:-1], k)
        ):
            raise ValueError("router token, expert or top_k shape mismatch")
        ids = expert_indices[:, visit].to(device=logits.device, dtype=torch.long).reshape_as(indices)
        visit += 1
        seen.add(module)
        selected = logits.gather(-1, ids).float()
        return logits, selected.softmax(-1).to(weights.dtype), ids.to(indices.dtype).contiguous()

    hooks = []
    try:
        for router in routers:
            hooks.append(router.register_forward_hook(replay))
        yield
        if visit != visits or seen != routers:
            raise ValueError("incomplete router visit coverage")
    finally:
        for hook in hooks:
            hook.remove()
