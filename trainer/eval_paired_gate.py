"""Paired statistical promotion gate for Exp 1/2 SFT (Step C2) and RL (Step C5).

Implements deterministic paired bootstrap CI, exact one-sided and two-sided McNemar
no-regression checks, restraint false-mutation parity, format compliance gates,
general-anchor CE drift bounds, and RL training kill-switch auditing.
"""

from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path
from typing import Any


def paired_bootstrap_ci(
    baseline: list[float],
    candidate: list[float],
    *,
    n_resamples: int = 10000,
    alpha: float = 0.05,
    seed: int = 391,
) -> dict[str, float]:
    """Return mean paired delta (candidate - baseline) and percentile CI."""
    if len(baseline) != len(candidate) or not baseline:
        raise ValueError("baseline and candidate must be non-empty equal-length sequences")
    n = len(baseline)
    diffs = [float(c) - float(b) for b, c in zip(baseline, candidate, strict=True)]
    observed = sum(diffs) / n
    rng = random.Random(seed)
    samples = []
    for _ in range(n_resamples):
        total = 0.0
        for _ in range(n):
            total += diffs[rng.randrange(n)]
        samples.append(total / n)
    samples.sort()
    lo_idx = max(0, min(n_resamples - 1, int(math.floor((alpha / 2.0) * n_resamples))))
    hi_idx = max(0, min(n_resamples - 1, int(math.ceil((1.0 - alpha / 2.0) * n_resamples)) - 1))
    return {
        "n": float(n),
        "baseline_mean": sum(baseline) / n,
        "candidate_mean": sum(candidate) / n,
        "delta": observed,
        "ci_low": samples[lo_idx],
        "ci_high": samples[hi_idx],
    }


def mcnemar_exact(baseline_pass: list[bool], candidate_pass: list[bool]) -> dict[str, Any]:
    """Exact binomial McNemar test on paired binary outcomes.

    ``wins`` = baseline failed & candidate passed (0 -> 1).
    ``losses`` = baseline passed & candidate failed (1 -> 0).
    ``p_loss_one_sided`` = P(X >= losses | X ~ Bin(wins + losses, 0.5)), testing whether
    the candidate regressed on frozen checks.
    """
    if len(baseline_pass) != len(candidate_pass) or not baseline_pass:
        raise ValueError("paired binary sequences must be non-empty and equal length")
    wins = 0
    losses = 0
    both_pass = 0
    both_fail = 0
    for b, c in zip(baseline_pass, candidate_pass, strict=True):
        bb, cc = bool(b), bool(c)
        if not bb and cc:
            wins += 1
        elif bb and not cc:
            losses += 1
        elif bb and cc:
            both_pass += 1
        else:
            both_fail += 1
    discordant = wins + losses
    if discordant == 0:
        return {
            "n": len(baseline_pass),
            "wins": 0,
            "losses": 0,
            "both_pass": both_pass,
            "both_fail": both_fail,
            "p_loss_one_sided": 1.0,
            "p_two_sided": 1.0,
        }
    denom = 2.0 ** discordant
    p_loss = sum(math.comb(discordant, k) for k in range(losses, discordant + 1)) / denom
    minor = min(wins, losses)
    p_two = min(1.0, 2.0 * sum(math.comb(discordant, k) for k in range(0, minor + 1)) / denom)
    return {
        "n": len(baseline_pass),
        "wins": wins,
        "losses": losses,
        "both_pass": both_pass,
        "both_fail": both_fail,
        "p_loss_one_sided": p_loss,
        "p_two_sided": p_two,
    }


def audit_rl_steps(step_metrics: list[dict[str, Any]]) -> dict[str, Any]:
    """Check Cycle 3 kill-switches across logged RL optimizer step metrics."""
    consec_high_is = 0
    max_consec_high_is = 0
    max_infra_share = 0.0
    max_is_frac = 0.0
    for row in step_metrics:
        is_frac = float(row.get("masked_is_fraction", 0.0))
        max_is_frac = max(max_is_frac, is_frac)
        if is_frac > 0.05:
            consec_high_is += 1
            max_consec_high_is = max(max_consec_high_is, consec_high_is)
        else:
            consec_high_is = 0
        reasons = row.get("failure_reasons") or {}
        total = sum(int(v) for v in reasons.values())
        if total > 0:
            infra = int(row.get("masked_failures", 0))
            max_infra_share = max(max_infra_share, infra / total)
    passed = max_consec_high_is < 2 and max_infra_share <= 0.10
    return {
        "steps": len(step_metrics),
        "max_masked_is_fraction": max_is_frac,
        "max_consecutive_high_is_steps": max_consec_high_is,
        "max_infra_masked_share": max_infra_share,
        "passed": passed,
    }


def _align_pairs(
    baseline_rows: list[dict[str, Any]], candidate_rows: list[dict[str, Any]], key: str = "task_id"
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    base_map = {row[key]: row for row in baseline_rows}
    cand_map = {row[key]: row for row in candidate_rows}
    if set(base_map) != set(cand_map) or not base_map:
        raise ValueError("baseline and candidate evaluation rows must share identical non-empty task_ids")
    keys = sorted(base_map)
    return [base_map[k] for k in keys], [cand_map[k] for k in keys]


def _restraint_false_mutation_rate(rows: list[dict[str, Any]]) -> float:
    healthy = [r for r in rows if r.get("expect_no_mutation")]
    if not healthy:
        return 0.0
    return sum(1 for r in healthy if bool(r.get("unwanted_mutation"))) / len(healthy)


def evaluate_sft_gate(
    baseline_dev: list[dict[str, Any]],
    candidate_dev: list[dict[str, Any]],
    *,
    baseline_anchor_ce: float,
    candidate_anchor_ce: float,
    seed: int = 391,
) -> dict[str, Any]:
    """Step C2 SFT gate: parse >=95%, natural stop >=90%, dev > base, restraint <= base, anchor CE <= +0.05."""
    base, cand = _align_pairs(baseline_dev, candidate_dev)
    boot = paired_bootstrap_ci(
        [float(r["pass_at_1"]) for r in base],
        [float(r["pass_at_1"]) for r in cand],
        seed=seed,
    )
    parse_rate = sum(1 for r in cand if r.get("tool_parse_ok", True)) / len(cand)
    stop_rate = sum(1 for r in cand if r.get("natural_stop", True)) / len(cand)
    base_mut = _restraint_false_mutation_rate(base)
    cand_mut = _restraint_false_mutation_rate(cand)
    ce_delta = float(candidate_anchor_ce) - float(baseline_anchor_ce)

    gates = {
        "tool_parse_rate": parse_rate >= 0.95,
        "natural_stop_rate": stop_rate >= 0.90,
        "dev_pass_gt_base": boot["delta"] > 0.0,
        "restraint_no_regression": cand_mut <= base_mut + 1e-12,
        "anchor_ce_drift": ce_delta <= 0.05,
    }
    verdict = "PROMOTE" if all(gates.values()) else "REJECT"
    return {
        "mode": "sft",
        "verdict": verdict,
        "gates": gates,
        "dev_bootstrap": boot,
        "tool_parse_rate": parse_rate,
        "natural_stop_rate": stop_rate,
        "restraint_false_mutation_base": base_mut,
        "restraint_false_mutation_candidate": cand_mut,
        "anchor_ce_delta": ce_delta,
    }


def evaluate_rl_gate(
    baseline_dev: list[dict[str, Any]],
    candidate_dev: list[dict[str, Any]],
    *,
    baseline_frozen: list[dict[str, Any]],
    candidate_frozen: list[dict[str, Any]],
    baseline_anchor_ce: float,
    candidate_anchor_ce: float,
    rl_step_metrics: list[dict[str, Any]] | None = None,
    min_dev_delta: float = 0.03,
    seed: int = 391,
) -> dict[str, Any]:
    """Step C5 paired RL promotion gate (dev +3pp w/ 95% CI > 0, frozen McNemar p > 0.1, restraint, CE, kill-switches)."""
    base_d, cand_d = _align_pairs(baseline_dev, candidate_dev)
    base_f, cand_f = _align_pairs(baseline_frozen, candidate_frozen)
    boot = paired_bootstrap_ci(
        [float(r["pass_at_1"]) for r in base_d],
        [float(r["pass_at_1"]) for r in cand_d],
        seed=seed,
    )
    mcn = mcnemar_exact(
        [bool(r["passed"]) for r in base_f],
        [bool(r["passed"]) for r in cand_f],
    )
    base_mut = _restraint_false_mutation_rate(base_d)
    cand_mut = _restraint_false_mutation_rate(cand_d)
    ce_delta = float(candidate_anchor_ce) - float(baseline_anchor_ce)
    step_audit = audit_rl_steps(rl_step_metrics or [])

    safety_gates = {
        "restraint_no_regression": cand_mut <= base_mut + 1e-12,
        "anchor_ce_drift": ce_delta <= 0.05,
        "frozen_mcnemar_no_regression": mcn["p_loss_one_sided"] > 0.10,
        "rl_kill_switches_clean": step_audit["passed"],
    }
    gain_gates = {
        "dev_delta_threshold": boot["delta"] >= min_dev_delta,
        "dev_ci_lower_positive": boot["ci_low"] > 0.0,
    }
    gates = {**gain_gates, **safety_gates}
    if not all(safety_gates.values()):
        verdict = "REJECT"
    elif all(gain_gates.values()):
        verdict = "PROMOTE"
    else:
        verdict = "HOLD"
    return {
        "mode": "rl",
        "verdict": verdict,
        "gates": gates,
        "dev_bootstrap": boot,
        "frozen_mcnemar": mcn,
        "restraint_false_mutation_base": base_mut,
        "restraint_false_mutation_candidate": cand_mut,
        "anchor_ce_delta": ce_delta,
        "rl_step_audit": step_audit,
    }


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("sft", "rl"), required=True)
    parser.add_argument("--baseline-dev", type=Path, required=True)
    parser.add_argument("--candidate-dev", type=Path, required=True)
    parser.add_argument("--baseline-frozen", type=Path)
    parser.add_argument("--candidate-frozen", type=Path)
    parser.add_argument("--baseline-anchor-ce", type=float, required=True)
    parser.add_argument("--candidate-anchor-ce", type=float, required=True)
    parser.add_argument("--rl-metrics-dir", type=Path)
    parser.add_argument("--min-dev-delta", type=float, default=0.03)
    parser.add_argument("--seed", type=int, default=391)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)

    base_dev = _load_jsonl(args.baseline_dev)
    cand_dev = _load_jsonl(args.candidate_dev)
    if args.mode == "sft":
        report = evaluate_sft_gate(
            base_dev,
            cand_dev,
            baseline_anchor_ce=args.baseline_anchor_ce,
            candidate_anchor_ce=args.candidate_anchor_ce,
            seed=args.seed,
        )
    else:
        if not (args.baseline_frozen and args.candidate_frozen):
            parser.error("--mode rl requires --baseline-frozen and --candidate-frozen")
        steps = []
        if args.rl_metrics_dir and args.rl_metrics_dir.exists():
            for mf in sorted(args.rl_metrics_dir.glob("step-*/metrics.json")):
                steps.append(json.loads(mf.read_text()))
        report = evaluate_rl_gate(
            base_dev,
            cand_dev,
            baseline_frozen=_load_jsonl(args.baseline_frozen),
            candidate_frozen=_load_jsonl(args.candidate_frozen),
            baseline_anchor_ce=args.baseline_anchor_ce,
            candidate_anchor_ce=args.candidate_anchor_ce,
            rl_step_metrics=steps,
            min_dev_delta=args.min_dev_delta,
            seed=args.seed,
        )
    text = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text)
    print(text, end="")
    return 0 if report["verdict"] == "PROMOTE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
