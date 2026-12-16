"""Reproduce the task, firewall and tokenizer gates before publishing checksums."""

import os
import hashlib
import json
import subprocess
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

from core.firewall import PIN
from core.protocol import TOOLS
from core.registry import discover_envs
from core.sandbox_pool import IMAGE
from trainer.curriculum import Task
from . import DATA, check, digest, write
from .build_general_anchors import TEXT, check_anchor
from .collect_verified_trajectories import SFT, messages, scan_episode
from .teacher_rollouts import (
    TEACHER_FILE,
    oracle_and_read_reasons,
    validate_teacher_row,
)
from .tokenize_anchors import MODELS, tokenize

MANIFEST = "DATASET_MANIFEST.json"
FILES = {
    "train": "rl_prompts_train.jsonl",
    "val": "rl_prompts_val.jsonl",
    "sft": SFT,
    "teacher": TEACHER_FILE,
    "teacher_clean": "sft_teacher_clean.jsonl",
    "anchor": TEXT,
    **{model: f"train_anchors_{model}.jsonl" for model in MODELS},
}
registry = lru_cache(maxsize=1)(discover_envs)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def validate_trace(task, row, stale_deprecated=False):
    body = {k: v for k, v in row.items() if k != "sha256"}
    require(
        row["sha256"] == digest(body)
        and isinstance(row.get("task_sha256"), str)
        and len(row["task_sha256"]) == 64
        and (stale_deprecated or row["task_sha256"] == digest(task.to_dict())),
        task.task_id,
    )
    require(
        row["task_id"] == task.task_id
        and row["tools"] == TOOLS
        and row["image"] == IMAGE
        and row["reward"] == 1.0
        and row["integrity_ok"] is True
        and row["preservation_ok"] is True
        and row["unwanted_mutation"] is False
        and row["elapsed_s"] > 0
        and row["firewall_ok"] is True,
        "invalid receipt",
    )
    actions = row["actions"]
    obs = [m["content"] for m in row["messages"] if m["role"] == "tool"]
    require(
        row["turns"] == len(actions) == len(obs) <= 8
        and [a["name"] for a in actions] == ["bash"] * (2 if row["expect_no_mutation"] else 3) + ["submit"],
        "invalid action sequence",
    )
    for action in actions:
        key = "answer" if action["name"] == "submit" else "command"
        require(
            set(action) == {"name", "arguments"}
            and set(action["arguments"]) == {key}
            and isinstance(action["arguments"][key], str),
            "invalid native action",
        )
    require(
        row["messages"] == list(messages(row.get("prompt", task.prompt), actions, obs))
        and obs[-1] == "Submitted.",
        "transcript mismatch",
    )
    recovery = row["behavior"] == "recovery"
    require(
        row["behavior"] in {"repair", "restraint", "recovery"}
        and (row["behavior"] == "restraint") == row["expect_no_mutation"]
        and all(o.startswith("exit 0\n") for o in obs[int(recovery) : -1]),
        "unexpected tool failure",
    )
    if recovery:
        require(
            task.tier >= 2
            and obs[0].startswith("exit ")
            and not obs[0].startswith("exit 0\n")
            and actions[0]["arguments"]["command"].endswith(actions[-2]["arguments"]["command"]),
            "missing diagnostic or recheck",
        )
    if stale_deprecated:
        return
    scan_episode(task, row)


def validate(item):
    kind, row = item
    if kind == "anchor":
        require(
            row["split"] == "train" and set(row) == {"split", "seed", "category", "prompt", "completion"},
            "anchor schema",
        )
        check_anchor(row)
        return
    if kind in ("teacher", "teacher_clean"):
        require(
            row.get("schema") == "omarchy.teacher_traj.v1"
            and row.get("split") == "train"
            and {"teacher_model", "turns", "has_recovery_event", "reward", "sha256"} <= set(row),
            "teacher receipt schema",
        )
        meta = {key: row[key] for key in ("env_family", "seed", "tier", "split")}
    elif kind == "sft":
        meta = {key: row[key] for key in ("env_family", "seed", "tier", "split")}
    else:
        require(
            set(row) == {"label", "prompt", "metadata", "expect_no_mutation"} and row["label"] == "",
            "unexpected RL fields",
        )
        meta = row["metadata"]
    identity = Task(**meta)
    require(
        identity.split == ("dev" if kind == "val" else "train") and meta == vars(identity),
        "trainer split mismatch",
    )
    task = registry()[identity.env_family].generate(identity.seed, identity.tier)
    require(
        (task.seed, task.tier, task.env_family) == (identity.seed, identity.tier, identity.env_family)
        and (
            (kind == "sft" and isinstance(row.get("prompt"), str))
            or (
                task.prompt == row["prompt"]
                and task.expect_no_mutation is row["expect_no_mutation"]
            )
        ),
        f"regeneration mismatch: {task.task_id}",
    )
    if kind in ("teacher", "teacher_clean"):
        validate_teacher_row(task, row)
    elif kind == "sft":
        validate_trace(task, row, stale_deprecated=True)
    else:
        require(task.expect_no_mutation is row["expect_no_mutation"], "restraint flag mismatch")
        check(task, kind)


def sample(row):
    # Mirror RolloutClient._play. Count one EOS per serialized expert action.
    instruction = (
        'Return exactly one JSON tool call per turn, e.g. {"name":"submit","arguments":{}}. '
        "Submit when done. Tools: " + json.dumps(TOOLS) + "\n" + row["prompt"]
    )
    actions = [json.dumps(a) for a in row.get("actions", [])]
    observations = [
        "\nObservation: " + json.dumps(m["content"]) + "\nNext JSON tool call:\n"
        for m in row.get("messages", [])[:-1]
        if m["role"] == "tool"
    ]
    return instruction, actions, observations


def stats(values):
    values = list(values)
    return dict(total=sum(values), max=max(values), histogram=Counter(values))


def audit():
    names = {p.name for p in DATA.iterdir() if p.is_file() and p.name != MANIFEST}
    expected = {name for kind, name in FILES.items() if kind != "teacher_clean" or (DATA / name).exists()}
    require(names == expected, f"dataset inventory mismatch: {names ^ expected}")
    datasets = {}
    files = {}
    for kind, name in FILES.items():
        if name not in expected:
            continue
        raw = (DATA / name).read_bytes()
        rows = [json.loads(line) for line in raw.splitlines()]
        require(rows, f"empty dataset {name}")
        datasets[kind] = rows
        files[name] = dict(rows=len(rows), sha256=hashlib.sha256(raw).hexdigest())
    seen = set()
    active_kinds = [k for k in ("train", "val", "sft", "teacher", "teacher_clean", "anchor") if k in datasets]
    for kind in active_kinds:
        rows = datasets[kind]
        info = files[FILES[kind]]
        meta = [r.get("metadata", r) for r in rows]
        seeds = {m["seed"] for m in meta}
        if kind in ("teacher", "teacher_clean"):
            require(len(seeds) == len(rows), "duplicate teacher seed")
        else:
            require(len(seeds) == len(rows) and seeds.isdisjoint(seen), "duplicate seed")
            seen.update(seeds)
        info.update(seed_min=min(seeds), seed_max=max(seeds))
        if kind == "anchor":
            info.update(categories=Counter(r["category"] for r in rows))
            continue
        cells = Counter((m["env_family"], m["tier"]) for m in meta)
        discovered_cells = {(f, t) for f, g in registry().items() for t in g.supported_tiers}
        if kind in ("train", "val"):
            require(set(cells) == discovered_cells, "incomplete coverage")
        else:
            require(set(cells) <= discovered_cells, "unknown family coverage")
        info.update(
            family=Counter(m["env_family"] for m in meta),
            tier=Counter(m["tier"] for m in meta),
            family_tier={f"{f}/t{t}": v for (f, t), v in cells.items()},
            restraint=Counter(str(r["expect_no_mutation"]).lower() for r in rows),
        )
        if kind in ("sft", "teacher", "teacher_clean"):
            info.update(
                behavior=Counter(r["behavior"] for r in rows),
                turns=Counter(r["turns"] for r in rows),
                reward=Counter(r["reward"] for r in rows),
            )
            if kind == "sft":
                info["deprecated"] = True
        if kind in ("train", "val"):
            rates = {
                family: sum(r["expect_no_mutation"] for r in rows if r["metadata"]["env_family"] == family)
                / max(1, sum(r["metadata"]["env_family"] == family for r in rows))
                for family in {r["metadata"]["env_family"] for r in rows}
            }
            require(
                all(0.15 <= rate <= 0.25 for rate in rates.values()),
                f"{kind}: family healthy rate outside 15-25%: {rates}",
            )
            info["family_healthy_rate"] = {f: round(v, 4) for f, v in sorted(rates.items())}
        if kind in ("teacher", "teacher_clean"):
            require(all(r["reward"] == 1.0 for r in rows), "teacher reward")
            require(all(r.get("has_recovery_event") is not None for r in rows), "teacher receipt")
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs = (
            (kind, row)
            for kind in active_kinds
            for row in datasets[kind]
        )
        list(pool.map(validate, jobs, chunksize=8))
    print("Firewall and schema checks passed", len(seen), flush=True)
    samples = {FILES[k]: [sample(r) for r in datasets[k]] for k in ("train", "val", "sft")}
    for model, result in tokenize(datasets["anchor"], samples).items():
        rows = datasets[model]
        require(rows == result["rows"], f"{model} token ids differ from verified text")
        files[FILES[model]].update(
            tokenizer_sha256=result["hashes"],
            eos=result["eos"],
            tokens={key: stats(len(r[key]) for r in rows) for key in ("prompt_ids", "completion_ids")},
            context=stats(len(r["prompt_ids"]) + len(r["completion_ids"]) for r in rows),
        )
        for name, lengths in result["counts"].items():
            counts = {
                key: stats(seq)
                for key, seq in zip(("prompt", "actions_with_eos", "context"), zip(*lengths))
            }
            require(
                counts["context"]["max"] <= 8192 and counts["actions_with_eos"]["max"] <= 1024,
                f"{model} exceeds native budget in {name}: {counts['context']['max']}, {counts['actions_with_eos']['max']}",
            )
            files[name].setdefault("native_tokens", {})[model] = counts
    active = subprocess.check_output(
        [
            "ssh",
            "-oBatchMode=yes",
            "-oConnectTimeout=8",
            os.getenv("OMARCHY_HOST", "localhost"),
            "docker ps -a --format '{{.Names}}'",
        ],
        timeout=25,
        text=True,
    ).splitlines()
    boxes = {row["container"] for row in datasets["sft"]}
    require(
        len(boxes) == len(datasets["sft"]) and not boxes.intersection(active),
        "duplicate or leftover sandbox",
    )
    teacher_boxes = {row["container"] for row in datasets["teacher"]}
    require(
        len(teacher_boxes) == len(datasets["teacher"]) and not teacher_boxes.intersection(active),
        "duplicate or leftover teacher sandbox",
    )
    require(not any(n.startswith("omarchy-anchor-") for n in active), "leftover tokenizer")
    for name, info in files.items():
        require(
            hashlib.sha256((DATA / name).read_bytes()).hexdigest() == info["sha256"],
            "data changed during audit",
        )
    return dict(
        files=files,
        exclusion_manifest_sha256=PIN,
        firewall_ok=True,
        verified_sft=len(boxes),
        teacher_traces=len(datasets["teacher"]),
        shortcut_guard={
            "oracle_splice": sum(
                bool(oracle_and_read_reasons(
                    registry()[row["env_family"]].generate(row["seed"], row["tier"]),
                    row["messages"], row["prompt"],
                ))
                for row in datasets["teacher"]
            ),
            "checked": "teacher+audit",
        },
        leftover_containers=0,
        unique_seeds=len(seen),
        rows=sum(len(rows) for rows in datasets.values()),
    )


if __name__ == "__main__":
    report = audit()
    write(MANIFEST, [report])
    print({name: info["rows"] for name, info in report["files"].items()})
