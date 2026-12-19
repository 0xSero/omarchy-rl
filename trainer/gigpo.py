"""Group-relative credit for actions taken from the same observed state."""

import hashlib
import json
import re
from collections import defaultdict

import torch

from .async_grpo_engine import advantages

_UUID_RE = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_ISO_TS_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:(?:Z|[+-]\d{2}:?\d{2})\b|\b(?![.\dZ+-]))", re.ASCII)
_TMP_PATH_RE = re.compile(r"(?<![A-Za-z0-9_./-])(/tmp/(?:omarchy-pi-|tmp\.))[A-Za-z0-9_]{6,}")
_PID_RE = re.compile(r"(?i)(\bpid(?:[=:][ \t]*|[ \t]+))(?:[2-9]|[1-9]\d+)\b", re.ASCII)


def normalize_observation(text: str, *, normalize_ids: bool = False) -> str:
    text = text.replace("\r\n", "\n").rstrip("\n")
    text = _TMP_PATH_RE.sub(r"\1<TMP>", text)
    text = _PID_RE.sub(r"\1<PID>", text)
    if normalize_ids:
        text = _UUID_RE.sub("<UUID>", text)
        text = _ISO_TS_RE.sub("<TIMESTAMP>", text)
    return text


def anchor_hash(turn_idx, signature, observations, normalize: bool = True, normalize_ids: bool = False):
    """Hash ordered tool results without call IDs, preserving indentation and exit status."""
    if normalize:
        normalized = [normalize_observation(text, normalize_ids=normalize_ids) for text in observations]
    else:
        normalized = [text.replace("\r\n", "\n").rstrip("\n") for text in observations]
    obs_digest = hashlib.sha256(
        json.dumps(normalized, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return hashlib.sha256(
        json.dumps([turn_idx, signature, obs_digest], sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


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
