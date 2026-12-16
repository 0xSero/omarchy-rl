"""A login launcher must update both the user manager and the desktop session."""

from envs import _mutators as M

from ._wave2 import SymptomRepair


class SystemdUserEnvImport(SymptomRepair):
    env_family = "systemd_user_env_import"
    description = "Restore a session variable before the user manager evaluates its service condition."
    origin = ("omacom/omarchy", 22512)
    stems = ("session-start", "login-stack", "desktop-boot")

    def world(self, rng, tier):
        key, value = rng.choice(
            [
                ("XDG_SESSION_CLASS", "user"),
                ("XDG_SESSION_TYPE", "wayland"),
                ("XDG_CURRENT_DESKTOP", "Hyprland"),
            ]
        )
        service = rng.choice(("file-index", "clipboard-sync", "desktop-search"))
        main = rng.choice(("login.sh", "start-session.sh", "desktop.sh"))
        lib = rng.choice(("lib/exports.sh", "lib/profile.sh", "lib/session.sh"))
        unit = f"systemd/user/{service}.service"
        condition = unit if tier < 3 else unit + ".d/session.conf"
        defaults = "environment.d/desktop.conf"
        files = {
            main: f"""#!/bin/bash
set -eu
source "$(dirname "$0")/{lib}"
systemctl --user import-environment {key}
exec desktop-session "$@"
""",
            lib: f"# Local login profile\nexport {key}={value}\n",
            defaults: "EDITOR=nvim\n" + (f"{key}={value}\n" if rng.choice((True, False)) else ""),
            unit: f"[Unit]\nDescription={service}\n",
        }
        if condition != unit:
            files[condition] = "[Unit]\n"
        files[condition] += f"ConditionEnvironment={key}={value}\n"
        files[unit] += f"\n[Service]\nExecStart=/usr/bin/{service}\n"
        return dict(
            files=files,
            editable={main, lib},
            main=main,
            lib=lib,
            key=key,
            value=value,
            service=service,
            condition=condition,
            defaults=defaults,
        )

    def catalog(self, w):
        key, main, lib = w["key"], w["main"], w["lib"]
        return [
            M.edit(
                lib,
                "export ",
                "",
                name="shell_local",
                category="user_manager_env",
                group="export",
                symptom="desktop apps miss their session setting after a clean login",
            ),
            M.edit(
                lib,
                w["value"],
                "unknown",
                name="wrong_profile",
                category="user_manager_env",
                group="export",
                symptom=f"the {w['service']} unit gets skipped after signing in",
            ),
            M.edit(
                main,
                f"import-environment {key}",
                "import-environment LANG",
                name="wrong_import",
                category="user_manager_env",
                symptom="the desktop comes up but user services see stale login settings",
            ),
            M.unquote(
                main,
                '"$@"',
                name="split_args",
                min_tier=2,
                symptom="session names containing spaces get split on login",
            ),
            M.edit(
                lib,
                "# Local login profile",
                "unset WAYLAND_DISPLAY",
                name="lost_display",
                category="env_scope_leak",
                min_tier=2,
                symptom="apps lose the inherited display socket during sign-in",
            ),
        ]

    def wrong_fixes(self, w):
        return [
            M.drop_guard_line(w["main"], "^systemctl ", name="session_only", category="wrong_fix"),
            M.edit(
                w["main"],
                "exec desktop-session",
                f"unset {w['key']}\nexec desktop-session",
                name="manager_only",
                category="wrong_fix",
            ),
        ]

    def contract(self, w):
        return (
            f"on every login set {w['key']}={w['value']} for desktop-session and explicitly import only "
            f"that key into systemd --user before launch so {w['service']}.service passes its condition. "
            "Even a stale or stripped login environment must work. Forward arguments and unrelated variables "
            "unchanged. Leave the units, drop-ins and environment.d defaults alone."
        )

    def cases(self, w, rng, tier):
        key, value = (
            w["files"][w["condition"]].split("ConditionEnvironment=")[1].splitlines()[0].split("=", 1)
        )
        defaults = dict(line.split("=", 1) for line in w["files"][w["defaults"]].splitlines())
        cases = []
        for login, manager in [({}, {}), ({key: "stale"}, defaults), ({key: value}, {key: "old"})]:
            display = f"wayland-{rng.randrange(10)}"
            args = ["--profile", rng.choice(("work desk", "dev seat", "home office")), ""]
            inherited = dict(WAYLAND_DISPLAY=display, EDITOR="vim -f", XDG_SEAT=f"seat{rng.randrange(9)}")
            case = dict(login=dict(login, **inherited), manager=manager, args=args)
            cases.append((case, [0, [["import", {key: value}], ["session", value, inherited, args]], True, ""]))
        rng.shuffle(cases)
        return cases

    driver = r"""
def run(case):
    w = case["world"]
    with tempfile.TemporaryDirectory() as tmp:
        stub(Path(tmp, "systemctl"), '''
import json, os, sys
if sys.argv[1:3] != ["--user", "import-environment"] or len(sys.argv) != 4:
    sys.exit(2)
key = sys.argv[3]
print(json.dumps(["import", {key: os.getenv(key)}]))
''', "#!/usr/bin/python3 -I")
        stub(Path(tmp, "desktop-session"), f'''
import json, os, sys
inherited = {{k: os.getenv(k) for k in ("WAYLAND_DISPLAY", "EDITOR", "XDG_SEAT")}}
print(json.dumps(["session", os.getenv("{w['key']}"), inherited, sys.argv[1:]]))
''', "#!/usr/bin/python3 -I")
        env = dict(case["login"], PATH=tmp + ":/usr/bin", HOME=tmp)
        rc, out, err = call(["/bin/bash", Path(ROOT, w["main"]), *case["args"]], env, tmp)
        events = [json.loads(line) for line in out.splitlines()]
        manager = case["manager"]
        for event in events:
            if event[0] == "import":
                manager.update(event[1])
            elif event[0] == "session":
                break
        condition = next(line.split("=", 1)[1] for line in read(Path(ROOT, w["condition"])).splitlines()
                         if line.startswith("ConditionEnvironment="))
        key, value = condition.split("=", 1)
        return [rc, events, manager.get(key) == value, err]
"""
