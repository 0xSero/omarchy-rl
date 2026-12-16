"""Hardware-scoped compositor override, re-hosted from omacom/omarchy#22214.

A provisioning script forces a software-cursor line into looknfeel.lua when
a given driver binds a PCI device. The correct predicate also requires a DRM
connector under that device (an unplugged connector still counts), and the
append must be idempotent and non-destructive. Fake sysfs trees only.
"""

from envs import _mutators as M

from ._wave2 import SymptomRepair

OTHER_DRIVERS = ("i915", "xe", "amdgpu", "snd_hda_intel", "xhci_hcd", "nvme", "iwlwifi")
PORTS = ("DP", "HDMI-A", "eDP", "DVI-D")


class SysfsScopedOverride(SymptomRepair):
    env_family = "sysfs_scoped_override"
    description = (
        "Scope a GPU cursor workaround to devices with display connectors and append it idempotently."
    )
    origin = ("omacom/omarchy", 22214)
    stems = ("gpu-provision", "hw-setup", "cursor-fixups")

    def world(self, rng, tier):
        target = rng.choice(("nouveau", "radeon", "ast"))
        main = rng.choice(("provision.sh", "setup-gpu.sh", "hw-provision.sh"))
        lib = rng.choice(("lib/detect.sh", "lib/gpu.sh", "lib/sysfs.sh"))
        tag = rng.choice(("workaround", "fixup", "quirk"))
        line = f"cursor.no_hardware_cursors = true -- {target} cursor {tag}"
        main_text = f"""#!/bin/bash
# Apply the {target} cursor {tag} when that GPU actually drives a display.
# SYSFS_ROOT and HYPR_LOOKNFEEL override the real paths (see README.md).
set -eu
here=$(cd "$(dirname "${{BASH_SOURCE[0]}}")" && pwd)
source "$here/{lib}"

sysfs=${{SYSFS_ROOT:-/sys}}
conf=${{HYPR_LOOKNFEEL:-$HOME/.config/hypr/looknfeel.lua}}
line='{line}'

if gpu_drives_display "$sysfs" {target}; then
  mkdir -p "$(dirname "$conf")"
  if [[ -s $conf && -n $(tail -c 1 "$conf") ]] && ! grep -qxF -- "$line" "$conf"; then
    printf '\\n' >> "$conf"
  fi
  [[ -e $conf ]] || : > "$conf"
  grep -qxF -- "$line" "$conf" || printf '%s\\n' "$line" >> "$conf"
fi
"""
        lib_text = """# gpu_drives_display SYSFS DRIVER
# Succeeds when a PCI device bound to DRIVER exposes at least one DRM connector.
# A connector counts whether or not a monitor is plugged in right now.
gpu_drives_display() {
  local sysfs=$1 want=$2 dev bound conn
  for dev in "$sysfs"/bus/pci/devices/*; do
    [[ -L $dev/driver ]] || continue
    bound=$(basename "$(readlink "$dev/driver")")
    [[ $bound == "$want" ]] || continue
    for conn in "$dev"/drm/card*/card*-*; do
      [[ -d $conn ]] && return 0
    done
  done
  return 1
}
"""
        readme = f"""# {target} cursor {tag}

`{main}` is run once per user during provisioning and again after updates.
It sources `{lib}` for the hardware check.

Environment overrides, used by the installer tests:

- `SYSFS_ROOT`: sysfs tree to inspect (default `/sys`)
- `HYPR_LOOKNFEEL`: Hyprland look-and-feel file (default `~/.config/hypr/looknfeel.lua`)

`sample-sysfs/` holds a small captured tree from a test machine.
"""
        return dict(
            files={main: main_text, lib: lib_text, "README.md": readme},
            editable={main, lib},
            main=main,
            lib=lib,
            target=target,
            line=line,
            sample=self.topology(rng, target, "target_connected"),
        )

    def catalog(self, w):
        main, lib, t = w["main"], w["lib"], w["target"]
        return [
            M.drop_guard_line(
                lib,
                r'^\s*\[\[ \$bound == "\$want" \]\] \|\| continue$',
                name="any_bound_driver",
                symptom=f"the software-cursor line keeps showing up on machines that have no {t} GPU at all",
            ),
            M.widen_guard(
                lib,
                '    for conn in "$dev"/drm/card*/card*-*; do\n      [[ -d $conn ]] && return 0\n    done\n',
                "    return 0\n",
                name="no_connector_check",
                group="connector",
                symptom=f"on hybrid laptops where the {t} GPU drives no screen, provisioning still "
                "forces software cursors",
            ),
            M.widen_guard(
                lib,
                "[[ -d $conn ]] && return 0",
                '[[ $(cat "$conn/status" 2>/dev/null) == connected ]] && return 0',
                name="connected_only",
                group="connector",
                min_tier=2,
                symptom=f"machines whose {t} outputs had nothing plugged in during provisioning never "
                "get the cursor fix",
            ),
            M.drop_idempotency_guard(
                main,
                'grep -qxF -- "$line" "$conf" || printf',
                "printf",
                name="dup_append",
                symptom="every re-run of provisioning adds yet another copy of the cursor "
                "line to looknfeel.lua",
            ),
            M.append_to_truncate(
                main,
                '"$line" >> "$conf"',
                name="clobber",
                symptom="after provisioning, the user's own looknfeel.lua settings are gone",
            ),
            M.unquote(
                main,
                'mkdir -p "$(dirname "$conf")"',
                bare='mkdir -p $(dirname "$conf")',
                name="unquoted_dir",
                group="mkdir",
                min_tier=2,
                symptom="provisioning aborts when the Hyprland config folder path contains a space",
            ),
            M.drop_guard_line(
                main,
                r'^\s*mkdir -p "\$\(dirname "\$conf"\)"$',
                name="no_mkdir",
                group="mkdir",
                category="errexit_pipefail",
                symptom="on a fresh account provisioning exits with an error and the cursor fix never lands",
            ),
        ]

    def wrong_fixes(self, w):
        main, t = w["main"], w["target"]
        return [
            M.edit(
                main,
                f'if gpu_drives_display "$sysfs" {t}; then',
                "if true; then",
                name="always_apply",
                category="wrong_fix",
            ),
            M.edit(
                main,
                'grep -qxF -- "$line" "$conf" || printf \'%s\\n\' "$line" >> "$conf"',
                'grep -vxF -- "$line" "$conf" > "$conf.new" || true\n  mv "$conf.new" "$conf"\n'
                '  printf \'%s\\n\' "$line" >> "$conf"',
                name="dedupe_by_rewrite",
                category="wrong_fix",
            ),
        ]

    def contract(self, w):
        return (
            f"when a PCI device bound to the {w['target']} driver exposes at least one DRM connector (plugged in "
            f"or not), the line `{w['line']}` must be present in looknfeel.lua exactly once; with any other "
            "topology looknfeel.lua is left alone. Content already in the file, including that same line if the "
            "user added it, stays byte-for-byte, a re-run changes nothing, and a missing config folder is "
            "created only when the line is needed. SYSFS_ROOT and HYPR_LOOKNFEEL select the sysfs tree and the "
            "config file."
        )

    def keep(self, w):
        return "Do not touch sample-sysfs/ or README.md, and do not leave new files in the project."

    # --------------------------------------------------------------- fixtures
    def topology(self, rng, target, kind):
        def dev(n, driver, states):
            card = f"card{n}"
            return dict(
                addr=f"0000:{n:02x}:00.0",
                driver=driver,
                card=card,
                connectors=[[f"{card}-{rng.choice(PORTS)}-{i}", s] for i, s in enumerate(states, 1)],
            )

        other = lambda: rng.choice(("i915", "xe", "amdgpu"))  # noqa: E731
        noise = lambda: rng.choice(OTHER_DRIVERS[3:])  # noqa: E731
        layouts = {
            "target_connected": [(target, ["connected"]), (other(), ["disconnected"])],
            "target_unplugged": [(target, ["disconnected", "disconnected"])],
            "target_headless": [(target, []), (other(), ["connected"]), (noise(), [])],
            "no_target": [(other(), ["connected"]), (None, ["connected"])],
            "mixed_targets": [(target, []), (target, ["disconnected"])],
            "empty": [],
        }
        layout = layouts[kind]
        buses = rng.sample(range(1, 200), len(layout))
        devices = [dev(n, *spec) for n, spec in zip(buses, layout)]
        rng.shuffle(devices)
        return devices

    def cases(self, w, rng, tier):
        target, line = w["target"], w["line"]
        user = f"general.gaps_in = {rng.randrange(2, 9)}\ndecoration.rounding = {rng.randrange(0, 12)}\n"
        with_line = user.replace("\n", f"\n{line}\n", 1)
        # Pairs are fixed so every catalog fault and wrong fix has a witness;
        # names, addresses, ports and order are private draws.
        pairs = [
            ("target_connected", None),
            ("target_unplugged", user),
            ("mixed_targets", with_line),
            ("target_connected", "missing_parent"),
            ("target_headless", user),
            ("no_target", ""),
            ("empty", None),
            ("target_unplugged", "missing_parent"),
            ("no_target", with_line),
            ("target_headless", "missing_parent"),
            ("target_connected", user.rstrip()),
        ]
        if tier >= 3:
            pairs.append(("target_headless", with_line))
        rng.shuffle(pairs)
        out = []
        for kind, start in pairs:
            devices = self.topology(rng, target, kind)
            folder = (
                rng.choice(("hypr", "hypr conf", "my hypr"))
                if start != "missing_parent"
                else rng.choice(("fresh hypr", "new hypr dir"))
            )
            needs = any(d["driver"] == target and d["connectors"] for d in devices)
            initial = None if start in (None, "missing_parent") else start
            if needs:
                final = initial or ""
                if line not in final.splitlines():
                    if final and not final.endswith("\n"):
                        final += "\n"
                    final += line + "\n"
            else:
                final = initial
            case = dict(devices=devices, folder=folder, initial=initial, parent=start != "missing_parent")
            out.append((case, [[0, final, case["parent"] or needs]] * 2))
        return out

    def setup(self, w, root):
        lines = ["set -eu", f"base={root}/sample-sysfs"]
        for d in w["sample"]:
            real = f"$base/devices/pci0000:00/{d['addr']}"
            lines.append(f'mkdir -p "{real}" "$base/bus/pci/devices"')
            lines.append(
                f'ln -s "../../../devices/pci0000:00/{d["addr"]}" "$base/bus/pci/devices/{d["addr"]}"'
            )
            if d["driver"]:
                lines.append(f'mkdir -p "$base/bus/pci/drivers/{d["driver"]}"')
                lines.append(f'ln -s "../../../bus/pci/drivers/{d["driver"]}" "{real}/driver"')
            for name, status in d["connectors"]:
                lines.append(
                    f'mkdir -p "{real}/drm/{d["card"]}/{name}" && echo {status} > "{real}/drm/{d["card"]}/{name}/status"'
                )
        return "\n".join(lines) + "\n"

    driver = r"""
def build(base, devices):
    for d in devices:
        real = Path(base, "devices", "pci0000:00", d["addr"])
        real.mkdir(parents=True)
        Path(base, "bus/pci/devices").mkdir(parents=True, exist_ok=True)
        os.symlink(f"../../../devices/pci0000:00/{d['addr']}", Path(base, "bus/pci/devices", d["addr"]))
        if d["driver"]:
            Path(base, "bus/pci/drivers", d["driver"]).mkdir(parents=True, exist_ok=True)
            os.symlink(f"../../../bus/pci/drivers/{d['driver']}", real / "driver")
        for name, status in d["connectors"]:
            c = real / "drm" / d["card"] / name
            c.mkdir(parents=True)
            (c / "status").write_text(status + "\n")
    Path(base, "bus/pci/devices").mkdir(parents=True, exist_ok=True)

def run(case):
    w = case["world"]
    with scratch() as tmp:
        build(Path(tmp, "sys"), case["devices"])
        home = Path(tmp, "home"); home.mkdir()
        folder = Path(tmp, case["folder"])
        if case["parent"]:
            folder.mkdir()
        conf = folder / "looknfeel.lua"
        if case["initial"] is not None:
            conf.write_text(case["initial"])
        env = dict(PATH="/usr/bin:/bin", HOME=str(home), SYSFS_ROOT=str(Path(tmp, "sys")), HYPR_LOOKNFEEL=str(conf))
        result = []
        for _ in range(2):
            rc = call(["/bin/bash", os.path.join(ROOT, w["main"])], env=env, cwd=tmp)[0]
            result.append([rc, read(conf), folder.is_dir()])
        return result
"""
