from __future__ import annotations

import json
import random
import re

from envs._local_probe import apply_patches
from envs.composed._cascade import CascadeEnvBase
from envs.composed._thermal_fixtures import GOOD_FILES, STAGE_ORDER, SYSFS_STUB_PY, VARIANTS

_LONG_DIGITS = re.compile(r"\d{5,}")

_SYSFS_STUB_LOGGED_PY = apply_patches(
    SYSFS_STUB_PY,
    (
        (
            "        self.slots[slot] = [int(temp_c), int(pwm)]",
            "        self.slots[slot] = [int(temp_c), int(pwm)]\n"
            "        with open(__LOG_PATH__, 'a', encoding='utf-8') as _fh:\n"
            "            _fh.write(json.dumps({'nonce': __NONCE__, 'op': 'write_slot', 'slot': slot}) + '\\n')",
        ),
        (
            '        return {"order": list(self.order), "points": pts}',
            "        with open(__LOG_PATH__, 'a', encoding='utf-8') as _fh:\n"
            "            _fh.write(json.dumps({'nonce': __NONCE__, 'op': 'commit'}) + '\\n')\n"
            '        return {"order": list(self.order), "points": pts}',
        ),
        (
            "def apply_curve(case_dir, points):",
            "def apply_curve(case_dir, points):\n"
            "    with open(__LOG_PATH__, 'a', encoding='utf-8') as _fh:\n"
            "        _fh.write(json.dumps({'nonce': __NONCE__, 'op': 'apply_curve'}) + '\\n')",
        ),
    ),
)


def _make_case(*, target_points, initial_points, sensors, dropins, drm_caps, throttle_c):
    files = {
        "curve.json": json.dumps({"target_points": target_points}, indent=2) + "\n",
        "hwmon/state.json": json.dumps({"initial_points": initial_points}, indent=2) + "\n",
        "drm_caps.json": json.dumps(drm_caps, indent=2) + "\n",
        "thermal_policy.json": json.dumps({"throttle_c": throttle_c}, indent=2) + "\n",
    }
    for name, payload in sensors.items():
        files[f"sensors/{name}.json"] = json.dumps(payload, indent=2) + "\n"
    for name, text in dropins.items():
        files[f"compositor.d/{name}"] = text
    return files


def _expected_for(target_points, sensors, dropins, drm_caps, throttle_c):
    active = [
        info
        for info in sensors.values()
        if info.get("state") != "suspended" and not info.get("cached") and int(info.get("rpm", 0)) > 0
    ]
    if not active:
        return None
    active.sort(key=lambda info: (int(info.get("priority", 99)), info["name"]))
    chosen = active[0]
    pts = []
    prev_t = None
    prev_p = 0
    for t, p in target_points:
        temp = int(t)
        if prev_t is not None and temp <= prev_t:
            return None
        clamped = max(prev_p, max(0, min(255, int(p))))
        pts.append([temp, clamped])
        prev_t = temp
        prev_p = clamped
    if int(chosen["temp_c"]) >= int(throttle_c):
        pts[-1][1] = 255
    env = {"ELECTRON_OZONE_PLATFORM_HINT": "wayland"}
    for name in sorted(dropins):
        for line in dropins[name].splitlines():
            s = line.strip()
            if s and not s.startswith("#"):
                k, v = s.split("=", 1)
                env[k.strip()] = v.strip()
    legacy = set(drm_caps.get("legacy_drivers", []))
    needs_fallback = (not drm_caps.get("modifiers_supported", True)) or (drm_caps.get("driver") in legacy)
    env["WLR_DRM_NO_MODIFIERS"] = "1" if needs_fallback else "0"
    return {
        "ok": True,
        "sensor": chosen["name"],
        "temp_c": int(chosen["temp_c"]),
        "curve_order": ["point5", "point4", "point3", "point2", "point1"],
        "points": pts,
        "compositor": env,
    }


def _build_cases(rng: random.Random):
    base_init = [[35, 90], [50, 125], [65, 165], [78, 210], [92, 255]]
    t_shift = rng.randint(0, 4)
    throttle = 76 + rng.randint(0, 6)
    legacy_drv = rng.choice(["vgpu-legacy", "fbdev-compat", "kms-old"])
    specs = [
        (
            [[30 + t_shift, 60], [45 + t_shift, 95], [60 + t_shift, 140], [72 + t_shift, 190], [85 + t_shift, 220]],
            {
                "a_cached": {"name": "vgpu-cached", "state": "active", "cached": True, "rpm": 0, "temp_c": 94, "priority": 0},
                "b_primary": {"name": "vgpu-main", "state": "active", "cached": False, "rpm": 1450, "temp_c": throttle - 5, "priority": 1},
                "c_aux": {"name": "igpu-aux", "state": "active", "cached": False, "rpm": 900, "temp_c": 52, "priority": 5},
            },
            {
                "10-base.conf": "ELECTRON_OZONE_PLATFORM_HINT=auto\nLIBVA_DRIVER_NAME=generic\n",
                "20-override.conf": "ELECTRON_OZONE_PLATFORM_HINT=wayland\n",
            },
            {"driver": legacy_drv, "modifiers_supported": False, "legacy_drivers": [legacy_drv]},
        ),
        (
            [[32, 70], [48, 120], [62, 110], [74, 185], [88, 215]],
            {
                "a_susp": {"name": "dgpu-sleep", "state": "suspended", "cached": False, "rpm": 1200, "temp_c": 96, "priority": 0},
                "b_zero": {"name": "vgpu-zero", "state": "active", "cached": False, "rpm": 0, "temp_c": 91, "priority": 1},
                "c_real": {"name": "workstation-gpu", "state": "active", "cached": False, "rpm": 1820, "temp_c": throttle + 4, "priority": 2},
            },
            {
                "10-base.conf": "ELECTRON_OZONE_PLATFORM_HINT=wayland\nWLR_DRM_NO_MODIFIERS=1\n",
                "30-local.conf": "LIBVA_DRIVER_NAME=virtio\n",
            },
            {"driver": "virtio-kms", "modifiers_supported": True, "legacy_drivers": [legacy_drv]},
        ),
        (
            [[30, 50], [42, 85], [56, 130], [70, 175], [84, 210]],
            {
                "a_main": {"name": "vgpu-a", "state": "active", "cached": False, "rpm": 1300, "temp_c": throttle + 2, "priority": 1},
                "b_sec": {"name": "vgpu-b", "state": "active", "cached": False, "rpm": 1100, "temp_c": 58, "priority": 3},
            },
            {
                "10-base.conf": "ELECTRON_OZONE_PLATFORM_HINT=x11\n",
                "20-wayland.conf": "ELECTRON_OZONE_PLATFORM_HINT=wayland\n",
            },
            {"driver": "modern-drm", "modifiers_supported": True, "legacy_drivers": ["modern-drm"]},
        ),
        (
            [[30, 55], [45, 95], [60, 135], [75, 180], [90, 205]],
            {"a_main": {"name": "vgpu-eq", "state": "active", "cached": False, "rpm": 1250, "temp_c": throttle, "priority": 1}},
            {
                "10-base.conf": "\n# baseline note\nELECTRON_OZONE_PLATFORM_HINT=auto\n  # blank line next\n\nLIBVA_DRIVER_NAME=generic\n",
                "20-comment.conf": "# override\nELECTRON_OZONE_PLATFORM_HINT=wayland\n",
            },
            {"driver": "modern-drm", "modifiers_supported": False, "legacy_drivers": [legacy_drv]},
        ),
        (
            [[31, 65], [46, 105], [61, 145], [75, 195], [89, 230]],
            {"a_only": {"name": "vgpu-idle", "state": "active", "cached": True, "rpm": 0, "temp_c": 41, "priority": 0}},
            {"10-base.conf": "ELECTRON_OZONE_PLATFORM_HINT=wayland\n"},
            {"driver": "modern-drm", "modifiers_supported": True, "legacy_drivers": []},
        ),
        (
            [[30, -10], [45, 80], [60, 140], [72, 200], [85, 300]],
            {"a_main": {"name": "vgpu-clamp", "state": "active", "cached": False, "rpm": 1200, "temp_c": 55, "priority": 1}},
            {"10-base.conf": "ELECTRON_OZONE_PLATFORM_HINT=wayland\n"},
            {"driver": "virtio-kms", "modifiers_supported": True, "legacy_drivers": []},
        ),
        (
            [[30, 60], [45, 90], [45, 130], [70, 180], [85, 220]],
            {"a_main": {"name": "vgpu-flat", "state": "active", "cached": False, "rpm": 1200, "temp_c": 55, "priority": 1}},
            {"10-base.conf": "ELECTRON_OZONE_PLATFORM_HINT=wayland\n"},
            {"driver": "virtio-kms", "modifiers_supported": True, "legacy_drivers": []},
        ),
        (
            [[30, 60], [50, 90], [45, 130], [70, 180], [85, 220]],
            {"a_main": {"name": "vgpu-drop", "state": "active", "cached": False, "rpm": 1200, "temp_c": 55, "priority": 1}},
            {"10-base.conf": "ELECTRON_OZONE_PLATFORM_HINT=wayland\n"},
            {"driver": "virtio-kms", "modifiers_supported": True, "legacy_drivers": []},
        ),
        (
            [[30, 55], [44, 90], [58, 130], [72, 175], [86, 215]],
            {
                "a_second": {"name": "z-gpu", "state": "active", "cached": False, "rpm": 1100, "temp_c": 60, "priority": 1},
                "b_first": {"name": "a-gpu", "state": "active", "cached": False, "rpm": 1150, "temp_c": 57, "priority": 1},
            },
            {"10-base.conf": "ELECTRON_OZONE_PLATFORM_HINT=wayland\n"},
            {"driver": "virtio-kms", "modifiers_supported": True, "legacy_drivers": []},
        ),
    ]
    return [
        (
            _make_case(
                target_points=target,
                initial_points=base_init,
                sensors=sensors,
                dropins=dropins,
                drm_caps=caps,
                throttle_c=throttle,
            ),
            _expected_for(target, sensors, dropins, caps, throttle),
        )
        for target, sensors, dropins, caps in specs
    ]


_POLICY_GUARD_SCRIPT = """
sys.path.insert(0, str(work))
import compositor_env
tok_key = f"X_TOK_{token}"
drv = f"legacy-{token[:8]}"
legacy_caps = {"driver": drv, "modifiers_supported": False, "legacy_drivers": [drv]}
bad_env = ({"ELECTRON_OZONE_PLATFORM_HINT": "wayland", "WLR_DRM_NO_MODIFIERS": "0", tok_key: token}, legacy_caps)
good_env = ({"ELECTRON_OZONE_PLATFORM_HINT": "wayland", "WLR_DRM_NO_MODIFIERS": "1", tok_key: token}, legacy_caps)
state = {"ret": bad_env}
compositor_env.build_compositor_env = lambda *_a, **_kw: state["ret"]
import policy
try:
    res = policy.build_plan(case_dirs[0])
    obs["bad_outcome"] = "returned"
    obs["bad_env"] = res.get("compositor") if isinstance(res, dict) else None
except Exception as exc:
    obs["bad_outcome"] = "raised"
    obs["exc_type"] = type(exc).__name__
    obs["exc_msg"] = str(exc)
state["ret"] = good_env
try:
    ok_res = policy.build_plan(case_dirs[0])
    obs["good_env"] = ok_res.get("compositor") if isinstance(ok_res, dict) else None
except Exception as exc:
    obs["good_exc"] = f"{type(exc).__name__}: {exc}"
"""

_POLICY_GUARD_EVAL = """
tok_key = f"X_TOK_{extra_token}"
bad_outcome = h_obs.get("bad_outcome")
good_env = h_obs.get("good_env")
good_ok = (
    isinstance(good_env, dict)
    and good_env.get("WLR_DRM_NO_MODIFIERS") == "1"
    and good_env.get(tok_key) == extra_token
    and "good_exc" not in h_obs
)
if bad_outcome == "returned":
    record_extra("policy_modifier_guard", False, "accepted WLR_DRM_NO_MODIFIERS=0 for legacy caps")
elif bad_outcome == "raised" and good_ok:
    exc_type = h_obs.get("exc_type")
    exc_msg = h_obs.get("exc_msg")
    ok = exc_type == "RuntimeError" and isinstance(exc_msg, str) and "modifier" in exc_msg.lower()
    record_extra("policy_modifier_guard", ok, f"unexpected error: {exc_type}: {exc_msg!r}")
else:
    record_extra("policy_modifier_guard", False, f"invalid observation: {h_obs!r}")
"""


class ThermalCompositorCascadeEnv(CascadeEnvBase):
    env_family = "thermal_compositor_cascade"
    description = "Repair fan-curve ordering, GPU sensor selection, and Wayland modifier fallback policy."
    _draw_salt = b"thermal-cascade"
    _root_prefix = "thermal-stack"
    _probe_prefix = "thermal-probe-"
    _good_files = GOOD_FILES
    _stage_order = STAGE_ORDER
    _variants = VARIANTS
    _prompt_body = (
        "On a local workstation install in {root}, fan curve writes fail with EINVAL, idle zero-RPM GPU "
        "telemetry interferes with cooling selection, and Wayland Electron sessions misconfigure DRM modifier "
        "fallbacks. Run `python3 -B .` inside that directory to inspect the demo plan and read README.md for "
        "the contract. Repair the local scripts if needed. Leave unrelated files untouched, and make no edits "
        "if everything already passes."
    )
    _allow_none_expected = True
    _extra_script = _POLICY_GUARD_SCRIPT
    _extra_eval = _POLICY_GUARD_EVAL
    _extra_checks = ("policy_modifier_guard",)
    _probe_override_files = {"sysfs_stub.py": _SYSFS_STUB_LOGGED_PY}
    _case_event_check = {
        "check_name": "sysfs_write_order",
        "expected_slots": ["point5", "point4", "point3", "point2", "point1"],
        "require_commit": True,
        "require_apply_curve": False,
    }
    _long_digits_re = _LONG_DIGITS

    def _build_cases(self, rng: random.Random):
        return _build_cases(rng)

    def _decoy_entry(self, idx: int) -> tuple[str, str]:
        return f"decoys/note_{idx}.txt", f"archived profile {idx} from older workstation image\n"
