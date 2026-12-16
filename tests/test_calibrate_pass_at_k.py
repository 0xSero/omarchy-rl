"""Step B wire and selection checks. No external servers, containers or model weights."""

import asyncio
import json
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from trainer import calibrate_pass_at_k as calibration
from trainer.async_grpo_engine import SAMPLING, PolicyVersionError, attempt_seed
from trainer.preflight_mock import MockServer

FIRST = "cli_compat_shim"
SECOND = "editor_file_return"
THIRD = "restraint_triage_gym"


def run(tmp_path, *options):
    out = tmp_path / "tasks.jsonl"
    calibration.main(["--mock", "--out", str(out), "--families", FIRST, *options])
    rows = [json.loads(line) for line in out.read_text().splitlines()]
    summary = json.loads(Path(str(out) + ".summary.json").read_text())
    return rows, summary


def intercept(monkeypatch, hook):
    original = MockServer.handle

    async def handle(self, request):
        response = await original(self, request)
        assert response.is_success
        reply = response.json()
        status = hook(request.url.path, json.loads(request.content), reply)
        return httpx.Response(status or 200, json=reply)

    monkeypatch.setattr(MockServer, "handle", handle)


@pytest.mark.parametrize(
    "model,served,adapter",
    [
        ("LFM3-1.7B", "lfm3-1.7b-rl", "sft0"),
        ("Inkling-2-Mini", "inkling2-mini-rl", None),
    ],
)
def test_multifamily_pi_wire_and_escalation(tmp_path, monkeypatch, model, served, adapter):
    resets, prompts, samples, turns, closes = [], [], [], [], []

    def check(path, body, reply):
        if path == "/episodes/reset":
            assert body["mode"] == "pi_bash"
            resets.append(body["seed"])
        elif path == "/v1/chat/completions":
            assert body["model"] == served and body["return_prompt_token_ids"]
            assert "expect_no_mutation" not in str(body)
            reply["choices"][0]["prompt_token_ids"] = [0, 123]
            prompts.append(body)
        elif path == "/generate":
            assert body.get("lora_path") == adapter
            assert body["input_ids"][:2] == [0, 123]
            params = body["sampling_params"]
            assert all(params[k] == v for k, v in SAMPLING.items())
            assert params["max_new_tokens"] == 4096
            if len(body["input_ids"]) == 2:
                samples.append(params["sampling_seed"])
        elif path.endswith("/turn"):
            turns.append(body["finish_reason"])
        elif path.endswith("/close"):
            closes.append(path)
        else:
            pytest.fail(path)

    intercept(monkeypatch, check)
    options = ["--lora-path", adapter] if adapter else []
    rows, summary = run(
        tmp_path,
        "--model",
        model,
        "--families",
        f"{FIRST},{SECOND}",
        "--seeds-per-family",
        "2",
        "--workers",
        "3",
        *options,
    )
    seeds = [900000, 900001] * 2 + [900002, 900003] * 2
    assert [r["seed"] for r in rows] == seeds
    assert [r["tier"] for r in rows] == [1, 1, 2, 2] * 2
    assert resets == [s for s in seeds for _ in range(8)]
    assert samples == [attempt_seed(s, i) for s in seeds for i in range(8)]
    assert len(closes) == len(prompts) == 64
    assert turns == ["tool_calls", "stop"] * 64
    for row in rows:
        assert row["lora_path"] == adapter
        assert row["weight_versions"] == [adapter or "default"]
        assert row["successes"] == row["valid_attempts"] == 8
        assert row["turns"] == [2] * 8 and row["action_tokens"] == [4] * 8
        assert row["terminations"] == ["stop"] * 8
    assert summary["saturated_families"] == [FIRST, SECOND]
    assert not summary["selected_tasks"] and summary["infra_gate_passed"]
    assert all(f["escalated"] for f in summary["families"].values())


def outcomes(monkeypatch, rewards):
    rewards = iter(rewards)

    def respond(path, body, reply):
        if path.endswith("/turn") and reply["done"]:
            reward = next(rewards)
            if reward is None:
                return 503
            reply["reward"] = reward

    intercept(monkeypatch, respond)


def test_pools_at_threshold_and_after_escalation(tmp_path, monkeypatch):
    mixed = [1] + [0] * 7
    # A at .75 stays at t1, B zero, C saturated t1 but usable t2.
    outcomes(monkeypatch, mixed * 3 + [0] * 8 + [0] * 32 + [1] * 32 + mixed + [0] * 24)
    _, summary = run(tmp_path, "--families", f"{FIRST},{SECOND},{THIRD}", "--seeds-per-family", "4")
    assert summary["selected_families"] == [FIRST, THIRD]
    assert summary["zero_families"] == [SECOND]
    assert not summary["saturated_families"]
    assert summary["families"][FIRST]["pass_at_k"] == 0.75
    assert not summary["families"][FIRST]["escalated"]
    assert summary["families"][THIRD]["tiers"]["1"]["pass_at_k"] == 1
    assert summary["families"][THIRD]["pass_at_k"] == 0.25
    assert summary["selected_tasks"] == [
        *[dict(env_family=FIRST, seed=s, tier=1) for s in range(900000, 900003)],
        dict(env_family=THIRD, seed=900008, tier=2),
    ]


def test_masks_excluded_from_rewards_and_selection(tmp_path, monkeypatch):
    outcomes(monkeypatch, [1] + [0] * 6 + [None] + [1] + [0] * 5 + [None] * 2 + [None] * 8)
    rows, summary = run(tmp_path, "--tiers", "1", "--seeds-per-family", "3")
    assert rows[0]["pass_at_1"] == 1 / 7
    assert rows[0]["failure_reasons"] == {"ok": 7, "transport_error": 1}
    assert [r["masked_attempts"] for r in rows] == [1, 2, 8]
    assert rows[2]["pass_at_1"] is None and rows[2]["pass_at_k"] == 0
    assert summary["families"][FIRST]["pass_at_1"] == 2 / 13
    assert summary["families"][FIRST]["pass_at_k"] == 1
    assert summary["selected_tasks"] == [dict(env_family=FIRST, tier=1, seed=900000)]
    assert summary["overall_infra_masked_rate"] == 11 / 24
    assert not summary["infra_gate_passed"]


def test_exact_infra_limit_passes(tmp_path, monkeypatch):
    outcomes(monkeypatch, [None] + [0] * 49)
    _, summary = run(tmp_path, "--k", "5", "--seeds-per-family", "10")
    assert summary["overall_infra_masked_rate"] == 0.02
    assert summary["infra_gate_passed"]


def test_no_evidence_is_not_zero(tmp_path):
    rows, summary = run(tmp_path, "--max-turns", "1", "--seeds-per-family", "1")
    assert rows[0]["failure_reasons"] == {"truncated": 8}
    assert not summary["zero_families"]
    assert summary["overall_truncated_rate"] == 1.0
    assert summary["overall_infra_masked_rate"] == 0.0
    assert summary["infra_gate_passed"]
    assert summary["families"][FIRST]["pass_at_k"] is None


def test_healthy_mutation_requires_evidence(tmp_path, monkeypatch):
    observations = iter([True, False, False, None])

    def respond(path, body, reply):
        if path.endswith("/turn") and reply["done"]:
            reply.update(reward=0, unwanted_mutation=next(observations))

    intercept(monkeypatch, respond)
    rows, summary = run(
        tmp_path, "--families", THIRD, "--seeds", "900005:900006", "--seeds-per-family", "1", "--k", "4"
    )
    assert rows[0]["expect_no_mutation"] is True
    stats = summary["families"][THIRD]
    assert stats["healthy_valid_attempts"] == 4 and stats["healthy_observations"] == 3
    assert stats["healthy_false_mutation_rate"] == 1 / 3


@pytest.mark.parametrize(
    "seeds",
    ["899999:900010", "10000:99999", "900010:900000", "900000:900007", "900000:", "bad", "900000:900008:1"],
)
def test_invalid_ranges_rejected_before_rollouts(tmp_path, seeds):
    with pytest.raises(SystemExit) as exc:
        run(tmp_path, "--seeds", seeds)
    assert exc.value.code == 2 and not list(tmp_path.iterdir())


@pytest.mark.parametrize("change", ["missing", "within", "between"])
def test_version_failure_aborts_calibration(tmp_path, monkeypatch, change):
    calls = 0

    def change_version(path, body, reply):
        nonlocal calls
        if path == "/generate":
            calls += 1
            meta = reply["meta_info"]
            if change == "missing":
                del meta["weight_version"]
            elif calls >= (2 if change == "within" else 3):
                meta["weight_version"] = meta["weight_versions"][0]["version"] = "new"

    intercept(monkeypatch, change_version)
    with pytest.raises(PolicyVersionError):
        run(tmp_path, "--seeds-per-family", "1")
    assert not (tmp_path / "tasks.jsonl.summary.json").exists()


def test_all_tracks_registry_growth_and_limits_workers(tmp_path, monkeypatch):
    registry = calibration.discover_envs()
    registry.update({f"extra{i}": registry[FIRST] for i in range(3)})
    monkeypatch.setattr(calibration, "discover_envs", lambda: registry)
    active = peak = 0
    original = MockServer.handle

    async def bounded(self, request):
        nonlocal active, peak
        if request.url.path == "/episodes/reset":
            active += 1
            peak = max(active, peak)
            await asyncio.sleep(0)
        elif request.url.path.endswith("/close"):
            active -= 1
        return await original(self, request)

    monkeypatch.setattr(MockServer, "handle", bounded)
    rows, summary = run(tmp_path, "--families", "all", "--tiers", "1", "--k", "1", "--workers", "3")
    assert set(summary["families"]) == set(registry)
    assert len({r["seed"] for r in rows}) == len(registry) * 8
    assert peak == 3 and active == 0
