"""CPU checks for pre-action anchors, masked credit and native optimization."""

import asyncio
import math
import time

import httpx
import pytest
import torch

from trainer.async_grpo_engine import MASKED_FAILURE_REASONS, RolloutClient, Trajectory, policy_loss
from trainer.curriculum import Curriculum, Task
from trainer.gigpo import anchor_hash, normalize_observation, token_advantages
from trainer.native import update
from trainer.test_trainer import Server, Tiny, Tokenizer


def test_anchor_identity():
    call = {"name": "bash", "arguments": {"command": "cat file"}}
    key = anchor_hash(1, call, ["EXIT=0\r\n  a\n"])
    assert key == anchor_hash(1, dict(reversed(list(call.items()))), ["EXIT=0\n  a"])
    assert key != anchor_hash(2, call, ["EXIT=0\n  a"])
    assert key != anchor_hash(1, call, ["EXIT=1\n  a"])
    assert key != anchor_hash(1, call, ["EXIT=0\na"])
    assert key != anchor_hash(1, {"name": "write_file"}, ["EXIT=0\n  a"])


def group(task):
    # Three attempts share a read, then choose different edits. A fourth reads another file.
    result = []
    for i, reward in enumerate([1.0, 0.0, 0.0, 1.0]):
        trace = Trajectory(task, [1], 1, reward=reward)
        for turn, (command, ids) in enumerate(
            [
                ("reset", [2 if i < 3 else 3]),
                ("cat a" if i < 3 else "cat b", [i + 1, 6]),
                (f"edit {i}", [7]),
            ]
        ):
            if turn:
                trace.append([4, 5])
            start = len(trace.mask)
            trace.append(ids, [-math.log(8)] * len(ids))
            trace.turn_spans.append((start, len(trace.mask), anchor_hash(turn, command, ["EXIT=0"])))
        result.append(trace)
    return result


def test_shared_prefix_and_singleton_fallback():
    traces = group(Task("f", 100000, 1))
    steps = torch.stack(token_advantages(traces, 1))
    episode = torch.tensor([0.5, -0.5, -0.5, 0.5])
    torch.testing.assert_close(steps[:, 0], episode)
    torch.testing.assert_close(steps[:, 3], torch.tensor([2 / 3, -1 / 3, -1 / 3, 0.5]))
    assert steps[:3, 3].sum().abs() < 1e-6
    assert torch.equal(steps[:, 3], steps[:, 4])
    torch.testing.assert_close(steps[:, -1], episode)
    assert not steps[:, [1, 2, 5, 6]].any()
    base = torch.stack(token_advantages(traces, 0))
    torch.testing.assert_close(base, episode[:, None] * torch.tensor(traces[0].mask))
    torch.testing.assert_close(torch.stack(token_advantages(traces)), (base + steps) / 2)


@pytest.mark.parametrize("reason", [*MASKED_FAILURE_REASONS, "empty"])
def test_failed_attempt_cannot_move_either_mean(reason):
    task = Task("f", 100000, 1)
    traces = group(task)
    extra = group(task)[0]
    extra.turn_spans.clear()
    if reason == "empty":
        extra.mask = [0] * len(extra.mask)
    else:
        extra.fail(reason)
        extra.reward = float("nan")
    expected = token_advantages(traces)
    actual = token_advantages([extra, *traces])
    assert not actual[0].any()
    torch.testing.assert_close(actual[1:], expected)


@pytest.mark.parametrize("weight", [-0.01, 1.01, float("nan")])
def test_bad_weight(weight):
    with pytest.raises(ValueError):
        token_advantages(group(Task("f", 100000, 1)), weight)


@pytest.mark.parametrize("span", [(0, 3, "a"), (4, 5, "a"), (3, 9, "a"), (0, 1, "a")])
def test_spans_must_cover_actions_exactly_once(span):
    traces = group(Task("f", 100000, 1))
    traces[0].turn_spans[1] = span
    with pytest.raises(ValueError):
        token_advantages(traces)


@pytest.mark.parametrize("algorithm", ["dr_grpo", "dapo", "cispo"])
def test_scalar_and_vector_loss(algorithm):
    def evaluate(adv):
        x = torch.tensor([-1.0, -2.0, -3.0], requires_grad=True)
        loss, stats = policy_loss(x, x.detach(), [1, 0, 1], adv, denominator=2, algorithm=algorithm)
        loss.backward()
        return loss.item(), stats, x.grad

    scalar = evaluate(0.5)
    same = evaluate([0.5, float("nan"), 0.5])
    assert same[:2] == scalar[:2] and torch.equal(same[2], scalar[2])
    torch.testing.assert_close(evaluate([0.5, 0.0, -0.25])[2], torch.tensor([-0.25, 0.0, 0.125]))
    with pytest.raises(ValueError):
        evaluate([1.0, 2.0])


def test_rollout_spans_legacy():
    async def episode(enabled):
        async with httpx.AsyncClient(transport=httpx.MockTransport(Server())) as http:
            client = RolloutClient(
                http,
                Tokenizer(),
                "http://env",
                "http://engine",
                protocol_mode="legacy_json",
                record_turns=enabled,
            )
            return await client.episode(Task("f", 100000, 1))

    trace = asyncio.run(episode(True))
    assert trace.turn_spans == [
        (0, 2, anchor_hash(0, "reset", ["repair"])),
        (5, 6, anchor_hash(1, {"name": "bash", "arguments": {"command": "pwd"}}, ["file contents"])),
    ]
    baseline = asyncio.run(episode(False))
    assert baseline.turn_spans == [] and baseline.ids == trace.ids and baseline.mask == trace.mask


def test_native_update():
    batch = [group(task) for task in Curriculum(["f"]).batch(2)]
    for traces in batch:
        traces.append(group(traces[0].task)[0].fail("timeout"))
    anchor = dict(prompt_ids=[7], completion_ids=[5], seed=200000, split="train")

    def train(**options):
        model = Tiny()
        opt = torch.optim.SGD(model.parameters(), lr=0.1)
        info = update(model, opt, batch, anchor, dict(groups=2, k=5, **options))
        assert info["masked_failures"] == 2 and info["policy_tokens"] == 32
        assert info["policy_grad_norm"] > 0 and info["anchor_grad_norm"] > 0
        return model.weight.detach()

    default = train()
    assert torch.equal(default, train(advantage_mode="grpo"))
    assert torch.equal(default, train(advantage_mode="gigpo", gigpo_step_weight=0))
    blended = train(advantage_mode="gigpo")
    assert not torch.equal(default, blended)
    torch.testing.assert_close(blended, (default + train(advantage_mode="gigpo", gigpo_step_weight=1)) / 2)
    with pytest.raises(ValueError):
        train(advantage_mode="typo")


def test_pi_pre_action_span_and_natural_stop():
    from trainer.preflight_mock import MockServer

    async def episode():
        server = MockServer()
        async with httpx.AsyncClient(transport=httpx.MockTransport(server.handle)) as http:
            client = RolloutClient(http, server, "http://env", "http://engine", record_turns=True)
            return await client.episode(Task("f", 100000, 1))

    trace = asyncio.run(episode())
    pwd = {"name": "bash", "arguments": {"command": "pwd"}}
    assert trace.reward == 1 and trace.mask == [1, 1, 0, 0, 1, 1]
    assert trace.turn_spans == [
        (0, 2, anchor_hash(0, "reset", ["", "inspect"])),
        (4, 6, anchor_hash(1, [pwd], ["EXIT=0"])),
    ]


def test_anchor_normalizes_volatile_tokens():
    call = {"name": "bash", "arguments": {"command": "status"}}
    a = (
        "EXIT=0\n"
        "  pid=1234 pid: 2 PID 567\n"
        "  dir=/tmp/omarchy-pi-abcdef12/work file=/tmp/tmp.Ab12Cd34Ef.log\n"
    )
    b = (
        "EXIT=0\n"
        "  pid=5678 pid: 99 PID 42\n"
        "  dir=/tmp/omarchy-pi-xyz98765/work file=/tmp/tmp.Zx98Yw76Vu.log\n"
    )
    assert normalize_observation(a) == normalize_observation(b)
    assert anchor_hash(1, call, [a]) == anchor_hash(1, call, [b])
    assert anchor_hash(1, call, [a], normalize=False) != anchor_hash(1, call, [b], normalize=False)
    assert anchor_hash(1, call, ["EXIT=0\n  pid=12"]) != anchor_hash(1, call, ["EXIT=1\n  pid=12"])
    assert anchor_hash(1, call, ["EXIT=0\n  pid=12"]) != anchor_hash(1, call, ["EXIT=0\npid=12"])
    assert anchor_hash(1, call, ["pid=0"]) != anchor_hash(1, call, ["pid=1"])
    assert anchor_hash(1, call, ["pid=0"]) != anchor_hash(1, call, ["pid=2"])
    assert anchor_hash(1, call, ["pid=1"]) != anchor_hash(1, call, ["pid=2"])
    assert anchor_hash(1, call, ["rapid=123"]) != anchor_hash(1, call, ["rapid=456"])
    assert anchor_hash(1, call, ["/tmp/tmpwatch"]) != anchor_hash(1, call, ["/tmp/tmpfile"])
    assert anchor_hash(1, call, ["/tmp/tmpdir-alpha"]) != anchor_hash(1, call, ["/tmp/tmpdir-beta"])
    assert anchor_hash(1, call, ["/foo/tmp/omarchy-pi-abcdef12"]) != anchor_hash(1, call, ["/foo/tmp/omarchy-pi-xyz98765"])
    assert anchor_hash(1, call, ["/tmp/tmp.Ab_12Cd_34"]) == anchor_hash(1, call, ["/tmp/tmp.Zx_98Yw_76"])
    assert normalize_observation("pid=\u0662\u0663") == "pid=\u0662\u0663"
    assert normalize_observation("2026-12-19T12:00:00Z9", normalize_ids=True) == "2026-12-19T12:00:00Z9"
    assert normalize_observation("2026-12-19T12:00:009", normalize_ids=True) == "2026-12-19T12:00:009"
    assert normalize_observation("2026-12-19T12:00:00.123Z9", normalize_ids=True) == "2026-12-19T12:00:00.123Z9"
    assert normalize_observation("2026-12-19T12:00:00.5+02:009", normalize_ids=True) == "2026-12-19T12:00:00.5+02:009"
    assert normalize_observation("2026-12-19T12:00:00.", normalize_ids=True) == "2026-12-19T12:00:00."
    for kept in ("2026-12-19T12:00:00z", "2026-12-19T12:00:00foo", "2026-12-19T12:00:00_v2"):
        assert normalize_observation(kept, normalize_ids=True) == kept
    for norm in ("2026-12-19T12:00:00Z", "2026-12-19T12:00:00+02:00", "2026-12-19T12:00:00"):
        assert normalize_observation(norm, normalize_ids=True) == "<TIMESTAMP>"
    assert normalize_observation("2026-12-19T12:00:00Z.", normalize_ids=True) == "<TIMESTAMP>."

    uuid_a = "UUID=123e4567-e89b-12d3-a456-426614174000"
    uuid_b = "UUID=ABCDEF01-2345-6789-ABCD-EF0123456789"
    ts_a = "notAfter=2026-12-19T12:00:00Z started=2026-12-19 12:00:00"
    ts_b = "notAfter=2025-01-02T03:04:05.678+02:00 started=2024-06-07 08:09:10"
    assert anchor_hash(1, call, [uuid_a]) != anchor_hash(1, call, [uuid_b])
    assert anchor_hash(1, call, [ts_a]) != anchor_hash(1, call, [ts_b])
    assert anchor_hash(1, call, [uuid_a], normalize_ids=True) == anchor_hash(1, call, [uuid_b], normalize_ids=True)
    assert anchor_hash(1, call, [ts_a], normalize_ids=True) == anchor_hash(1, call, [ts_b], normalize_ids=True)
    assert normalize_observation(f"{uuid_a}\n{ts_a}", normalize_ids=True) == normalize_observation(
        f"{uuid_b}\n{ts_b}", normalize_ids=True
    )
    assert anchor_hash(1, call, [uuid_a], normalize=False, normalize_ids=True) != anchor_hash(
        1, call, [uuid_b], normalize=False, normalize_ids=True
    )


def test_normalize_observation_pid_redos_guard():
    for sample in ("pid" + " " * 8000 + "x", "pid=" + " " * 8000 + "x", "pid" + " " * 8000 + "1234"):
        start = time.perf_counter()
        normalize_observation(sample)
        assert time.perf_counter() - start < 0.1
