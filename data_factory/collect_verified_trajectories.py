"""Record live, binary-verified expert episodes in disposable CPU sandboxes."""

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from functools import partial

from core.protocol import OmarchyRLEnv, TOOLS
from core.registry import discover_envs
from core.sandbox_pool import IMAGE, SandboxPool

from . import DATA, SEEDS, check, digest, read, write
from .expert import answer, edit_command, inspect_command, smoke

SFT = "sft_trajectories_verified.jsonl"


def schedule(registry, count, start=500000):
    seeds = iter(range(start, SEEDS["sft"].stop))
    for name, generator in sorted(registry.items()):
        for i in range(count):
            tier = generator.supported_tiers[i % len(generator.supported_tiers)]
            noop = i % 6 == 4
            for _ in range(128):
                task = generator.generate(next(seeds), tier)
                if task.expect_no_mutation == noop:
                    yield task
                    break
            else:
                raise ValueError(f"{name}: no matching seed")


def messages(prompt, actions, observations):
    yield {"role": "user", "content": prompt}
    for i, (action, obs) in enumerate(zip(actions, observations, strict=True)):
        fn = {"name": action["name"], "arguments": json.dumps(action["arguments"])}
        call = {"id": f"call_{i}", "type": "function", "function": fn}
        yield {"role": "assistant", "tool_calls": [call]}
        yield {"role": "tool", "tool_call_id": call["id"], "content": obs}


def scan_episode(task, row):
    texts = []
    for m in row["messages"]:
        if m["role"] == "assistant":
            fn = m["tool_calls"][0]["function"]
            texts.extend([fn["arguments"], *json.loads(fn["arguments"]).values()])
        else:
            texts.append(m["content"])
    texts.extend(json.dumps(action) for action in row["actions"])
    check(task, "sft", texts)


class RecordingGenerator:
    """Retain the raw result as well as the protocol's public binary verdict."""

    def __init__(self, gen):
        self.generate, self.supported_tiers = gen.generate, gen.supported_tiers
        self.gen = gen
        self.verdict = None

    def verify(self, task, runner):
        self.verdict = self.gen.verify(task, runner)
        return self.verdict


def run(task, pool, registry):
    if task.seed not in SEEDS["sft"]:
        raise ValueError("outside SFT seed partition")
    start = time.monotonic()
    name = task.env_family
    recorder = RecordingGenerator(registry[name])
    env = OmarchyRLEnv(pool, {name: recorder})
    actions, observations = [], []

    def step(tool, **args):
        action = {"name": tool, "arguments": args}
        result = env.step(action)
        actions.append(action)
        observations.append(result.observation)
        if result.truncated or result.terminated != (tool == "submit"):
            raise ValueError("unexpected episode boundary")
        return result.observation

    def bash(command, failure=False):
        obs = step("bash", command=command)
        if not obs.startswith("exit ") or obs.startswith("exit 0\n") == failure:
            raise ValueError(f"{task.task_id} unexpected command result: {obs[-450:]}")
        return obs

    try:
        prompt, _ = env.reset(name, task.seed, task.tier)
        container = env.runner.name
        if task != env.task or prompt != task.prompt:
            raise ValueError("task changed at reset")
        test = smoke(task)
        recovery = (
            task.tier >= 2
            and not task.expect_no_mutation
            and (
                name in {"restraint_triage_gym", "audio_media_pipeline_gym", "terminal_mux_profile_stack"}
                or (name == "git_history_conflict_lab" and task.tier >= 3)
                or (name == "ipc_daemon_protocol" and task.tier >= 3)
            )
        )
        inspect = inspect_command(task)
        if recovery:
            bash(inspect + "\n" + test, failure=True)
        else:
            bash(inspect)
        if not task.expect_no_mutation:
            bash(edit_command(task))
        obs = bash(test)
        step("submit", answer=answer(task, obs))
        raw = recorder.verdict
        if not (
            raw
            and raw.passed
            and raw.reward == 1
            and raw.integrity_ok
            and raw.preservation_ok
            and not raw.unwanted_mutation
            and env.verify().reward == 1
        ):
            raise ValueError(f"{task.task_id} failed terminal verification")
    finally:
        env.close()
    row = dict(
        task_id=task.task_id,
        task_sha256=digest(task.to_dict()),
        env_family=name,
        tier=task.tier,
        seed=task.seed,
        split="train",
        expect_no_mutation=task.expect_no_mutation,
        prompt=prompt,
        behavior="restraint" if task.expect_no_mutation else "recovery" if recovery else "repair",
        tools=TOOLS,
        actions=actions,
        messages=list(messages(prompt, actions, observations)),
        reward=raw.reward,
        integrity_ok=raw.integrity_ok,
        preservation_ok=raw.preservation_ok,
        unwanted_mutation=raw.unwanted_mutation,
        turns=len(actions),
        image=IMAGE,
        container=container,
        elapsed_s=round(time.monotonic() - start, 4),
    )
    scan_episode(task, row)
    row["firewall_ok"] = True
    row["sha256"] = digest(row)
    print(task.task_id, row["behavior"], row["elapsed_s"], flush=True)
    return row


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trajectories-per-family", type=int, default=12)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--extend", action="store_true", help="collect newly discovered families only")
    args = parser.parse_args()
    if args.trajectories_per_family < 4 or args.workers < 1:
        parser.error("need at least four episodes per family and one worker")
    registry = discover_envs()
    rows = list(read(DATA / SFT)) if args.extend else []
    for row in rows:
        task = registry[row["env_family"]].generate(row["seed"], row["tier"])
        if row["task_sha256"] != digest(task.to_dict()) or row["sha256"] != digest(
            {k: v for k, v in row.items() if k != "sha256"}
        ):
            raise ValueError(f"{task.task_id}: stale or damaged episode, rebuild without --extend")
    for row in rows:
        registry.pop(row["env_family"], None)
    start = max((r["seed"] for r in rows), default=499999) + 1
    tasks = list(schedule(registry, args.trajectories_per_family, start))
    with SandboxPool(max_size=args.workers) as pool, ThreadPoolExecutor(args.workers) as workers:
        rows.extend(workers.map(partial(run, pool=pool, registry=registry), tasks))
    write(SFT, rows)
