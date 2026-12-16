"""C2/C5 paired dev evidence from a fixed, already served LFM3 revision.

For RL, pass@1 is the mean of four independent draws. The gate consumes
one observation per task, so format/stop require all draws and mutation is
any draw. Infrastructure errors are masked, never counted as policy losses.
"""

import argparse
import asyncio
import json
import math
from pathlib import Path
from statistics import mean

import httpx

from .calibrate_pass_at_k import CalibrationClient, batch
from .curriculum import Task
from .preflight_sglang_lora import generate

DATA = Path(__file__).resolve().parents[1] / "datasets"
PROFILES = {
    "deployed": (1, dict(temperature=0.1, top_k=50, top_p=1.0, repetition_penalty=1.1)),
    "rl": (4, dict(temperature=1.0, top_k=-1, top_p=1.0, repetition_penalty=1.0)),
}


def read_rows(path):
    with path.open() as source:
        rows = [json.loads(line) for line in source if line.strip()]
    if not rows:
        raise ValueError(f"empty manifest: {path}")
    return rows


def load_tasks(path):
    tasks = {}
    for row in read_rows(path):
        meta = row.get("metadata", row)
        if meta.get("split") != "dev" or type(row.get("expect_no_mutation")) is not bool:
            raise ValueError("expected dev task with a boolean restraint label")
        # Task enforces integer dev seeds 10000..99999, including before a smoke slice.
        task = Task(meta.get("env_family"), meta.get("seed"), meta.get("tier"), "dev")
        if task in tasks:
            raise ValueError(f"duplicate dev task: {task}")
        tasks[task] = row["expect_no_mutation"]
    return tasks


class DevClient(CalibrationClient):
    async def generate(self, trace, params):
        # The training loop sets T=1 just before generate. Override only here.
        return await super().generate(trace, {**params, **self.profile})

    async def _play(self, trace, reset, url, sampling):
        if reset.get("expect_no_mutation", self.healthy[trace.task]) is not self.healthy[trace.task]:
            raise ValueError("dev restraint label differs from manifest")
        await super()._play(trace, reset, url, sampling)
        obs = self.observation.get()
        if self.healthy[trace.task]:
            # Even a malformed or length-limited response may follow a write.
            # Close its action channel and measure before /close releases the box.
            if not obs.get("termination"):
                await self.post(
                    url + "/turn", dict(assistant_text="", tool_calls=[], finish_reason="aborted")
                )
            if self.mock and obs.get("mutation") is None:
                obs["mutation"] = False
            if type(obs.get("mutation")) is not bool:
                raise ValueError("missing terminal mutation observation")


def record(task, attempts, healthy, version):
    measured = [a for a in attempts if a["reason"] in ("ok", "malformed", "truncated")]
    if not measured:
        raise ValueError(f"no evaluable attempts for {task}: {[a['reason'] for a in attempts]}")
    reasons = sorted({a["reason"] for a in attempts} - {"ok"})
    return dict(
        task_id=f"{task.env_family}:t{task.tier}:s{task.seed}",
        env_family=task.env_family,
        seed=task.seed,
        tier=task.tier,
        pass_at_1=mean(float(a["success"]) for a in measured),
        expect_no_mutation=healthy,
        unwanted_mutation=healthy and any(a["mutation"] for a in measured),
        tool_parse_ok=all(a["reason"] != "malformed" for a in measured),
        natural_stop=all(a.get("termination") == "stop" and a["reason"] == "ok" for a in measured),
        failure_reason=",".join(reasons) or "ok",
        turns=sum(a["turns"] for a in measured),
        action_tokens=sum(a["action_tokens"] for a in measured),
        weight_version=version,
    ), len(attempts) - len(measured)


async def general_anchor_ce(client, anchors):
    """Reuse Step A teacher forcing, including ID and revision checks."""
    total, tokens = 0.0, 0
    for row in anchors:
        prompt, completion = row["prompt_ids"], row["completion_ids"]
        if row.get("split") not in ("train", "dev"):
            raise ValueError("invalid anchor split")
        Task("general", row["seed"], 1, row["split"])
        if any(
            not isinstance(seq, list) or not seq or any(type(i) is not int or i < 0 for i in seq)
            for seq in (prompt, completion)
        ):
            raise ValueError("invalid anchor IDs")
        if len(prompt) + len(completion) >= client.context:
            raise ValueError("anchor exceeds prefill budget")
        logps = await generate(
            client, prompt + completion, 391, client.version, adapter=client.adapter, start=len(prompt)
        )
        total -= math.fsum(logps)
        tokens += len(completion)
    if not tokens:
        raise ValueError("empty anchor set")
    return total / tokens


async def run(args):
    healthy = load_tasks(args.prompts)
    tasks = list(healthy)[: args.max_tasks]
    anchors = read_rows(args.anchors)
    k, profile = PROFILES[args.sampling_profile]
    transport = None
    if args.mock:
        from .preflight_mock import MockServer

        tokenizer = MockServer()
        if args.lora_path:
            tokenizer.loaded = tokenizer.version = args.lora_path
        transport = httpx.MockTransport(tokenizer.handle)
    else:
        from transformers import AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(args.checkpoint, local_files_only=True)
        if tokenizer.eos_token_id != 124900:
            raise ValueError("unexpected LFM3 tokenizer")
    async with httpx.AsyncClient(transport=transport, timeout=240, trust_env=False) as http:
        client = DevClient(
            http,
            tokenizer,
            args.env_url,
            args.engine_url,
            workers=args.workers,
            max_turns=args.max_turns,
            max_tokens=args.max_tokens,
            context=32768,
            adapter=args.lora_path,
            protocol_mode="pi_bash",
        )
        client.profile, client.healthy, client.mock = profile, healthy, args.mock
        if not args.mock:
            health = (await http.get(client.env + "/health", timeout=10)).raise_for_status().json()
            if health.get("split") != "dev" or health.get("status") != "ok":
                raise ValueError("expected a healthy dev environment")
        rows, masked = [], 0
        for start in range(0, len(tasks), args.workers):
            chunk = tasks[start : start + args.workers]
            groups = await batch(client, chunk, k)
            for task, attempts in zip(chunk, groups, strict=True):
                row, errors = record(task, attempts, healthy[task], client.version)
                rows.append(row)
                masked += errors
            print(f"[dev] {len(rows)}/{len(tasks)} tasks, {masked} masked attempts", flush=True)
        ce = await general_anchor_ce(client, anchors)
    restraint = [row for row in rows if row["expect_no_mutation"]]
    summary = dict(
        mock=args.mock,
        sampling_profile=args.sampling_profile,
        k=k,
        tasks=len(rows),
        weight_version=client.version,
        lora_path=args.lora_path,
        anchor_ce=ce,
        pass_at_1_mean=mean(row["pass_at_1"] for row in rows),
        tool_parse_rate=mean(row["tool_parse_ok"] for row in rows),
        natural_stop_rate=mean(row["natural_stop"] for row in rows),
        restraint_false_mutation_rate=mean(row["unwanted_mutation"] for row in restraint)
        if restraint
        else 0.0,
        infra_masked_rate=masked / (len(rows) * k),
    )
    text = json.dumps(summary, indent=2, allow_nan=False)
    with args.out.open("x") as output:
        for row in rows:
            output.write(json.dumps(row, allow_nan=False) + "\n")
    with Path(str(args.out) + ".summary.json").open("x") as output:
        output.write(text + "\n")
    print(text)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompts", type=Path, default=DATA / "rl_prompts_val.jsonl")
    parser.add_argument("--anchors", type=Path, default=DATA / "train_anchors_lfm3.jsonl")
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--engine-url", default="http://127.0.0.1:30000")
    parser.add_argument("--env-url", default="http://127.0.0.1:8088")
    parser.add_argument("--sampling-profile", choices=PROFILES, default="deployed")
    parser.add_argument("--lora-path")
    parser.add_argument("--max-tasks", type=int)
    parser.add_argument("--workers", type=int, default=32)
    parser.add_argument("--max-turns", type=int, default=24)
    parser.add_argument("--max-tokens", type=int, default=8192)
    parser.add_argument("--mock", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if not args.mock and not args.checkpoint:
        parser.error("live evaluation requires --checkpoint")
    if args.max_tasks is not None and args.max_tasks < 1:
        parser.error("--max-tasks must be positive")
    if args.out.exists() or Path(str(args.out) + ".summary.json").exists():
        parser.error("output already exists")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    return asyncio.run(run(args))


if __name__ == "__main__":
    main()
