#!/usr/bin/env python3
"""Evaluate any pi-accessible model across all 100 tasks in releases/omarchy-rl-100-v1/manifest.json."""
from __future__ import annotations

import os
import argparse
import concurrent.futures
import json
import threading
import time
from pathlib import Path
from typing import Any

from core.protocol import OmarchyRLEnv
from core.registry import discover_envs
from core.sandbox_pool import SandboxPool
from data_factory import teacher_rollouts as tr


def _estimate_action_tokens(messages: list[dict[str, Any]]) -> int:
    chars = 0
    for m in messages:
        if m.get("role") == "assistant":
            chars += len(str(m.get("content") or ""))
            for tc in m.get("tool_calls") or []:
                chars += len(json.dumps(tc))
    return max(1, chars // 4) if chars else 0


def eval_one(
    rec: dict[str, Any],
    pool: SandboxPool,
    registry: dict[str, Any],
    *,
    model_spec: str,
    thinking: str = "off",
    temperature: float = 0.0,
    wall_timeout_s: int = 240,
) -> dict[str, Any]:
    fam = rec["env_family"]
    seed = int(rec["seed"])
    tier = int(rec["tier"])
    gen = registry[fam]
    task = gen.generate(seed=seed, tier=tier)
    provider, model = tr.teacher_target(model_spec)
    variant = tr.variant_for(task)
    recorder = tr.RecordingGenerator(gen)
    env = OmarchyRLEnv(pool, {fam: recorder}, split="train", timeout=120)
    t0 = time.monotonic()
    raw_result: dict[str, Any] = {}
    verdict = None
    unwanted_mut = False
    error_msg = ""
    try:
        env.reset(fam, seed, tier)
        raw_result = tr.run_live_pi(
            task,
            env.runner,
            variant=variant,
            provider=provider,
            model=model,
            thinking=thinking,
            temperature=temperature,
            attempt=0,
            extension=tr.DEFAULT_EXTENSION,
            wall_timeout_s=wall_timeout_s,
        )
        raw_result["messages"] = tr.sanitize_messages(tr.recover_message_clip(raw_result.get("messages") or []))
        env.verify()
        verdict = recorder.verdict
        if task.expect_no_mutation and verdict is not None:
            try:
                unchanged = not env.runner.diff_user_tree() if env.runner else False
            except Exception:
                unchanged = False
            if not unchanged or verdict.unwanted_mutation:
                unwanted_mut = True
    except Exception as exc:
        error_msg = f"{type(exc).__name__}: {exc}"
    finally:
        env.close()

    elapsed = round(time.monotonic() - t0, 2)
    msgs = raw_result.get("messages") or []
    turns = sum(1 for m in msgs if m.get("role") == "assistant")
    action_tokens = _estimate_action_tokens(msgs)
    term = raw_result.get("termination", "error" if error_msg else "stop")
    timed_out = bool(raw_result.get("timed_out", False))
    passed = bool(verdict and verdict.passed and not unwanted_mut)
    reward = 1.0 if passed else 0.0

    if error_msg or (term == "error" and turns == 0):
        failure_reason = "infra"
        natural_stop = False
    elif timed_out or term in ("length", "max_turns", "timeout"):
        failure_reason = "truncated"
        natural_stop = False
    elif unwanted_mut:
        failure_reason = "false_mutation"
        natural_stop = True
    elif passed:
        failure_reason = "ok"
        natural_stop = True
    else:
        failure_reason = "wrong_fix"
        natural_stop = term == "stop"

    return {
        "task_id": task.task_id,
        "pkg_id": rec["pkg_id"],
        "env_family": fam,
        "category": rec.get("category", ""),
        "tier": tier,
        "seed": seed,
        "expect_no_mutation": bool(task.expect_no_mutation),
        "model": f"{provider}/{model}",
        "reward": reward,
        "passed": passed,
        "unwanted_mutation": unwanted_mut,
        "natural_stop": natural_stop,
        "failure_reason": failure_reason,
        "termination": term,
        "turns": turns,
        "action_tokens": action_tokens,
        "elapsed_s": elapsed,
        "infra_error": failure_reason == "infra",
        "error": error_msg,
        "checks": verdict.checks if verdict else {},
        "messages": msgs,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--model", required=True, help="e.g. zai/glm-5.3 or homelab/deepseek-v4.1-flash-1214")
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--wall-timeout", type=int, default=240)
    ap.add_argument("--thinking", default="off")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--host", default=os.getenv("OMARCHY_HOST", "localhost"))
    args = ap.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    tasks = manifest["tasks"]
    registry = discover_envs()

    done_ids: set[str] = set()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        for line in args.output.read_text(encoding="utf-8").splitlines():
            if line.strip():
                done_ids.add(json.loads(line)["task_id"])

    todo = [r for r in tasks if r["task_id"] not in done_ids]
    print(f"[eval100] model={args.model} total={len(tasks)} resumed={len(done_ids)} todo={len(todo)}", flush=True)
    if not todo:
        return

    lock = threading.Lock()
    completed = len(done_ids)
    passed_cnt = 0
    if done_ids:
        for line in args.output.read_text(encoding="utf-8").splitlines():
            if line.strip() and json.loads(line).get("passed"):
                passed_cnt += 1

    with SandboxPool(max_size=max(args.workers + 2, 6), warm_size=0, host=args.host) as pool:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
            futs = {
                ex.submit(
                    eval_one,
                    rec,
                    pool,
                    registry,
                    model_spec=args.model,
                    thinking=args.thinking,
                    temperature=args.temperature,
                    wall_timeout_s=args.wall_timeout,
                ): rec
                for rec in todo
            }
            for fut in concurrent.futures.as_completed(futs):
                row = fut.result()
                with lock:
                    with args.output.open("a", encoding="utf-8") as fh:
                        fh.write(json.dumps(row) + "\n")
                    completed += 1
                    if row["passed"]:
                        passed_cnt += 1
                    print(
                        f"[eval100] {completed}/{len(tasks)} {row['pkg_id']} "
                        f"reward={row['reward']:.0f} reason={row['failure_reason']} "
                        f"turns={row['turns']} ({passed_cnt}/{completed} pass)",
                        flush=True,
                    )

    print(json.dumps({"model": args.model, "completed": completed, "passed": passed_cnt, "pass_rate": round(passed_cnt / max(1, completed), 4)}))


if __name__ == "__main__":
    main()
