"""Offline gate. Rebuild explicitly via python -m core.build_manifest, then review and pin."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import struct
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .types import TaskInstance

MANIFEST = Path(__file__).with_name("eval_exclusion_manifest.json")
PIN = "2dc1d1cfa1792ebdef6b788e8482355bb700602edf547eab674d3dbf9aa7b4a0"

SEED_NAMESPACES = {
    "val": (10_000, 100_000),
    "train": (100_000, 500_000),
    "sft": (500_000, 600_000),
    "anchor": (600_000, 700_000),
    "release": (800_000, 900_000),
}
PUBLIC_FIXTURE_KEYS = {
    "params", "root", "protected", "blocks", "split", "editable", "mutable",
    "allowed_mutations", "allowed_prefixes", "target_files", "fixtures", "family",
    "category", "tier", "expect_no_mutation", "omarchy_anchor"}


def seed_in_split(seed, split):
    return split in SEED_NAMESPACES and type(seed) is int and SEED_NAMESPACES[split][0] <= seed < SEED_NAMESPACES[split][1]


def infer_split(seed):
    return next((k for k, (lo, hi) in SEED_NAMESPACES.items() if type(seed) is int and lo <= seed < hi), "train")


def sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def grams(text):
    text = normalize(text)
    for seq, sep in ((text, ""), (re.findall(r"\w+", text), " ")):
        yield {hashlib.sha256(sep.join(seq[i : i + 8]).encode()).digest()[:8] for i in range(len(seq) - 7)}


def pack(text):
    return [base64.b64encode(b"".join(sorted(g))).decode() for g in grams(text)]


@lru_cache(maxsize=1)
def _load():
    raw = MANIFEST.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError("untrusted exclusion manifest")
    data = json.loads(raw)
    prompts = data["prompts"]
    if not prompts or not data["tasks"]:
        raise ValueError("empty exclusion manifest")
    for key, pair in prompts.items():
        prompts[key] = tuple(
            frozenset(v for (v,) in struct.iter_unpack("8s", base64.b64decode(g, validate=True)))
            for g in pair
        )
    ids = set(data["tasks"]) | set(data["aliases"])
    markers = set(data["forbidden"]) | {
        s for s in ids if "-" in s or s.startswith("work.") or re.fullmatch(r"[a-f0-9]{12,}", s)
    }
    return (
        data,
        {s.casefold() for s in ids},
        re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(markers))) + r")(?!\w)", re.I),
    )


@dataclass(frozen=True)
class FirewallReport:
    passed: bool
    reasons: tuple[str, ...]
    max_jaccard: float

    @property
    def ok(self):
        return self.passed


def _leaks(value, visible, key="", public=False):
    # Paths and fixture inputs are public. A structured answer must not appear
    # as a whole, even though its individual fields may be observable evidence.
    if value is None or value == "" or value == {} or value == []:
        return False
    if isinstance(value, (dict, list, tuple)):
        if (not public or key == "params") and any(
            normalize(json.dumps(value, sort_keys=sort)).replace(" ", "") in visible.replace(" ", "")
            for sort in (False, True)
        ):
            return True
        if key == "expected_answer" and isinstance(value, dict) and len(value) > 1:
            return any(
                isinstance(v, (dict, list, tuple)) and _leaks(v, visible, "expected_answer", False)
                for v in value.values()
            )
        if isinstance(value, dict):
            for k, v in value.items():
                fixture = public or k in PUBLIC_FIXTURE_KEYS
                if re.search(
                    r"answer|secret|expected|verifier|assertion|hidden|solution|oracle|private|gold", k, re.I
                ):
                    fixture = False
                if _leaks(v, visible, k, fixture):
                    return True
            return False
        return any(_leaks(v, visible, key, public) for v in value)
    return not public and bool(re.search(r"(?<!\w)" + re.escape(normalize(str(value))) + r"(?!\w)", visible))


class ContaminationFirewall:
    def __init__(self, split="train", threshold=0.35):
        if split not in SEED_NAMESPACES or not 0 < threshold <= 1:
            raise ValueError("invalid split or threshold")
        self.split, self.threshold = split, threshold
        self.data, self.ids, self.markers = _load()

    def check_instance(self, instance: TaskInstance) -> FirewallReport:
        reasons = []
        seed = instance.seed
        if not seed_in_split(seed, self.split):
            reasons.append("seed_namespace")
        if instance.metadata.get("split", self.split) != self.split:
            reasons.append("split_mismatch")
        prompt = instance.prompt
        if not prompt.strip():
            reasons.append("empty_prompt")
        digest = sha(prompt)
        if digest in self.data["prompts"] or digest in self.data["extra_prompt_hashes"]:
            reasons.append("exact_prompt")
        candidate = tuple(grams(prompt))
        score = 0.0
        for pair in self.data["prompts"].values():
            for a, b in zip(candidate, pair):
                if a and b:
                    common = len(a & b)
                    score = max(score, common / (len(a) + len(b) - common))
        if score >= self.threshold:
            reasons.append("ngram_overlap")
        visible = normalize("\n".join([prompt, *instance.setup_files, *instance.setup_files.values()]))
        identity = normalize(f"{instance.task_id} {instance.env_family}")
        if (
            self.ids.intersection(re.split(r"[:\s]", identity))
            or self.markers.search(identity)
            or self.markers.search(visible)
        ):
            reasons.append("evaluation_identifier")
        if any(
            token in self.data["commits"]
            for token in re.findall(
                r"\b[a-f0-9]{40}\b", visible + " " + json.dumps(instance.metadata).lower()
            )
        ):
            reasons.append("evaluation_commit")
        # A repair can consist of deleting one line in the target. An
        # unchanged companion file isn't a solution to a multi-file repair.
        refs = instance.reference_files
        if (
            _leaks(instance.metadata, visible)
            or (instance.reference_script.strip() and normalize(instance.reference_script) in visible)
            or (refs and all(instance.setup_files.get(k) == v for k, v in refs.items()))
            or any(
                normalize(v) in normalize(prompt)
                or any(
                    normalize(v) in normalize(text)
                    for path, text in instance.setup_files.items()
                    if path != k
                )
                for k, v in refs.items()
                if v.strip() and instance.setup_files.get(k) != v
            )
        ):
            reasons.append("verifier_leak")
        return FirewallReport(not reasons, tuple(reasons), score)


@lru_cache(maxsize=8)
def _gate_for_split(split):
    return ContaminationFirewall(split)


def enforce_task_firewall(task: TaskInstance) -> TaskInstance:
    split = task.metadata.get("split")
    if split == "invalid":
        return task
    if split not in SEED_NAMESPACES:
        split = infer_split(task.seed)
    if getattr(task, "_firewall_checked", None) == split:
        return task
    report = _gate_for_split(split).check_instance(task)
    if report.reasons == ("seed_namespace",):
        task.metadata["split"] = "invalid"
        return task
    if not report.passed:
        raise ValueError((task.task_id, report.reasons))
    task.metadata.setdefault("split", split)
    object.__setattr__(task, "_firewall_checked", split)
    return task


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scan-dir", type=Path, required=True)
    parser.add_argument("--split", choices=tuple(SEED_NAMESPACES), default="train")
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    gate = ContaminationFirewall(args.split)
    start = args.seed if args.seed is not None else SEED_NAMESPACES[args.split][0]
    root = args.scan_dir.resolve(strict=True)

    def instances():
        from .registry import discover_envs

        if root.is_dir() and any(root.rglob("*.py")):
            for gen in discover_envs(root).values():
                for tier in gen.supported_tiers:
                    for seed in range(start, start + args.count):
                        yield gen.generate(seed, tier)
        paths = [root] if root.is_file() else sorted(root.rglob("*.json*"))
        required_keys = {"env_family", "seed", "tier", "task_id", "prompt"}
        for path in paths:
            if path.suffix not in (".json", ".jsonl"):
                continue
            with path.open() as f:
                rows = (json.loads(s) for s in f if s.strip()) if path.suffix == ".jsonl" else json.load(f)
                for row in [rows] if isinstance(rows, dict) else rows:
                    if root.is_dir() and (not isinstance(row, dict) or not required_keys.issubset(row)):
                        continue
                    yield TaskInstance(**row)

    total = failed = 0
    for instance in instances():
        total += 1
        report = gate.check_instance(instance)
        if not report.passed:
            failed += 1
            print(json.dumps({"task_id": instance.task_id, "reasons": report.reasons}))
    print(json.dumps({"scanned": total, "failed": failed, "split": args.split}))
    return int(not total or bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
