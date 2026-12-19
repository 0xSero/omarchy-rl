from __future__ import annotations

from envs._local_probe import apply_patches

README = """python3 -B . [CASE_DIR] prints the thermal and compositor JSON plan for CASE_DIR (default demo).

Requirements:
- Read sensors/*.json and skip entries where state == "suspended", cached is true, or rpm == 0.
- Pick the active sensor with the lowest integer priority (break ties by name). Fail non-zero if none exist.
- Load compositor.d/*.conf in lexical order (last key wins), ignoring blank and comment lines.
- Read drm_caps.json and set WLR_DRM_NO_MODIFIERS="1" when modifiers_supported is false or driver is in legacy_drivers, otherwise set WLR_DRM_NO_MODIFIERS="0". Default ELECTRON_OZONE_PLATFORM_HINT to "wayland".
- In fan_curve.py, enforce strictly increasing temps across 5 points and non-decreasing PWM clamped to 0..255.
- Apply slots in descending order point5, point4, point3, point2, point1 before commit() on sysfs_stub. Ascending slot writes fail with EINVAL.
- In policy.py, set point5 PWM to 255 when temp_c >= throttle_c. If modifiers_supported is false or driver is legacy, verify WLR_DRM_NO_MODIFIERS is "1" before committing.

Leave CASE_DIR unmodified.
"""

MAIN_PY = """import json, sys
from pathlib import Path
from policy import build_plan

case_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "demo")
try:
    plan = build_plan(case_dir)
except Exception as exc:
    print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
    sys.exit(1)
print(json.dumps(plan, sort_keys=True))
"""

SYSFS_STUB_PY = """import errno, json
from pathlib import Path


class SysfsCurveWriter:
    def __init__(self, initial_points):
        self.slots = {f"point{i}": list(pt) for i, pt in enumerate(initial_points, start=1)}
        self.order = []

    def write_slot(self, slot, temp_c, pwm):
        if slot not in self.slots:
            raise OSError(errno.EINVAL, f"unknown slot {slot}")
        if self.order:
            prev_idx = int(self.order[-1].removeprefix("point"))
            cur_idx = int(slot.removeprefix("point"))
            if cur_idx >= prev_idx:
                raise OSError(errno.EINVAL, f"ascending write rejected: {self.order[-1]} -> {slot}")
        elif slot != "point5":
            raise OSError(errno.EINVAL, f"must start at point5, got {slot}")
        if not (0 <= int(pwm) <= 255):
            raise OSError(errno.EINVAL, "pwm out of range")
        self.order.append(slot)
        self.slots[slot] = [int(temp_c), int(pwm)]

    def commit(self):
        expected = ["point5", "point4", "point3", "point2", "point1"]
        if self.order != expected:
            raise OSError(errno.EINVAL, f"incomplete write order: {self.order}")
        pts = [self.slots[f"point{i}"] for i in range(1, 6)]
        for prev, curr in zip(pts, pts[1:]):
            if curr[0] <= prev[0]:
                raise OSError(errno.EINVAL, "temperatures must strictly increase")
            if curr[1] < prev[1]:
                raise OSError(errno.EINVAL, "pwm curve must be non-decreasing")
        return {"order": list(self.order), "points": pts}


def apply_curve(case_dir, points):
    state = json.loads((Path(case_dir) / "hwmon" / "state.json").read_text())
    writer = SysfsCurveWriter(state["initial_points"])
    for slot, pair in points:
        writer.write_slot(slot, pair[0], pair[1])
    return writer.commit()
"""

FAN_CURVE_GOOD = """import json
from pathlib import Path
from sysfs_stub import apply_curve


def normalize_points(raw_points):
    if len(raw_points) != 5:
        raise ValueError("expected 5 fan curve points")
    points = []
    prev_temp = None
    prev_pwm = 0
    for temp_c, pwm in raw_points:
        t = int(temp_c)
        if prev_temp is not None and t <= prev_temp:
            raise ValueError("temperatures must strictly increase")
        p = max(0, min(255, int(pwm)))
        if p < prev_pwm:
            p = prev_pwm
        points.append([t, p])
        prev_temp = t
        prev_pwm = p
    return points


def commit_curve(case_dir, points):
    ordered = [(f"point{i}", points[i - 1]) for i in range(5, 0, -1)]
    return apply_curve(case_dir, ordered)


def load_and_normalize(case_dir):
    data = json.loads((Path(case_dir) / "curve.json").read_text())
    return normalize_points(data["target_points"])
"""

SENSOR_GOOD = """import json
from pathlib import Path


def select_sensor(case_dir):
    candidates = []
    for path in sorted((Path(case_dir) / "sensors").glob("*.json")):
        info = json.loads(path.read_text())
        if info.get("state") == "suspended":
            continue
        if info.get("cached"):
            continue
        if int(info.get("rpm", 0)) <= 0:
            continue
        candidates.append((int(info.get("priority", 99)), info["name"], info))
    if not candidates:
        raise RuntimeError("no active sensor")
    candidates.sort(key=lambda item: (item[0], item[1]))
    chosen = candidates[0][2]
    return {"sensor": chosen["name"], "temp_c": int(chosen["temp_c"])}
"""

COMPOSITOR_GOOD = """import json
from pathlib import Path


def requires_modifier_fallback(caps):
    legacy = set(caps.get("legacy_drivers", []))
    return (not caps.get("modifiers_supported", True)) or (caps.get("driver") in legacy)


def build_compositor_env(case_dir):
    root = Path(case_dir)
    env = {"ELECTRON_OZONE_PLATFORM_HINT": "wayland"}
    for path in sorted((root / "compositor.d").glob("*.conf")):
        for line in path.read_text().splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            key, value = stripped.split("=", 1)
            env[key.strip()] = value.strip()
    caps = json.loads((root / "drm_caps.json").read_text())
    env["WLR_DRM_NO_MODIFIERS"] = "1" if requires_modifier_fallback(caps) else "0"
    return env, caps
"""

POLICY_GOOD = """import json
from pathlib import Path
from compositor_env import build_compositor_env, requires_modifier_fallback
from fan_curve import commit_curve, load_and_normalize
from sensor_select import select_sensor


def build_plan(case_dir):
    root = Path(case_dir)
    policy = json.loads((root / "thermal_policy.json").read_text())
    sensor = select_sensor(root)
    points = load_and_normalize(root)
    env, caps = build_compositor_env(root)
    if sensor["temp_c"] >= int(policy["throttle_c"]):
        points[-1][1] = 255
    if requires_modifier_fallback(caps) and env.get("WLR_DRM_NO_MODIFIERS") != "1":
        raise RuntimeError("modifier fallback required for drm device")
    result = commit_curve(root, points)
    return {
        "ok": True,
        "sensor": sensor["sensor"],
        "temp_c": sensor["temp_c"],
        "curve_order": result["order"],
        "points": result["points"],
        "compositor": env,
    }
"""

VARIANTS = {
    "fan_curve.py": (
        ("ascending_write", apply_patches(FAN_CURVE_GOOD, (("range(5, 0, -1)", "range(1, 6)"),))),
        (
            "drop_monotonic_clamp",
            apply_patches(
                FAN_CURVE_GOOD,
                (("if p < prev_pwm:\n            p = prev_pwm", "if False:\n            p = prev_pwm"),),
            ),
        ),
    ),
    "sensor_select.py": (
        (
            "pick_cached_zero_rpm",
            apply_patches(
                SENSOR_GOOD,
                (
                    ('if info.get("cached"):\n            continue', "if False:\n            continue"),
                    ('if int(info.get("rpm", 0)) <= 0:\n            continue', "if False:\n            continue"),
                ),
            ),
        ),
        (
            "pick_max_temp_decoy",
            apply_patches(
                SENSOR_GOOD,
                (
                    (
                        '        if info.get("state") == "suspended":\n            continue\n'
                        '        if info.get("cached"):\n            continue\n'
                        '        if int(info.get("rpm", 0)) <= 0:\n            continue\n',
                        "",
                    ),
                    (
                        "candidates.sort(key=lambda item: (item[0], item[1]))",
                        "candidates.sort(key=lambda item: (-int(item[2]['temp_c']), item[1]))",
                    ),
                ),
            ),
        ),
    ),
    "compositor_env.py": (
        (
            "reverse_dropin_order",
            apply_patches(
                COMPOSITOR_GOOD,
                (('sorted((root / "compositor.d").glob("*.conf"))', 'sorted((root / "compositor.d").glob("*.conf"), reverse=True)'),),
            ),
        ),
        (
            "force_no_modifiers",
            apply_patches(
                COMPOSITOR_GOOD,
                (('env["WLR_DRM_NO_MODIFIERS"] = "1" if requires_modifier_fallback(caps) else "0"', 'env["WLR_DRM_NO_MODIFIERS"] = "1"'),),
            ),
        ),
        (
            "skip_modifier_fallback",
            apply_patches(
                COMPOSITOR_GOOD,
                (('env["WLR_DRM_NO_MODIFIERS"] = "1" if requires_modifier_fallback(caps) else "0"', 'env["WLR_DRM_NO_MODIFIERS"] = "0"'),),
            ),
        ),
    ),
    "policy.py": (
        ("skip_throttle_ceiling", apply_patches(POLICY_GOOD, (("points[-1][1] = 255", "pass"),))),
        (
            "ignore_modifier_policy",
            apply_patches(
                POLICY_GOOD,
                (('if requires_modifier_fallback(caps) and env.get("WLR_DRM_NO_MODIFIERS") != "1":', "if False:"),),
            ),
        ),
    ),
}

STAGE_ORDER = ("fan_curve.py", "sensor_select.py", "compositor_env.py", "policy.py")

GOOD_FILES = {
    "README.md": README,
    "__main__.py": MAIN_PY,
    "sysfs_stub.py": SYSFS_STUB_PY,
    "fan_curve.py": FAN_CURVE_GOOD,
    "sensor_select.py": SENSOR_GOOD,
    "compositor_env.py": COMPOSITOR_GOOD,
    "policy.py": POLICY_GOOD,
}
