"""Build hardened public prompt manifests.

Healthy no-write episodes are drawn directly from each family's private-RNG
generator (``envs._sampling``), with a per-family quota that keeps every
family in the 15-25% healthy band in both train and validation.
"""

import argparse

from core.registry import discover_envs
from trainer.curriculum import Task
from . import SEEDS, check, write

HEALTHY_TARGET = 0.20


class SeedCursor:
    """Shared sequential cursor over one split's private seed partition."""

    def __init__(self, kind):
        self.seeds = iter(SEEDS[kind])
        self.kind = kind

    def draw(self, generator, name, tier, want_noop):
        for _ in range(4096):
            seed = next(self.seeds, None)
            if seed is None:
                raise ValueError(f"{self.kind}: seed partition exhausted")
            task = generator.generate(seed, tier)
            if (task.env_family, task.seed, task.tier) != (name, seed, tier):
                raise ValueError("generator identity mismatch")
            if task.expect_no_mutation == want_noop:
                return task
        raise ValueError(f"{name}: tier {tier}: no {'healthy' if want_noop else 'broken'} seed found")


def _planned_labels(total, healthy):
    """Spread ``healthy`` no-op slots evenly across ``total`` family slots."""
    healthy = min(total, max(healthy, round(total * HEALTHY_TARGET)))
    return [((i + 1) * healthy) // total > (i * healthy) // total for i in range(total)]


def tasks(registry, kind, count):
    cells = [(name, tier) for name, gen in sorted(registry.items()) for tier in gen.supported_tiers]
    if not cells or count < len(cells):
        raise ValueError("need at least one prompt per discovered family and tier")

    slots = []
    for index in range(count):
        slots.append(cells[index % len(cells)])
    by_family = {}
    for slot in slots:
        by_family.setdefault(slot[0], []).append(slot)

    plans = {}
    for family in sorted(by_family):
        family_slots = by_family[family]
        labels = _planned_labels(len(family_slots), round(len(family_slots) * HEALTHY_TARGET))
        for index, slot in enumerate(family_slots):
            plans.setdefault((slot[0], slot[1]), []).append(labels[index])
    cursor = SeedCursor(kind)
    for name, tier in slots:
        want_noop = plans[(name, tier)].pop(0)
        yield cursor.draw(registry[name], name, tier, want_noop)


def manifest(registry, kind, count):
    split = "dev" if kind == "val" else "train"
    for task in tasks(registry, kind, count):
        check(task, kind)
        identity = Task(task.env_family, task.seed, task.tier, split)
        yield {
            "prompt": task.prompt,
            "label": "",
            "metadata": vars(identity),
            "expect_no_mutation": task.expect_no_mutation,
        }


def complete_count(registry, requested):
    """Round up to a multiple of all discovered family/tier cells."""
    cells = sum(len(g.supported_tiers) for g in registry.values())
    return max(requested, ((requested + cells - 1) // cells) * cells)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=int, default=2400)
    parser.add_argument("--val", type=int, default=480)
    args = parser.parse_args()
    envs = discover_envs()
    targets = {"train": complete_count(envs, args.train), "val": complete_count(envs, args.val)}
    for kind in ("train", "val"):
        rows = manifest(envs, kind, targets[kind])
        written = list(rows)
        write(f"rl_prompts_{kind}.jsonl", written)
        print(kind, len(written), sorted(envs), flush=True)
