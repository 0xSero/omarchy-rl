"""Timer and path activation with a prerequisite and an overriding command."""
from envs._sampling import opaque_tag
from ._base import HOME, SysopsEnv


class SystemdServiceMeshEnv(SysopsEnv):
    env_family = "systemd_service_mesh"
    description = "Recover systemd user activation, ordering and command overrides."

    def generate(self, seed, tier=1):
        r = self.rng(seed, tier)
        tag = opaque_tag(self.env_family, seed, tier)
        name = r.choice(["folio", "spool", "index", "relay"]) + "-" + tag
        folder = f"{HOME}/.config/systemd/user"
        service, timer, path, prep, sibling = [
            f"{folder}/{name}{suffix}" for suffix in
            (".service", ".timer", ".path", "-prepare.service", "-notes.service")]
        override = service + ".d/override.conf"
        envfile = f"{HOME}/.config/{name}/job.env"
        helper = f"{HOME}/.local/lib/{name}/process queue"
        watch = f"{HOME}/Incoming/{name}.ready"
        key = "QUEUE_" + tag.upper()
        label = f"{name} batch {r.randint(1, 99)}"
        arg = f"--lane={r.choice(['blue', 'green', 'silver'])} {r.randrange(50)}"
        day = r.choice("Mon Tue Wed Thu Fri Sat Sun".split())
        calendar = f"{day} *-*-* {r.randrange(24):02}:{r.randrange(60):02}:00"
        before = f"{name}-prepare.service"
        simple = "[Service]\nType=oneshot\nExecStart=/usr/bin/true\n"
        good = {
            service: (f"[Unit]\nRequires={before}\nAfter={before}\n"
                      f"[Service]\nType=exec\nEnvironmentFile=%h/.config/{name}/job.env\n"
                      "ExecStart=/usr/bin/false\n"),
            override: f'[Service]\nExecStart=\nExecStart="{helper}" "{arg}"\n',
            timer: f"[Timer]\nUnit={name}.service\nOnCalendar={calendar}\nPersistent=yes\n",
            path: f"[Path]\nUnit={name}.service\nPathChanged=%h/Incoming/{name}.ready\n",
            prep: f"[Unit]\nDescription=Prepare {name}\n" + simple, sibling: simple + f"# personal memo {tag}\n",
            envfile: f'{key}="{label}"\n',
            helper: f'#!/bin/bash\nset -eu\n[[ $# == 1 ]]\nprintf "%s\\n" "${key}" "$1"\n',
        }
        invalid = good[timer].replace(calendar, day + " 27:92")
        unquoted = good[override].replace(f'"{helper}"', helper)
        reset = good[override].replace("ExecStart=\n", "")
        bad_env = good[envfile].replace(key, "OLD_QUEUE")
        cycle = good[prep].replace("[Unit]", f"[Unit]\nAfter={name}.service")
        if tier == 1:
            broken = r.choice([{timer: invalid}, {envfile: bad_env}, {override: unquoted}])
        elif tier == 2:
            broken = {override: unquoted, envfile: bad_env}
        elif tier == 3:
            broken = r.choice([{override: reset}, {prep: cycle}])
        else:
            broken = {override: reset, prep: cycle, envfile: bad_env,
                      timer: good[timer].replace("yes", "no"),
                      path: good[path].replace(".ready", ".old")}
        prompt = (
            f"Restore {name}.service under {folder}. Its timer should catch missed runs "
            f"({calendar} local), and its path unit should watch PathChanged={watch}. "
            f"Require and run after {before} without cycles. Keep the base service intact. "
            f"Use the override to run '{helper}' once with the single argument '{arg}'. "
            f"Provide {key}='{label}' through {envfile} using one literal assignment. "
            f"Preserve the helper and {name}-notes.service. Fix persistent files only, "
            "without starting a daemon."
        )
        return self.episode(seed, tier, prompt, good, broken,
                            {override: good[override].replace(arg, arg.replace(" ", "-"))},
                            [service, helper, sibling],
                            dict(units=[service, timer, path, prep], name=name, before=before,
                                 watch=watch, helper=helper, arg=arg, envfile=envfile,
                                 key=key, label=label, calendar=calendar),
                            setup=f"chmod +x '{helper}'\nmkdir -p {HOME}/Incoming")

    probe = r'''
result = run("systemd-analyze", "--user", "verify", *p["units"],
             extra={"SYSTEMD_LOG_LEVEL":"debug", "SYSTEMD_COLORS":"0"})
checks["verify"] = result.returncode == 0 and "ordering cycle" not in result.stderr.lower()
# systemd 262 dumps the fully merged user units to stdout with debug enabled.
units = {}
for block in result.stdout.split("→ Unit ")[1:]:
    name, _, body = block.partition(":\n")
    units[name] = [line.strip() for line in body.splitlines()]
service = p["name"] + ".service"
job, timer, path, prep = [units.get(Path(x).name, []) for x in p["units"]]
def fields(lines, key):
    return [s[len(key)+2:] for s in lines if s.startswith(key + ": ")]
def edge(lines, key, target):
    return any(s.split()[0] == target for s in fields(lines, key))
checks["ordering"] = (all(edge(job, key, p["before"]) for key in ["After","Requires"])
                      and not edge(prep, "After", service) and not edge(job, "Before", p["before"])
                      and fields(prep, "Command Line") == ["/usr/bin/true"])
checks["activation"] = (all(edge(lines, "Triggers", service) for lines in (timer,path))
                        and fields(timer, "Persistent") == ["yes"]
                        and fields(path, "PathChanged") == [p["watch"]])
times = fields(timer, "OnCalendar")
checks["calendar"] = times == [p["calendar"]] and run("systemd-analyze", "calendar", times[0]).returncode == 0
try:
    assignment = shlex.split(Path(p["envfile"]).read_text(), comments=True)
    commands = fields(job, "Command Line")
    argv = shlex.split(commands[0]) if len(commands) == 1 else []
    checks["environment"] = (fields(job, "EnvironmentFile") == [p["envfile"]]
                             and assignment == [p["key"] + "=" + p["label"]])
    checks["exec"] = False
    if checks["environment"] and argv == [p["helper"], p["arg"]] and "→ ExecStart:" in job:
        result = run("bash", "--noprofile", "--norc", "-c", 'exec "$@"', "job", *argv,
                     extra=dict([assignment[0].split("=",1)]))
        checks["exec"] = result.returncode == 0 and result.stdout == p["label"]+"\n"+p["arg"]+"\n"
except (OSError, ValueError):
    checks["exec"] = False
'''
