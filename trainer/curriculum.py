"""Sample fresh tasks. Only the k independent attempts at one task share its seed."""

from collections import defaultdict, deque
from dataclasses import dataclass
from itertools import cycle
from math import isfinite

from envs._sampling import is_healthy


@dataclass(frozen=True)
class Task:
    env_family: str
    seed: int
    tier: int
    split: str = "train"

    def is_restraint(self):
        return is_healthy(self.env_family, self.seed, self.tier)

    def __post_init__(self):
        if not self.env_family or type(self.tier) is not int or not 1 <= self.tier <= 4:
            raise ValueError("invalid family or tier")
        if type(self.seed) is int:
            if self.split == "train" and self.seed >= 100_000:
                return
            if self.split == "dev" and 10_000 <= self.seed < 100_000:
                return
        raise ValueError("invalid seed partition (eval is external)")


def mixed(rewards):
    if len(rewards) < 2 or any(not isfinite(r) or not 0 <= r <= 1 for r in rewards):
        raise ValueError("expected at least two finite [0,1] rewards")
    return min(rewards) < max(rewards)


class Curriculum:
    """Track rolling empirical pass@k (fraction of groups with any success)."""

    def __init__(self, families, start_seed=100_000, window=8):
        repair = list(dict.fromkeys(families))
        if not repair or window < 1:
            raise ValueError("provide repair task families and a positive window")
        Task(repair[0], start_seed, 1)
        self.restraints = cycle(repair)
        self.families = cycle(repair)
        self.next_seed = start_seed
        self.window = window
        self.tiers = defaultdict(lambda: 1)
        self.history = defaultdict(lambda: deque(maxlen=window))

    def batch(self, groups):
        if groups < 2:
            raise ValueError("reserve one restraint and at least one task group")
        return [self.draw(i == 0) for i in range(groups)]

    def draw(self, restraint):
        family = next(self.restraints if restraint else self.families)
        for _ in range(256):
            task = Task(family, self.next_seed, self.tiers[family])
            self.next_seed += 1
            if task.is_restraint() == restraint:
                return task
        raise RuntimeError(f"no matching seed for {family}, restraint={restraint}")

    def pass_at_k(self, family, tier):
        results = self.history[family, tier]
        return sum(results) / len(results) if results else None

    def record(self, task, rewards):
        """Return eligibility for training, updating difficulty even on rejected groups."""
        if task.split != "train":
            raise ValueError("dev cannot influence curriculum")
        # A partial group may teach contrasts, but cannot establish failure at k.
        valid = [r for r in rewards if r is not None]
        if len(valid) < 2:
            return False
        eligible = mixed(valid)
        if len(valid) != len(rewards) and not any(valid):
            return False
        family, tier = task.env_family, task.tier
        history = self.history[family, tier]
        history.append(any(r == 1 for r in rewards))
        if self.tiers[family] == tier:
            target = tier
            if not history[-1]:
                target = max(1, tier - 1)
            elif len(history) == self.window and self.pass_at_k(family, tier) > 0.75:
                target = min(4, tier + 1)
            if target != tier:
                self.tiers[family] = target
                self.history[family, target].clear()
        return eligible
