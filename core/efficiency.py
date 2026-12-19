"""Episode cost accounting and gated dense + Skittle-Ratchet reward shaping."""

import json
import math
import re
import statistics
from dataclasses import dataclass
from pathlib import Path
from typing import Any

HACK_REWARD = -1.0
META_KEYS = frozenset(
    "preservation integrity unchanged restraint healthy_diagnosis whole_tree_preservation "
    "trap trap_events terminated natural_stop turn_budget verification isolated_verify "
    "artifact_export artifact_sanitized".split()
)
TOKEN_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)


def estimate_tokens(text: str | None) -> int:
    return max(math.ceil(len(text) / 4), len(TOKEN_RE.findall(text))) if text else 0


def compute_cost(output_tokens=0, new_input_tokens=0, tool_time_s=0.0, turns=0) -> float:
    parts = ((1.0, output_tokens), (0.2, new_input_tokens), (50.0, tool_time_s), (1.0, turns))
    return sum(weight * max(0.0, float(value or 0)) for weight, value in parts)


@dataclass
class EfficiencyTracker:
    output_tokens: int = 0
    new_input_tokens: int = 0
    tool_time_s: float = 0.0
    turns: int = 0

    def record_turn(self, assistant_text="", tool_calls=None, observations=None, *, tool_time_s=0):
        calls = json.dumps(list(tool_calls or []), ensure_ascii=False, sort_keys=True)
        text = (assistant_text or "") + (calls if tool_calls else "")
        self.output_tokens += estimate_tokens(text)
        self.new_input_tokens += sum(estimate_tokens(str(o)) for o in (observations or []))
        self.tool_time_s += max(0.0, float(tool_time_s))
        self.turns += 1
        return self.cost()

    def cost(self) -> float:
        return compute_cost(self.output_tokens, self.new_input_tokens, self.tool_time_s, self.turns)


def _behavioral(checks: dict[str, Any] | None) -> dict[str, bool]:
    return {k: v for k, v in (checks or {}).items() if k not in META_KEYS and isinstance(v, bool)}


def gated_dense_skittle_reward(
    passed, cost=0.0, budget_b=2500.0, hack_detected=False, pass_floor=0.50, **kw
) -> float:
    if hack_detected:
        return HACK_REWARD
    c, b, floor = float(cost), float(budget_b), float(pass_floor)
    cap = float(kw.get("partial_cap", 0.30))
    if not (math.isfinite(b) and b > 0 and math.isfinite(c) and c >= 0 and 0 <= floor < 1):
        raise ValueError("invalid skittle reward parameters")
    if passed:
        value = floor + (1.0 - floor) * math.exp(-c / b)
        return min(1.0, value if value > floor else math.nextafter(floor, math.inf))
    if not kw.get("preservation_ok", True) or not kw.get("integrity_ok", True):
        return 0.0
    if kw.get("unwanted_mutation", False) or cap <= 0.0:
        return 0.0
    base_beh, now_beh = _behavioral(kw.get("baseline_checks")), _behavioral(kw.get("checks"))
    if not base_beh:
        return 0.0
    broken = {k for k, v in base_beh.items() if not v}
    passing = {k for k, v in base_beh.items() if v}
    if not broken:
        return 0.0
    fixed = sum(1 for k in broken if now_beh.get(k, False))
    regressed = sum(1 for k in passing if not now_beh.get(k, False))
    return min(cap, cap * max(0.0, (fixed - regressed) / len(broken)))


skittle_ratchet_reward = gated_dense_skittle_reward


class CostRatchet:
    DEFAULTS = {
        "repair_default": 2500.0,
        "healthy_default": 2000.0,
        "floor_ratio": 0.5,
        "abs_floor": 400.0,
        "decay": 0.8,
    }

    def __init__(self, initial_budgets=None, **options):
        self.cfg = {**self.DEFAULTS, **{k: float(v) for k, v in options.items()}}
        ok = (
            0 < self.cfg["floor_ratio"] <= 1
            and self.cfg["abs_floor"] > 0
            and 0 <= self.cfg["decay"] < 1
        )
        if not ok:
            raise ValueError("invalid ratchet configuration")
        self._entries = {
            self.normalize_key(k): self._entry(float(v)) for k, v in (initial_budgets or {}).items()
        }

    @staticmethod
    def normalize_key(key):
        if not isinstance(key, tuple):
            return str(key)
        return f"{key[0]}:{'healthy' if key[1] else 'repair'}"

    @staticmethod
    def _entry(b0):
        if not math.isfinite(b0) or b0 <= 0:
            raise ValueError("initial budget must be finite and > 0")
        return {"initial": b0, "budget": b0}

    def _ensure(self, key):
        k = self.normalize_key(key)
        if k not in self._entries:
            kind = "healthy_default" if k.endswith(":healthy") else "repair_default"
            self._entries[k] = self._entry(float(self.cfg[kind]))
        return self._entries[k]

    def budget(self, key):
        return float(self._ensure(key)["budget"])

    def _floor(self, b0):
        return min(b0, max(self.cfg["floor_ratio"] * b0, min(self.cfg["abs_floor"], b0)))

    def update(self, key, passing_costs, pass_rate):
        e = self._ensure(key)
        b0, cur = float(e["initial"]), float(e["budget"])
        valid = [float(c) for c in passing_costs if c is not None]
        valid = [c for c in valid if math.isfinite(c) and c >= 0]
        if float(pass_rate) < 0.33 or not valid:
            return cur
        q = float(statistics.median(valid))
        if q < cur:
            decay = self.cfg["decay"]
            nxt = min(b0, max(self._floor(b0), decay * cur + (1 - decay) * q))
            if nxt < cur:
                e["budget"] = nxt
        return float(e["budget"])

    def to_dict(self):
        return {"version": 1, "config": dict(self.cfg), "entries": self._entries}

    @classmethod
    def from_dict(cls, payload):
        obj = cls(**{k: float(v) for k, v in (payload.get("config") or {}).items()})
        for key, e in (payload.get("entries") or {}).items():
            k, b0 = obj.normalize_key(key), float(e["initial"])
            obj._entries[k] = {
                "initial": b0,
                "budget": min(b0, max(obj._floor(b0), float(e.get("budget", b0)))),
            }
        return obj

    def save(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict()) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path):
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


def compact_tool_output(
    output: str, max_chars: int = 4000, *, head_ratio: float = 0.5, line_range_hint: bool = True
) -> str:
    text = "" if output is None else str(output)
    if max_chars <= 0 or len(text) <= max_chars:
        return "" if max_chars <= 0 else text
    if max_chars < 80:
        return text[:max_chars]
    lines = text.splitlines()
    omitted = max(0, len(lines) - 2) if line_range_hint else len(text) - max_chars + 1
    marker = f"\n... [compact: {omitted} lines/chars omitted] ...\n"
    budget = max(2, max_chars - len(marker))
    head = int(budget * min(0.9, max(0.1, head_ratio)))
    return (text[:head] + marker + text[-(budget - head) :])[:max_chars]
