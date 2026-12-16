"""Cold-start multi-turn SFT trainer and tokenizer converter for Omarchy RL.

Trains assistant action/reasoning/stop tokens only (system/user/tool observations are
masked with label -100), supports exact 30/25/20/25 behavioral mix weighting, enables
non-reentrant gradient checkpointing, and saves a standard PEFT LoRA adapter usable by
``trainer/native.py`` and SGLang ``/load_lora_adapter``.
"""

import argparse
import json
import math
import random
import re
from pathlib import Path

import torch

# Opus 5.5 Cycle 2 recommendation: recovery reaches >=45% of non-restraint traces.
MIX_PRESETS = {
    "opus55": {
        "repair": 0.30,
        "recovery": 0.25,
        "restraint_no_write": 0.20,
        "general_anchor": 0.25,
    },
    "cycle1": {
        "repair": 0.35,
        "recovery": 0.20,
        "restraint_no_write": 0.20,
        "general_anchor": 0.25,
    },
}
DEFAULT_MIX = MIX_PRESETS["opus55"]
TEACHER_TRAJECTORIES = Path(__file__).resolve().parents[1] / "datasets" / "sft_teacher_verified.jsonl"
# Cycle 6: hardened re-filter output (data_factory.teacher_rollouts --refilter); preferred when present.
CLEAN_TEACHER_TRAJECTORIES = Path(__file__).resolve().parents[1] / "datasets" / "sft_teacher_clean.jsonl"
OVERFLOW_MODES = ("drop", "truncate")


class OverLengthError(ValueError):
    """A conversation renders longer than ``max_length``; it must be dropped, not truncated."""

    def __init__(self, length, max_length):
        super().__init__(f"conversation has {length} tokens > max_length {max_length}")
        self.length = length
        self.max_length = max_length


def load_jsonl(path):
    rows = []
    with Path(path).open() as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_no}: expected JSON object")
            rows.append(row)
    if not rows:
        raise ValueError(f"{path}: no rows")
    return rows


def normalize_mix(mix):
    if set(mix) != set(DEFAULT_MIX):
        raise ValueError(f"mix must define exactly {sorted(DEFAULT_MIX)}")
    values = {k: float(v) for k, v in mix.items()}
    if any(v < 0 for v in values.values()) or not math.isclose(sum(values.values()), 1.0, abs_tol=1e-6):
        raise ValueError("mix weights must be nonnegative and sum to 1")
    return values


def mix_counts(total, mix=DEFAULT_MIX):
    """Largest-remainder integer counts preserving target mix as closely as possible."""
    if type(total) is not int or total < 1:
        raise ValueError("total must be positive integer")
    weights = normalize_mix(mix)
    raw = {k: weights[k] * total for k in weights}
    counts = {k: int(math.floor(v)) for k, v in raw.items()}
    remainder = total - sum(counts.values())
    order = sorted(weights, key=lambda k: (-(raw[k] - counts[k]), k))
    for key in order[:remainder]:
        counts[key] += 1
    return counts


def bucket_for_trajectory(row):
    behavior = row.get("behavior")
    if behavior == "repair":
        return "repair"
    if behavior in ("recovery", "error_recovery"):
        return "recovery"
    if behavior in ("restraint", "restraint_no_write") or (
        row.get("expect_no_mutation") and behavior not in ("repair", "recovery")
    ):
        return "restraint_no_write"
    raise ValueError(f"unknown trajectory behavior bucket: {behavior!r}")


def render_template(tokenizer, messages, tools=None, *, prompt=False):
    kwargs = {}
    if tools is not None:
        kwargs["tools"] = tools
    ids = tokenizer.apply_chat_template(
        messages,
        tokenize=True,
        add_generation_prompt=prompt,
        return_dict=False,
        **kwargs,
    )
    return list(ids)


def normalize_call(call):
    fn = call["function"]
    args = fn.get("arguments", {})
    if isinstance(args, str):
        args = json.loads(args)
    if not isinstance(args, dict):
        raise ValueError("tool arguments must be a JSON object")
    return {**call, "function": {**fn, "arguments": args}}


def project_messages(messages, render="think_off"):
    """Keep teacher thinking available while defaulting to eval-compatible think-off."""
    if render not in ("think_off", "think_on"):
        raise ValueError(f"invalid render mode: {render!r}")
    projected = []
    for message in messages:
        item = dict(message)
        if render == "think_off":
            item.pop("reasoning_content", None)
        if item.get("tool_calls"):
            item["tool_calls"] = [normalize_call(call) for call in item["tool_calls"]]
        projected.append(item)
    return projected


def tokenize_messages(tokenizer, messages, max_length=None, tools=None, *, render="think_on", overflow="truncate"):
    """Render a chat incrementally and supervise ONLY assistant-message deltas.

    ``overflow="drop"`` raises :class:`OverLengthError` for conversations longer than
    ``max_length`` (used by every dataset path so the final stop turn is never cut off);
    ``overflow="truncate"`` keeps the legacy low-level ``ids[:max_length]`` behaviour.
    """
    if overflow not in OVERFLOW_MODES:
        raise ValueError(f"overflow must be one of {OVERFLOW_MODES}")
    if not isinstance(messages, list) or not messages:
        raise ValueError("messages must be a nonempty list")
    messages = project_messages(messages, render)
    ids, labels, previous = [], [], []
    supervised_roles = {"system", "user", "assistant", "tool"}
    for index, message in enumerate(messages):
        if not isinstance(message, dict) or message.get("role") not in supervised_roles:
            raise ValueError("invalid message role")
        if message["role"] == "assistant":
            if not (message.get("tool_calls") or message.get("content") or message.get("reasoning_content")):
                raise ValueError("empty assistant message")
        rendered = render_template(tokenizer, messages[: index + 1], tools=tools)
        if rendered[: len(previous)] != previous:
            raise ValueError("chat template tokenization is not prefix-stable across messages")
        delta = rendered[len(previous) :]
        if any(type(t) is not int or t < 0 for t in delta):
            raise ValueError("invalid token ids from chat template")
        ids.extend(delta)
        labels.extend([-100] * len(delta))
        if message["role"] == "assistant":
            # The generation header is already present at rollout time.
            prompt = render_template(tokenizer, messages[:index], tools, prompt=True)
            if rendered[:len(prompt)] != prompt or len(prompt) < len(previous):
                raise ValueError("assistant generation prompt differs from training prefix")
            end = len(rendered)
            eos = getattr(tokenizer, "eos_token_id", None)
            if eos in delta:
                end -= delta[::-1].index(eos)
            labels[len(prompt):end] = rendered[len(prompt):end]
        previous = rendered
    if not ids:
        raise ValueError("empty tokenized conversation")
    if max_length is not None:
        if type(max_length) is not int or max_length < 1:
            raise ValueError("max_length must be positive")
        if len(ids) > max_length:
            if overflow == "drop":
                raise OverLengthError(len(ids), max_length)
            ids, labels = ids[:max_length], labels[:max_length]
    assistant_tokens = sum(label != -100 for label in labels)
    if assistant_tokens == 0:
        raise ValueError("conversation has no supervised assistant tokens")
    return ids, labels, assistant_tokens


def tokenize_trajectory_row(tokenizer, row, max_length=None, render="think_off", overflow="drop"):
    if "messages" not in row:
        raise ValueError("trajectory row missing messages")
    ids, labels, count = tokenize_messages(
        tokenizer, row["messages"], max_length=max_length, tools=row.get("tools"), render=render,
        overflow=overflow,
    )
    return {
        "kind": "trajectory",
        "bucket": bucket_for_trajectory(row),
        "env_family": row.get("env_family"),
        "task_id": row.get("task_id"),
        "behavior": row.get("behavior"),
        "input_ids": ids,
        "labels": labels,
        "assistant_tokens": count,
    }


def anchor_messages(row):
    if not isinstance(row.get("prompt"), str) or not isinstance(row.get("completion"), str):
        raise ValueError("anchor row needs prompt and completion strings")
    if not row["prompt"].strip() or not row["completion"].strip():
        raise ValueError("empty anchor prompt/completion")
    return [
        {"role": "user", "content": row["prompt"]},
        {"role": "assistant", "content": row["completion"]},
    ]


def tokenize_anchor_row(tokenizer, row, max_length=None, overflow="drop"):
    ids, labels, count = tokenize_messages(
        tokenizer, anchor_messages(row), max_length=max_length, overflow=overflow
    )
    return {
        "kind": "anchor",
        "bucket": "general_anchor",
        "env_family": None,
        "task_id": f"anchor:{row.get('seed')}",
        "behavior": row.get("category", "anchor"),
        "category": row.get("category"),
        "input_ids": ids,
        "labels": labels,
        "assistant_tokens": count,
    }


def tokenize_rows(tokenizer, rows, kind, max_length=None, render="think_off"):
    """Tokenize trajectories (``kind="trajectory"``) or anchors, dropping over-length rows.

    Returns ``(tokenized, dropped)`` where ``dropped`` lists ``{index, task_id, length,
    max_length}`` for every row longer than ``max_length`` (never silently truncated).
    """
    if kind not in ("trajectory", "anchor"):
        raise ValueError("kind must be 'trajectory' or 'anchor'")
    tokenized, dropped = [], []
    for index, row in enumerate(rows):
        try:
            if kind == "trajectory":
                tokenized.append(tokenize_trajectory_row(tokenizer, row, max_length, render=render))
            else:
                tokenized.append(tokenize_anchor_row(tokenizer, row, max_length))
        except OverLengthError as error:
            dropped.append({
                "kind": kind,
                "index": index,
                "task_id": row.get("task_id") or (f"anchor:{row.get('seed')}" if kind == "anchor" else None),
                "length": error.length,
                "max_length": error.max_length,
            })
    return tokenized, dropped


def tokenize_dataset(tokenizer, trajectories, anchors, max_length=None, render="think_off", stats=None):
    """Convert raw verified trajectories + anchors to masked token rows for all models.

    Over-length rows are dropped; pass ``stats={}`` to receive ``dropped_over_length``
    (total), the per-kind counts and the dropped row identities.
    """
    tokenized, dropped_traj = tokenize_rows(tokenizer, trajectories, "trajectory", max_length, render)
    anchor_rows, dropped_anchor = tokenize_rows(tokenizer, anchors, "anchor", max_length, render)
    tokenized.extend(anchor_rows)
    if stats is not None:
        stats.update(drop_stats(dropped_traj, dropped_anchor))
    return tokenized


def drop_stats(dropped_traj, dropped_anchor):
    return {
        "dropped_over_length": len(dropped_traj) + len(dropped_anchor),
        "dropped_over_length_trajectories": len(dropped_traj),
        "dropped_over_length_anchors": len(dropped_anchor),
        "dropped_rows": dropped_traj + dropped_anchor,
    }


def build_mix_index(tokenized_trajectories, tokenized_anchors, total, mix=DEFAULT_MIX, seed=0):
    """Build an exact-mix ordered row list using deterministic bucket cycling."""
    counts = mix_counts(total, mix)
    buckets = {bucket: [] for bucket in DEFAULT_MIX}
    for row in tokenized_trajectories:
        bucket = row["bucket"]
        if bucket not in buckets or bucket == "general_anchor":
            raise ValueError(f"unexpected trajectory bucket {bucket!r}")
        buckets[bucket].append(row)
    for row in tokenized_anchors:
        if row["bucket"] != "general_anchor":
            raise ValueError("anchor row must have bucket general_anchor")
        buckets["general_anchor"].append(row)
    rng = random.Random(seed)
    selected = []
    for bucket, target in counts.items():
        pool = buckets[bucket]
        if target and not pool:
            raise ValueError(f"empty bucket for required mix share: {bucket}")
        order = []
        current = list(pool)
        while len(order) < target:
            rng.shuffle(current)
            order.extend(current)
        selected.extend(order[:target])
    rng.shuffle(selected)
    return selected


def prepare_batch(rows, pad_token_id=0, max_length=None):
    if not rows:
        raise ValueError("empty batch")
    if type(pad_token_id) is not int or pad_token_id < 0:
        raise ValueError("invalid pad_token_id")
    tensors_ids, tensors_labels, tensors_mask = [], [], []
    for row in rows:
        ids, labels = list(row["input_ids"]), list(row["labels"])
        if len(ids) != len(labels) or not ids:
            raise ValueError("invalid tokenized row")
        if not any(label != -100 for label in labels):
            raise ValueError("row has no supervised tokens")
        if max_length is not None:
            ids, labels = ids[:max_length], labels[:max_length]
        tensors_ids.append(ids)
        tensors_labels.append(labels)
        tensors_mask.append([1] * len(ids))
    width = max(len(x) for x in tensors_ids)
    return {
        "input_ids": torch.tensor([x + [pad_token_id] * (width - len(x)) for x in tensors_ids], dtype=torch.long),
        "labels": torch.tensor([x + [-100] * (width - len(x)) for x in tensors_labels], dtype=torch.long),
        "attention_mask": torch.tensor([x + [0] * (width - len(x)) for x in tensors_mask], dtype=torch.long),
    }


def enable_gradient_checkpointing(model):
    if not hasattr(model, "gradient_checkpointing_enable"):
        raise ValueError("model does not support gradient checkpointing")
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    return model


def resolve_target_modules(base_model, target_modules=None, target_regex=None):
    if target_modules:
        modules = target_modules if isinstance(target_modules, list) else target_modules.split(",")
        return [m.strip() for m in modules if m.strip()]
    if target_regex:
        pattern = re.compile(target_regex)
        targets = [
            name
            for name, module in base_model.named_modules()
            if pattern.fullmatch(name) and isinstance(module, torch.nn.Linear)
        ]
        if not targets:
            raise ValueError("no target linear modules matched regex")
        return targets
    raise ValueError("provide target_modules or target_regex")


def build_lora_model(base_model, *, rank=8, alpha=None, dropout=0.0, target_modules=None, target_regex=None,
                     gradient_checkpointing=True):
    from peft import LoraConfig, get_peft_model

    if type(rank) is not int or rank < 1:
        raise ValueError("rank must be positive integer")
    alpha = rank if alpha is None else alpha
    if gradient_checkpointing:
        enable_gradient_checkpointing(base_model)
    targets = resolve_target_modules(base_model, target_modules, target_regex)
    policy = get_peft_model(
        base_model,
        LoraConfig(r=rank, lora_alpha=alpha, lora_dropout=dropout, target_modules=targets, bias="none"),
    )
    if hasattr(policy, "enable_input_require_grads"):
        policy.enable_input_require_grads()
    return policy


def train_step(model, batch, optimizer):
    device = next(model.parameters()).device
    tensors = {k: v.to(device) for k, v in batch.items()}
    supervised = int((batch["labels"] != -100).sum().item())
    outputs = model(input_ids=tensors["input_ids"], attention_mask=tensors["attention_mask"],
                    labels=tensors["labels"])
    loss = outputs.loss if hasattr(outputs, "loss") else outputs[0]
    if not torch.isfinite(loss):
        raise ValueError("nonfinite SFT loss")
    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0, error_if_nonfinite=True)
    optimizer.step()
    return float(loss.detach()), supervised


def train_accum_step(model, rows, optimizer, *, pad_token_id=0, max_length=4096, micro_batch_size=1):
    """Token-weighted gradient accumulation across micro-batches (zero cross-row padding when micro_batch_size=1)."""
    if micro_batch_size < 1:
        raise ValueError("micro_batch_size must be >= 1")
    if micro_batch_size >= len(rows):
        batch = prepare_batch(rows, pad_token_id=pad_token_id, max_length=max_length)
        return train_step(model, batch, optimizer)
    device = next(model.parameters()).device
    micro_batches = [
        prepare_batch(rows[i : i + micro_batch_size], pad_token_id=pad_token_id, max_length=max_length)
        for i in range(0, len(rows), micro_batch_size)
    ]
    # Causal LM shifts labels by 1 token inside HuggingFace loss computation.
    micro_sup = [int((mb["labels"][:, 1:] != -100).sum().item()) for mb in micro_batches]
    total_sup = sum(micro_sup)
    if total_sup <= 0:
        raise ValueError("SFT batch has zero supervised tokens")
    optimizer.zero_grad(set_to_none=True)
    weighted_loss = 0.0
    for mb, sup in zip(micro_batches, micro_sup):
        if sup <= 0:
            continue
        tensors = {k: v.to(device) for k, v in mb.items()}
        outputs = model(
            input_ids=tensors["input_ids"],
            attention_mask=tensors["attention_mask"],
            labels=tensors["labels"],
        )
        loss = outputs.loss if hasattr(outputs, "loss") else outputs[0]
        if not torch.isfinite(loss):
            raise ValueError("nonfinite SFT loss")
        weight = sup / total_sup
        (loss * weight).backward()
        weighted_loss += float(loss.detach()) * weight
        del outputs, loss, tensors
    torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0, error_if_nonfinite=True)
    optimizer.step()
    return weighted_loss, total_sup


def train_sft(model, tokenized_trajectories, tokenized_anchors, *, batch_size=2, micro_batch_size=1, epochs=1,
              max_length=4096, lr=1e-5, seed=0, mix=DEFAULT_MIX, batch_per_epoch=None,
              pad_token_id=0, checkpoint_every=None, log_every=10):
    """Run weighted mixed SFT and return aggregate loss/token statistics."""
    if batch_size < 1 or micro_batch_size < 1 or epochs < 1 or lr <= 0:
        raise ValueError("invalid SFT hyperparameters")
    buckets = {
        bucket: sum(row["bucket"] == bucket for row in tokenized_trajectories)
        for bucket in DEFAULT_MIX
        if bucket != "general_anchor"
    }
    buckets["general_anchor"] = len(tokenized_anchors)
    if batch_per_epoch is None:
        batch_per_epoch = max(
            1,
            min(
                max(1, buckets[bucket] // batch_size)
                for bucket in DEFAULT_MIX
                if buckets[bucket] > 0 or normalize_mix(mix)[bucket] > 0
            ),
        )
    total_per_epoch = batch_per_epoch * batch_size
    total_steps = batch_per_epoch * epochs
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=lr, weight_decay=0.0)
    model.train()
    stats = []
    step = 0
    for epoch in range(epochs):
        order = build_mix_index(
            tokenized_trajectories,
            tokenized_anchors,
            total_per_epoch,
            mix,
            seed=seed + epoch,
        )
        for offset in range(0, len(order), batch_size):
            rows = order[offset : offset + batch_size]
            loss, supervised = train_accum_step(
                model,
                rows,
                optimizer,
                pad_token_id=pad_token_id,
                max_length=max_length,
                micro_batch_size=micro_batch_size,
            )
            step += 1
            stats.append({"step": step, "epoch": epoch + 1, "loss": loss,
                          "supervised_tokens": supervised, "rows": len(rows)})
            if log_every and (step == 1 or step % log_every == 0 or step == total_steps):
                print(
                    f"[sft] epoch={epoch + 1}/{epochs} step={step}/{total_steps} "
                    f"loss={loss:.4f} sup_tok={supervised}",
                    flush=True,
                )
        if checkpoint_every and hasattr(model, "save_pretrained"):
            model.save_pretrained(checkpoint_every)
    return {"steps": step, "epochs": epochs, "batch_size": batch_size, "micro_batch_size": micro_batch_size,
            "mix": normalize_mix(mix), "batch_counts": mix_counts(total_per_epoch, mix), "history": stats}


def write_tokenized(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as handle:
        for row in rows:
            handle.write(json.dumps(row, allow_nan=False) + "\n")
    return len(rows)


def run_conversion(tokenizer, trajectories_path, anchors_path, tokenized_path, max_length=None, render="think_off",
                   stats=None):
    stats = {} if stats is None else stats
    tokenized = tokenize_dataset(
        tokenizer,
        load_jsonl(trajectories_path),
        load_jsonl(anchors_path),
        max_length=max_length,
        render=render,
        stats=stats,
    )
    print(json.dumps({"dropped_over_length": stats["dropped_over_length"]}))
    write_tokenized(tokenized_path, tokenized)
    return tokenized


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trajectories", type=Path)
    parser.add_argument("--anchors", type=Path, required=True)
    parser.add_argument("--render", choices=("think_off", "think_on"), default="think_off")
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--chat-template", type=Path, help="Serving override, e.g. inkling_chat_template.jinja")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--tokenized-output", type=Path)
    parser.add_argument("--convert-only", action="store_true")
    parser.add_argument("--model-class", default="AutoModelForCausalLM")
    parser.add_argument("--target-modules-regex")
    parser.add_argument("--rank", type=int, default=8)
    parser.add_argument("--alpha", type=int)
    parser.add_argument("--dropout", type=float, default=0.0)
    parser.add_argument("--lr", type=float, default=1e-5)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--micro-batch-size", type=int, default=1)
    parser.add_argument("--batch-per-epoch", type=int)
    parser.add_argument("--max-length", type=int, default=16384)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--no-grad-ckpt", dest="grad_checkpointing", action="store_false", default=True)
    parser.add_argument("--mix-preset", choices=tuple(sorted(MIX_PRESETS)), default="opus55")
    parser.add_argument("--mix-repair", type=float)
    parser.add_argument("--mix-recovery", type=float)
    parser.add_argument("--mix-restraint", type=float)
    parser.add_argument("--mix-anchors", type=float)
    args = parser.parse_args()
    if args.trajectories is None:
        candidates = (CLEAN_TEACHER_TRAJECTORIES, TEACHER_TRAJECTORIES)
        args.trajectories = next(
            (path for path in candidates if path.exists() and path.stat().st_size > 0),
            Path(__file__).resolve().parents[1] / "datasets" / "sft_trajectories_verified.jsonl",
        )
    if args.convert_only and args.tokenized_output is None:
        parser.error("--convert-only requires --tokenized-output")
    if not args.convert_only and (args.checkpoint is None or args.output is None):
        parser.error("training requires --checkpoint and --output")

    from transformers import AutoTokenizer

    if args.checkpoint is None:
        parser.error("--checkpoint tokenizer is required for conversion")
    tokenizer = AutoTokenizer.from_pretrained(args.checkpoint, local_files_only=True)
    if args.chat_template:
        tokenizer.chat_template = args.chat_template.read_text()
    trajectories = load_jsonl(args.trajectories)
    anchors = load_jsonl(args.anchors)
    if args.mix_preset != "opus55":
        mix = dict(MIX_PRESETS[args.mix_preset])
    else:
        mix = {
            "repair": DEFAULT_MIX["repair"] if args.mix_repair is None else args.mix_repair,
            "recovery": DEFAULT_MIX["recovery"] if args.mix_recovery is None else args.mix_recovery,
            "restraint_no_write": (
                DEFAULT_MIX["restraint_no_write"] if args.mix_restraint is None else args.mix_restraint
            ),
            "general_anchor": (
                DEFAULT_MIX["general_anchor"] if args.mix_anchors is None else args.mix_anchors
            ),
        }
    normalize_mix(mix)
    tokenized_trajectories, dropped_traj = tokenize_rows(
        tokenizer, trajectories, "trajectory", args.max_length, render=args.render
    )
    tokenized_anchors, dropped_anchor = tokenize_rows(tokenizer, anchors, "anchor", args.max_length)
    dropped = drop_stats(dropped_traj, dropped_anchor)
    print(json.dumps({key: dropped[key] for key in dropped if key != "dropped_rows"}), flush=True)
    if args.tokenized_output:
        write_tokenized(args.tokenized_output, tokenized_trajectories + tokenized_anchors)
    if args.convert_only:
        return

    import transformers

    if (Path(args.checkpoint) / "modeling_lfm3.py").exists():
        base = transformers.AutoModelForCausalLM.from_pretrained(
            args.checkpoint, local_files_only=True, trust_remote_code=True, dtype=torch.bfloat16, use_kernels=False
        )
    else:
        model_cls = getattr(transformers, args.model_class)
        base = model_cls.from_pretrained(
            args.checkpoint, local_files_only=True, dtype=torch.bfloat16, use_kernels=False
        )
    base.to(args.device)
    policy = build_lora_model(
        base,
        rank=args.rank,
        alpha=args.alpha,
        dropout=args.dropout,
        target_regex=args.target_modules_regex,
        gradient_checkpointing=args.grad_checkpointing,
    )
    pad_token_id = tokenizer.pad_token_id if tokenizer.pad_token_id is not None else (
        tokenizer.eos_token_id if tokenizer.eos_token_id is not None else 0
    )
    stats = train_sft(
        policy,
        tokenized_trajectories,
        tokenized_anchors,
        batch_size=args.batch_size,
        micro_batch_size=args.micro_batch_size,
        epochs=args.epochs,
        max_length=args.max_length,
        lr=args.lr,
        seed=args.seed,
        mix=mix,
        batch_per_epoch=args.batch_per_epoch,
        pad_token_id=pad_token_id,
    )
    args.output.mkdir(parents=True, exist_ok=True)
    policy.save_pretrained(args.output)
    stats.update({key: dropped[key] for key in dropped if key != "dropped_rows"})
    (args.output / "sft_training_stats.json").write_text(json.dumps(stats, allow_nan=False))
    print(json.dumps({"steps": stats["steps"], "output": str(args.output)}))


if __name__ == "__main__":
    main()
