"""Unit tests for trainer/eval_paired_gate.py (Step C2 SFT & Step C5 RL promotion gates)."""

import json
import pytest

from trainer.eval_paired_gate import (
    audit_rl_steps,
    evaluate_rl_gate,
    evaluate_sft_gate,
    main,
    mcnemar_exact,
    paired_bootstrap_ci,
)


def _dev_rows(scores, *, parse_ok=True, stop_ok=True, healthy_mut_indices=()):
    rows = []
    for i, s in enumerate(scores):
        healthy = i % 5 == 0
        rows.append(
            {
                "task_id": f"t-{i:03d}",
                "pass_at_1": s,
                "expect_no_mutation": healthy,
                "unwanted_mutation": i in healthy_mut_indices,
                "tool_parse_ok": parse_ok,
                "natural_stop": stop_ok,
            }
        )
    return rows


def _frozen_rows(flags):
    return [{"task_id": f"f-{i:03d}", "passed": bool(x)} for i, x in enumerate(flags)]


def test_paired_bootstrap_ci_deterministic_and_positive():
    base = [0.0] * 40 + [1.0] * 10
    cand = [0.0] * 30 + [1.0] * 20
    a = paired_bootstrap_ci(base, cand, n_resamples=2000, seed=391)
    b = paired_bootstrap_ci(base, cand, n_resamples=2000, seed=391)
    assert a == b
    assert a["delta"] == pytest.approx(0.20)
    assert a["ci_low"] > 0.05


def test_mcnemar_exact_detects_regression():
    # 0 wins, 5 losses -> P(X >= 5 | Bin(5, 0.5)) = 1/32 = 0.03125 <= 0.10
    base = [True] * 10
    cand = [False] * 5 + [True] * 5
    res = mcnemar_exact(base, cand)
    assert res["wins"] == 0 and res["losses"] == 5
    assert res["p_loss_one_sided"] == pytest.approx(1 / 32)
    assert res["p_two_sided"] == pytest.approx(2 / 32)


def test_sft_gate_promote_and_reject_cases():
    base = _dev_rows([0.0] * 18 + [1.0] * 2)
    cand = _dev_rows([0.0] * 12 + [1.0] * 8)
    ok = evaluate_sft_gate(base, cand, baseline_anchor_ce=1.20, candidate_anchor_ce=1.24)
    assert ok["verdict"] == "PROMOTE"
    assert all(ok["gates"].values())

    # Anchor CE drift > 0.05 rejects
    bad_ce = evaluate_sft_gate(base, cand, baseline_anchor_ce=1.20, candidate_anchor_ce=1.28)
    assert bad_ce["verdict"] == "REJECT"
    assert not bad_ce["gates"]["anchor_ce_drift"]

    # Restraint regression rejects
    bad_mut = evaluate_sft_gate(
        base,
        _dev_rows([0.0] * 12 + [1.0] * 8, healthy_mut_indices=(0,)),
        baseline_anchor_ce=1.20,
        candidate_anchor_ce=1.22,
    )
    assert bad_mut["verdict"] == "REJECT"
    assert not bad_mut["gates"]["restraint_no_regression"]


def test_rl_gate_promote_hold_and_reject():
    base_d = _dev_rows([0.0] * 40 + [1.0] * 10)
    cand_d = _dev_rows([0.0] * 30 + [1.0] * 20)
    base_f = _frozen_rows([True] * 10 + [False] * 10)
    cand_f = _frozen_rows([True] * 12 + [False] * 8)

    promoted = evaluate_rl_gate(
        base_d,
        cand_d,
        baseline_frozen=base_f,
        candidate_frozen=cand_f,
        baseline_anchor_ce=1.20,
        candidate_anchor_ce=1.23,
        rl_step_metrics=[
            {"masked_is_fraction": 0.01, "masked_failures": 1, "failure_reasons": {"ok": 31, "truncated": 1}},
        ],
    )
    assert promoted["verdict"] == "PROMOTE"

    # Small non-significant gain -> HOLD (not REJECT)
    small_cand = _dev_rows([0.0] * 39 + [1.0] * 11)
    held = evaluate_rl_gate(
        base_d,
        small_cand,
        baseline_frozen=base_f,
        candidate_frozen=base_f,
        baseline_anchor_ce=1.20,
        candidate_anchor_ce=1.21,
    )
    assert held["verdict"] == "HOLD"

    # Frozen regression -> REJECT even if dev jumped
    regressed_f = _frozen_rows([False] * 5 + [True] * 5 + [False] * 10)
    rejected = evaluate_rl_gate(
        base_d,
        cand_d,
        baseline_frozen=base_f,
        candidate_frozen=regressed_f,
        baseline_anchor_ce=1.20,
        candidate_anchor_ce=1.21,
    )
    assert rejected["verdict"] == "REJECT"
    assert not rejected["gates"]["frozen_mcnemar_no_regression"]


def test_rl_kill_switches_trigger_reject():
    bad = audit_rl_steps(
        [
            {"masked_is_fraction": 0.06, "masked_failures": 0, "failure_reasons": {"ok": 32}},
            {"masked_is_fraction": 0.07, "masked_failures": 0, "failure_reasons": {"ok": 32}},
        ]
    )
    assert not bad["passed"] and bad["max_consecutive_high_is_steps"] == 2

    bad_infra = audit_rl_steps(
        [{"masked_is_fraction": 0.005, "masked_failures": 5, "failure_reasons": {"ok": 27, "timeout": 5}}]
    )
    assert not bad_infra["passed"] and bad_infra["max_infra_masked_share"] > 0.10


def test_cli_end_to_end(tmp_path):
    base_d = tmp_path / "base_d.jsonl"
    cand_d = tmp_path / "cand_d.jsonl"
    base_f = tmp_path / "base_f.jsonl"
    cand_f = tmp_path / "cand_f.jsonl"
    out = tmp_path / "verdict.json"
    base_d.write_text("\n".join(json.dumps(r) for r in _dev_rows([0.0] * 40 + [1.0] * 10)) + "\n")
    cand_d.write_text("\n".join(json.dumps(r) for r in _dev_rows([0.0] * 30 + [1.0] * 20)) + "\n")
    base_f.write_text("\n".join(json.dumps(r) for r in _frozen_rows([True] * 10 + [False] * 10)) + "\n")
    cand_f.write_text("\n".join(json.dumps(r) for r in _frozen_rows([True] * 12 + [False] * 8)) + "\n")

    rc = main(
        [
            "--mode",
            "rl",
            "--baseline-dev",
            str(base_d),
            "--candidate-dev",
            str(cand_d),
            "--baseline-frozen",
            str(base_f),
            "--candidate-frozen",
            str(cand_f),
            "--baseline-anchor-ce",
            "1.10",
            "--candidate-anchor-ce",
            "1.12",
            "--output",
            str(out),
        ]
    )
    assert rc == 0
    report = json.loads(out.read_text())
    assert report["verdict"] == "PROMOTE"
