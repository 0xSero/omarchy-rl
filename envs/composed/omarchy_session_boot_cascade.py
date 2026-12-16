"""Omarchy login rehearsal against a private user-service status directory."""

from envs import _mutators as M
from .omarchy_dev_toolchain_cascade import SplitCascade


class SessionBootCascade(SplitCascade):
    env_family = "omarchy_session_boot_cascade"
    description = "Diagnose incomplete Omarchy 4.6 desktop startup."
    root = "/home/omarchy/session-workbench"
    symptom = "After signing in to Omarchy 4.6, I sometimes get only part of my usual desktop."
    preview = "bash login"

    validation_edits = (
        ("profile.sh", 'for profile in "$PROFILE"/env.d/*.conf; do',
         'profiles=("$PROFILE"/env.d/*.conf)\nfor profile in "${profiles[@]}"; do'),
        ("ready.sh", "for unit in xdg-desktop-portal xdg-desktop-portal-hyprland; do",
         'units=(xdg-desktop-portal xdg-desktop-portal-hyprland)\nfor unit in "${units[@]}"; do'),
        ("autostart.sh", "while read -r app; do",
         'mapfile -t apps < "$PROFILE/apps.list"\nfor app in "${apps[@]}"; do'),
        ("autostart.sh", 'done < "$PROFILE/apps.list"', "done"),
        ("policy.sh", "(( 0 < lock && lock < idle ))", "(( lock > 0 )) && (( lock < idle )) || exit 1"),
    )

    stages = (
        (
            M.unquote("profile.sh", '"$profile"', name="split_profile"),
            M.edit("profile.sh", "set -a", "set +a", name="local_only", category="user_manager_env"),
        ),
        (
            M.widen_guard("ready.sh", "== wayland", "== x11", name="session_type"),
            M.edit(
                "ready.sh",
                "xdg-desktop-portal-hyprland",
                "xdg-desktop-portal-gtk",
                name="wrong_backend",
                category="config_section",
            ),
        ),
        (
            M.edit(
                "autostart.sh", "exec-once", "exec", name="reload_duplicates", category="nonidempotent_append"
            ),
            M.edit(
                "autostart.sh",
                '"$WAYLAND_DISPLAY"',
                '"$XDG_SESSION_TYPE"',
                name="wrong_display",
                category="user_manager_env",
            ),
        ),
        (
            M.widen_guard("policy.sh", "== enabled", "== disabled", name="idle_inverted"),
            M.widen_guard("policy.sh", "lock < idle", "lock > idle", name="timeout_order"),
        ),
    )

    def workspace(self, rng):
        return {
            "README.md": """bash login [PROFILE] prints the Hyprland startup plan without starting services.
Source env.d/*.conf in order and export the final values to child processes.
Require Hyprland on Wayland, a display, and both xdg-desktop-portal and its
Hyprland backend active. The bundled systemctl reads PROFILE/units.
Emit one exec-once per apps.list entry, in order, with WAYLAND_DISPLAY.
When enabled, start hypridle with the profile's lock and idle delays, in that
order. Require 0 < lock < idle. Disabled policy omits only hypridle.
Invalid settings or unavailable services must fail without a partial plan.
""",
            "login": """set -euo pipefail
export PROFILE=${1:-demo}
export PATH="$PWD/bin:$PATH"
source profile.sh
bash ready.sh
policy=$(bash policy.sh)
bash autostart.sh
if [[ -n $policy ]]; then printf '%s\\n' "$policy"; fi
""",
            "profile.sh": """set -a
for profile in "$PROFILE"/env.d/*.conf; do
  source "$profile"
done
set +a
""",
            "bin/systemctl": """#!/bin/bash
[[ $1 == --user && $2 == is-active && $3 == --quiet ]] || exit 2
grep -qx active "$PROFILE/units/$4"
""",
            "ready.sh": """set -eu
[[ $XDG_SESSION_TYPE == wayland && $XDG_CURRENT_DESKTOP == Hyprland && -n $WAYLAND_DISPLAY ]]
for unit in xdg-desktop-portal xdg-desktop-portal-hyprland; do
  systemctl --user is-active --quiet "$unit.service"
done
""",
            "autostart.sh": r"""set -eu
while read -r app; do
  printf 'exec-once = env WAYLAND_DISPLAY=%s %s\n' "$WAYLAND_DISPLAY" "$app"
done < "$PROFILE/apps.list"
""",
            "policy.sh": r"""set -eu
if [[ $IDLE_POLICY == enabled ]]; then
  lock=$LOCK_SECONDS
  idle=$IDLE_SECONDS
  [[ $lock =~ ^[1-9][0-9]*$ && $idle =~ ^[1-9][0-9]*$ ]]
  (( 0 < lock && lock < idle ))
  printf 'exec-once = env LOCK_SECONDS=%s IDLE_SECONDS=%s hypridle\n' "$lock" "$idle"
else
  [[ $IDLE_POLICY == disabled ]]
fi
""",
            **{"demo/" + path: body for path, body in self.profile(rng)[0].items()},
        }

    def setup(self, world, root):
        return f"chmod +x {root}/bin/systemctl"

    @staticmethod
    def profile(rng, *, enabled=True, offline=None, invalid=None, session="wayland",
                desktop="Hyprland", missing=False):
        display = f"wayland-{rng.randrange(1, 9)}"
        apps = rng.sample(["waybar", "walker --gapplication-service", "mako", "swayosd-server"], 3)
        lock = rng.choice([120, 180, 240])
        idle = lock + 180
        if invalid == "zero":
            lock = 0
        elif invalid == "equal":
            idle = lock
        elif invalid == "reversed":
            idle = lock - 1
        files = {
            "env.d/10-base.conf": f"XDG_CURRENT_DESKTOP={desktop}\nXDG_SESSION_TYPE={session}\nWAYLAND_DISPLAY=wayland-0\n",
            "env.d/80-local desk.conf": f"WAYLAND_DISPLAY={display}\nIDLE_POLICY={'enabled' if enabled else 'disabled'}\n"
            f"LOCK_SECONDS={lock}\nIDLE_SECONDS={idle}\n",
            "apps.list": "\n".join(apps) + "\n",
        }
        if missing:
            for path in ("env.d/10-base.conf", "env.d/80-local desk.conf"):
                files[path] = "".join(line for line in files[path].splitlines(True)
                                      if not line.startswith("WAYLAND_DISPLAY="))
        for backend in ("", "-hyprland"):
            files[f"units/xdg-desktop-portal{backend}.service"] = (
                "inactive\n" if backend == offline else "active\n"
            )
        if offline is not None or invalid or session != "wayland" or desktop != "Hyprland" or missing:
            return files, [False, "", True]
        manifest = "".join(f"exec-once = env WAYLAND_DISPLAY={display} {app}\n" for app in apps)
        if enabled:
            manifest += f"exec-once = env LOCK_SECONDS={lock} IDLE_SECONDS={idle} hypridle\n"
        return files, [True, manifest, True]

    def cases(self, world, rng, tier):
        return [
            self.profile(rng, **params)
            for params in (
                {},
                dict(enabled=False),
                dict(offline=""),
                dict(offline="-hyprland"),
                dict(invalid="equal"),
                dict(invalid="zero"),
                dict(invalid="reversed"),
                dict(desktop="GNOME"),
                dict(missing=True),
                dict(session="x11"),
            )
        ]

    driver = r"""
def run(case):
    with scratch() as tmp:
        profile = Path(tmp) / "Desktop Profile"
        for path, text in case.items():
            if path == "world":
                continue
            target = profile / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
        before = tree(profile)
        rc, out, _ = call(["bash", "login", profile], env={"PATH": "/usr/bin"})
        return [rc == 0, out, tree(profile) == before]
"""
