"""Regression fixtures for omacom/omarchy #22678 and #22086. No device access."""

import itertools
import json
import random
import shlex

from ._base import KeyedRepair


class Hook(KeyedRepair):
    target = "helper.sh"

    def probe(self, instance, runner):
        root = instance.metadata["root"]
        key = self.case_key(instance.seed, instance.tier)
        cases, expected = zip(*self.cases(key, instance.tier))
        # Only input scenarios cross into the guest. Keep the oracle on the host.
        program = (
            """
import json, sys, subprocess, tempfile
from pathlib import Path
def call(*args, env=None):
    p = subprocess.run(["/bin/bash", *args], stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, timeout=2, env=env)
    return [p.returncode, p.stdout, p.stderr]
"""
            + self.driver
            + """
print(json.dumps([run(*args) for args in json.load(sys.stdin)]))
"""
        )
        cmd = f"cd {root} && test -f helper.sh && test ! -L helper.sh && /usr/bin/python3 -IB -c "
        rc, output, _ = runner.exec(cmd + shlex.quote(program) + " <<< " + shlex.quote(json.dumps(cases)))
        try:
            return rc == 0 and json.loads(output) == list(expected)
        except (ValueError, RecursionError):
            return False


class HardwareMigration(Hook):
    env_family = "hw_guard_migration_lab"
    description = "Check controller readiness and migrate a stock shutdown unit exactly once."
    origin = ("omacom/omarchy", 22678)
    driver = """
import os, stat

def snapshot(root):
    result = {}
    for path in root.rglob("*"):
        info = path.lstat()
        assert stat.S_ISREG(info.st_mode)
        result[str(path.relative_to(root))] = (path.read_bytes(), info.st_ctime_ns, info.st_ino)
    return result

def run(action, *args):
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        trace = Path(d, "actions")
        env = dict(os.environ, ACTION_TRACE=str(trace))
        if action == "stop":
            result = call("helper.sh", action, *args, env=env)
            return [result, trace.read_text() if trace.exists() else ""]
        root = Path(d, "fixture")
        root.mkdir()
        for name, value in zip(("unit", "template", "hook"), args):
            if value is not None:
                (root / name).write_text(value)
        results = []
        for _ in range(2):
            trace.write_text("")
            before = snapshot(root)
            result = call("helper.sh", action, str(root), env=env)
            after = snapshot(root)
            changed = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
            results.append([result, {k:v[0].decode() for k,v in after.items()}, changed, trace.read_text()])
        return results
"""

    def fixture(self, key, tier):
        spec = (
            "Shutdown sometimes hangs on a mixed controller fleet. In this simulation, bash helper.sh stop "
            "gets one status per device. Call the supplied unload stub once only for a nonempty list of "
            "all ready devices. bash helper.sh migrate DIR should copy DIR/template to DIR/unit only if "
            "unit exactly matches stock, the template differs from stock and both template and hook files "
            "exist in DIR. Call reload once on replacement. Repeat runs and skips must succeed silently "
            "without writes. Use only the stubs in actions.sh for device and service operations."
        )
        code = """set -eu
source ./actions.sh
case "$1" in
  stop)
    shift
    (( $# )) || exit 0
    for status in "$@"; do
        [[ $status == ready ]] || exit 0
    done
    unload
    ;;
  migrate)
    dir=$2
    [[ -f $dir/hook && -f $dir/template && -f $dir/unit ]] || exit 0
    cmp -s stock "$dir/unit" || exit 0
    cmp -s stock "$dir/template" && exit 0
    cp "$dir/template" "$dir/unit"
    reload
    ;;
esac
"""
        partial = code.replace('    cmp -s stock "$dir/unit" || exit 0\n', "")
        broken = partial.replace(
            "[[ $status == ready ]] || exit 0", "[[ $status != ready ]] || { unload; exit 0; }"
        ).replace("    unload\n", "    :\n")
        if tier >= 2:
            broken = broken.replace("-f $dir/hook && ", "")
        if tier >= 3:
            broken = broken.replace("    (( $# )) || exit 0", "    (( $# )) || { unload; exit 0; }")
        if tier >= 4:
            broken = broken.replace("    reload", "    reload\n    restart")
        return (
            spec,
            code,
            broken,
            partial,
            {
                "stock": self.stock(key),
                "actions.sh": """action() {
    echo "$1"
    if [[ -n ${ACTION_TRACE:-} ]]; then echo "$1" >> "$ACTION_TRACE"; fi
}
unload() { action unload; }
reload() { action reload; }
restart() { action restart; }
""",
            },
        )

    def stock(self, key):
        return "ExecStop=legacy-" + key[:5] + "\n"

    def cases(self, key, tier):
        for count in range(2 + tier):
            for states in itertools.product(("ready", "failed"), repeat=count):
                unload = count and "failed" not in states
                out = "unload\n" if unload else ""
                yield ["stop", *states], [[0, out, ""], out]
        old = self.stock(key)
        new = "ExecStop=guard-" + key[5:10] + "\n"
        for unit, template, hook in [
            (old, new, "run"),
            (old, new, None),
            (old, None, "run"),
            (old, old, "run"),
            (old + "# local", new, "run"),
            (None, new, "run"),
        ]:
            update = unit == old and template == new and hook is not None
            final = {k:v for k,v in (("unit", new if update else unit), ("template", template),
                                      ("hook", hook)) if v is not None}
            out = "reload\n" if update else ""
            yield (
                ["migrate", unit, template, hook],
                [[[0, out, ""], final, ["unit"] if update else [], out], [[0, "", ""], final, [], ""]],
            )


class CompatShim(Hook):
    env_family = "cli_compat_shim"
    description = "Keep old theme hooks running under errexit without concealing unknown commands."
    origin = ("omacom/omarchy", 22086)
    driver = """
def run(*args):
    return call(*args)
"""

    def routes(self, key, tier):
        return random.Random(key).sample(["splash-set", "boot-art", "paint", "logo", "set-bg"], tier)

    def fixture(self, key, tier):
        routes = self.routes(key, tier)
        spec = (
            "An old theme-set hook sometimes stops before refreshing. Run bash theme-set here. "
            f"Retired commands {', '.join(routes)} must ignore all arguments, print exactly "
            "'deprecated: use colors.toml' on stderr with a newline and succeed without side effects. "
            "Keep them out of help. Preserve help and show output. Every other command should exit 127 silently."
        )
        base = """set -eu
case "${1-}" in
  help) echo 'show help' ;;
  show) cat splash ;;
  *) exit 127 ;;
esac
"""
        shim = "  " + "|".join(routes) + ") echo 'deprecated: use colors.toml' >&2 ;;\n"
        code = base.replace("  *)", shim + "  *)")
        broken = base if tier < 3 else base.replace("  *)", shim.replace(">&2", "") + "  *)")
        if tier == 4:
            # An over-broad compatibility pattern also swallows unrelated commands.
            broken = broken.replace(routes[-1] + ")", "*" + routes[-1] + "*)")
        partial = code.replace("exit 127", "exit 0")
        hook = (
            "set -e\n" + "".join(f'bash helper.sh {r} "old logo.png"\n' for r in routes) + "echo refreshed\n"
        )
        return spec, code, broken, partial, {"theme-set": hook, "splash": key[:8] + "\n"}

    def cases(self, key, tier):
        routes = self.routes(key, tier)
        warning = "deprecated: use colors.toml\n"
        yield ["theme-set"], [0, "refreshed\n", warning * len(routes)]
        yield ["helper.sh", "help"], [0, "show help\n", ""]
        yield ["helper.sh", "show"], [0, key[:8] + "\n", ""]
        for route in routes:
            for args in ([], ["#abcdef", "#12ab56", "old art.png"]):
                yield ["helper.sh", route, *args], [0, "", warning]
            yield ["helper.sh", route + "-" + key[-5:]], [127, "", ""]
            yield ["helper.sh", key[-5:] + "-" + route], [127, "", ""]
        yield ["helper.sh", "inspect"], [127, "", ""]
        if tier == 4:
            yield ["helper.sh"], [127, "", ""]
