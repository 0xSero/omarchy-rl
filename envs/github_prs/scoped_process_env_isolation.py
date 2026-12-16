"""A Wayland-only child needs a process-local override in a mixed desktop."""

from envs import _mutators as M

from ._wave2 import SymptomRepair


class ScopedProcessEnvIsolation(SymptomRepair):
    env_family = "scoped_process_env_isolation"
    description = "Isolate one backend override without changing sibling applications or user defaults."
    origin = ("omacom/omarchy", 22184)
    stems = ("greeter-stack", "shell-start", "desktop-spawns")

    def world(self, rng, tier):
        key, default = rng.choice(
            [("QT_QPA_PLATFORM", "xcb"), ("GDK_BACKEND", "x11"), ("SDL_VIDEODRIVER", "x11")]
        )
        apps = rng.sample(["clock", "panel", "clipboard", "notifier", "launcher", "tray"], tier + 1)
        target = rng.choice(("greeter", "lock-screen", "welcome"))
        apps.insert(rng.randrange(1, len(apps)), target)
        main = rng.choice(("startup.sh", "spawn.sh", "autostart.sh"))
        lib = rng.choice(("lib/launch.sh", "lib/apps.sh", "lib/spawn.sh"))
        defaults = "environment.d/toolkit.conf"
        files = {
            defaults: f"{key}={default}\n",
            main: f"""#!/bin/bash
set -eu
here=$(dirname "$0")
set -a
source "$here/{defaults}"
set +a
source "$here/{lib}"
"""
            + "".join(("native" if app == target else "launch") + f' {app} "$@"\n' for app in apps),
            lib: f"""launch() {{
  desktop-run "$@"
}}

native() {{
  {key}=wayland launch "$@"
}}
""",
        }
        return dict(
            files=files,
            editable={main, lib},
            main=main,
            lib=lib,
            key=key,
            default=default,
            apps=apps,
            target=target,
        )

    def catalog(self, w):
        main, lib, key, target = w["main"], w["lib"], w["key"], w["target"]
        neighbor = w["apps"][-1]
        return [
            M.edit(
                lib,
                f"{key}=wayland ",
                "",
                name="inherit_global",
                category="env_scope_leak",
                group="scope",
                symptom=f"the {target} hangs on a blank screen when the desktop starts",
            ),
            M.edit(
                lib,
                f"{key}=wayland ",
                f"export {key}=wayland\n  ",
                name="leaky_export",
                category="env_scope_leak",
                group="scope",
                symptom=f"apps opened after {target} no longer use their usual backend",
            ),
            M.edit(
                main,
                f"launch {neighbor} ",
                f"native {neighbor} ",
                name="extra_override",
                category="env_scope_leak",
                group="scope",
                symptom=f"{neighbor} now starts with the wrong display backend",
            ),
            M.unquote(
                lib,
                'desktop-run "$@"',
                bare="desktop-run $@",
                name="split_args",
                min_tier=2,
                symptom="desktop apps lose part of the selected workspace name",
            ),
            M.edit(
                main,
                "set -a",
                "unset XDG_RUNTIME_DIR\nset -a",
                name="lost_runtime",
                category="env_scope_leak",
                min_tier=2,
                symptom="desktop tools no longer find their runtime directory",
            ),
            M.edit(
                main,
                f'launch {w["apps"][0]} "$@"',
                f"launch {w['apps'][0]}",
                name="missing_args",
                category="shell_quoting",
                min_tier=2,
                symptom="the first app starts on the wrong workspace",
            ),
        ]

    def wrong_fixes(self, w):
        return [
            M.edit(
                w["lib"],
                "desktop-run ",
                f"{w['key']}=wayland desktop-run ",
                name="force_all",
                category="wrong_fix",
            ),
            M.edit(
                w["main"],
                f"native {w['target']}",
                f"launch {w['target']}",
                name="bypass_native",
                category="wrong_fix",
            ),
        ]

    def contract(self, w):
        return (
            f"only {w['target']} needs {w['key']}=wayland. All siblings need the {w['default']} default "
            "from environment.d regardless of the incoming shell. Preserve that file and launch each app "
            f"once via desktop-run in order ({', '.join(w['apps'])}), forwarding all arguments after "
            "its name and keeping the inherited runtime directory."
        )

    def cases(self, w, rng, tier):
        cases = []
        for incoming in [{}, {w["key"]: "wayland"}, {w["key"]: "auto"}]:
            runtime = f"/run/user/{rng.randrange(1000, 2000)}"
            args = ["--workspace", rng.choice(("wide desk", "left panel", "work space")), ""]
            case = dict(login=dict(incoming, XDG_RUNTIME_DIR=runtime), args=args)
            events = [
                [app, "wayland" if app == w["target"] else w["default"], runtime, args] for app in w["apps"]
            ]
            cases.append((case, [0, events, ""]))
        return cases

    driver = r"""
def run(case):
    w = case["world"]
    with tempfile.TemporaryDirectory() as tmp:
        stub(Path(tmp, "desktop-run"), f'''
import json, os, sys
print(json.dumps([sys.argv[1], os.getenv("{w['key']}"), os.getenv("XDG_RUNTIME_DIR"), sys.argv[2:]]))
''', "#!/usr/bin/python3 -I")
        env = dict(case["login"], PATH=tmp + ":/usr/bin", HOME=tmp)
        rc, out, err = call(["/bin/bash", Path(ROOT, w["main"]), *case["args"]], env, tmp)
        return [rc, [json.loads(line) for line in out.splitlines()], err]
"""
