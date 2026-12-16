"""Group-relative credit for actions taken from the same observed state."""

import hashlib
import json
from collections import defaultdict

import torch

from .async_grpo_engine import advantages


def anchor_hash(turn_idx, signature, observations):
    """Hash ordered tool results without call IDs, preserving indentation and exit status."""

    def digest(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    normalized = [text.replace("\r\n", "\n").rstrip("\n") for text in observations]
    return digest([turn_idx, signature, digest(normalized)])


def token_advantages(group, step_weight=0.5):
    """One suffix-aligned vector per attempt. Singletons retain episode credit."""
    if not 0 <= step_weight <= 1:
        raise ValueError("gigpo_step_weight must be in [0, 1]")
    vectors = [torch.zeros(len(t.mask), dtype=torch.float32) for t in group]
    active = [(t, vec) for t, vec in zip(group, vectors) if t.valid_for_loss and any(t.mask)]
    episode = advantages([t.reward for t, _ in active])
    anchors = defaultdict(list)
    for (trace, vec), ep in zip(active, episode, strict=True):
        if trace.task != active[0][0].task:
            raise ValueError("mixed tasks in GiGPO group")
        end = 0
        for turn, (start, stop, key) in enumerate(trace.turn_spans):
            if not (
                end <= start < stop <= len(trace.mask)
                and key
                and not any(trace.mask[end:start])
                and all(trace.mask[start:stop])
            ):
                raise ValueError("misaligned GiGPO turn span")
            anchors[turn, key].append((vec[start:stop], trace.reward, ep))
            end = stop
        if any(trace.mask[end:]):
            raise ValueError("missing GiGPO turn spans")

    for members in anchors.values():
        mean = sum(reward for _, reward, _ in members) / len(members)
        for span, reward, ep in members:
            step = reward - mean if len(members) > 1 else ep
            span.fill_((1 - step_weight) * ep + step_weight * step)
    return vectors
