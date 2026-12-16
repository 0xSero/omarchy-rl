"""Replay both directions of the distribution mise declaration switch."""
from envs.sysops.soundwire_enumeration_wait import Replay, Replace, case, step

TOOLS = "conf.d/omarchy-tools.toml"
RC = "home/.config/mise/miserc.toml"
SYSTEM = "/etc/mise/" + TOOLS
OWN = f'ignored_config_paths = ["{SYSTEM}"]'
USER = "mise\0reshim\0"
BOTH = USER + "--system\0" + USER


class MiseOptout(Replay):
    env_family = "mise_declaration_optout"
    main = "default-tools.sh"
    description = "Check that switching distribution tools off and on preserves personal mise settings."
    contract = f"""Run default-tools.sh list to print all [tools] keys one per line in file
order, even if disabled. declares NAME succeeds only for an exact, active name.
Use {TOOLS} as the copy of {SYSTEM}.
Read ~/.config/mise/miserc.toml as TOML. Ignore comments. On disable append
{OWN}
with a separating newline if needed and a final newline, then run mise reshim.
If the list already contains this path leave it alone and reshim. An unrelated
list means failure without edits or calls. On enable remove only that exact
owned line, normalize final newlines to one after removal and delete an otherwise
blank file. If still opted out, fail without reshim. Otherwise always call
mise reshim --system then mise reshim. Return 0 on success and 1 on failure."""
    mutable = (RC,)
    extras = {"bin/mise": r'''#!/bin/bash
printf '%s\0' mise "$@" >> "$TRACE"
'''}
    faults = (
        Replace('catalog.get("tools", {})', '{**catalog, **catalog.get("tools", {})}'),
        Replace('name in tools and not disabled', 'name in tools'),
        Replace('if ignored is not None:', 'if ignored == []:'),
        Replace('["--system"], []', '[], ["--system"]'),
    )
    partial = Replace('name in tools', 'any(key.startswith(name) for key in tools)')
    review = Replace('elif disabled:\n        sys.exit(1)', 'elif disabled:\n        rc.unlink()')

    def source(self, train):
        parser = ('catalog = tomllib.loads(Path("conf.d/omarchy-tools.toml").read_text())' if train else
                  'with Path("conf.d/omarchy-tools.toml").open("rb") as stream:\n    catalog = tomllib.load(stream)')
        return r'''#!/bin/bash
exec python3 -IB - "$@" <<'PY'
from pathlib import Path
import subprocess, sys, tomllib

''' + parser + r'''
tools = catalog.get("tools", {})
rc = Path.home()/".config/mise/miserc.toml"
path = "/etc/mise/conf.d/omarchy-tools.toml"
owned = f'ignored_config_paths = ["{path}"]'
text = rc.read_bytes().decode() if rc.exists() else ""
try:
    ignored = tomllib.loads(text).get("ignored_config_paths")
except tomllib.TOMLDecodeError:
    sys.exit(1)
disabled = path in (ignored or [])
cmd = sys.argv[1]
if cmd == "list":
    for key in tools:
        print(key)
    sys.exit(0)
if cmd == "declares":
    name = sys.argv[2] if len(sys.argv) > 2 else ""
    sys.exit(0 if name in tools and not disabled else 1)
if cmd == "disable" and not disabled:
    if ignored is not None:
        sys.exit(1)
    rc.parent.mkdir(parents=True, exist_ok=True)
    with rc.open("a") as f:
        if text and not text.endswith("\n"):
            f.write("\n")
        f.write(owned + "\n")
if cmd == "enable":
    lines = text.split("\n")
    if owned in lines:
        rest = "\n".join(s for s in lines if s != owned).rstrip("\n")
        if rest.strip():
            rc.write_text(rest + "\n")
        else:
            rc.unlink()
    elif disabled:
        sys.exit(1)
calls = (["--system"], []) if cmd == "enable" else ([],)
for flags in calls:
    subprocess.run(["mise", "reshim", *flags], check=True)
PY
'''

    def sample(self, rng, train):
        tool = rng.choice(("ruby", "python") if train else ("rust", "go"))
        return {TOOLS: f'version = "1"\n[tools]\n{tool} = "latest"\n"npm:lab.cli" = "3"\n'
                       'node = "22"\n[env]\nDEBUG = "0"\n',
                RC: f'# local preferences\njobs = {rng.randrange(2, 12)}\n'}

    def cases(self, rng, train):
        sample = self.sample(rng, train)
        tool = sample[TOOLS].splitlines()[2].split()[0]
        # Keep the parent around when miserc is absent.
        base = {TOOLS: sample[TOOLS], "home/.config/mise/.keep": ""}
        listing = step(["list"], out=f"{tool}\nnpm:lab.cli\nnode\n")
        active = step(["declares", "node"])
        inactive = step(["declares", "node"], 1)
        disable = step(["disable"], trace=USER)
        enable = step(["enable"], trace=BOTH)
        commented = "  # " + OWN + "\njobs = 4"
        yield case({**base, RC: commented}, listing, active, step(["declares", "npm:lab.cli"]),
                   *(step(["declares", name], 1) for name in ("npm:lab", "version", "DEBUG", "Node", "no")))
        for text in (None, commented, sample[RC] + "\n\n", " \t\n"):
            start = text or ""
            off = start + ("\n" if start and not start.endswith("\n") else "") + OWN + "\n"
            on = start.rstrip("\n") + "\n" if start.strip() else None
            yield case(base if text is None else {**base, RC: text},
                       step(["disable"], trace=USER, changes={RC: off}), disable, listing, inactive,
                       step(["enable"], trace=BOTH, changes={RC: on}), enable, active)
        yield case({**base, RC: OWN + "\n# keep\n\n\n"},
                   step(["enable"], trace=BOTH, changes={RC: "# keep\n"}), enable)
        custom = f'ignored_config_paths = ["/mine", "{SYSTEM}"]\n\n'
        unrelated = 'ignored_config_paths = ["/mine"]\n'
        yield case({**base, RC: custom}, inactive, disable, disable, step(["enable"], 1),
                   step(["enable"], 1), inactive)
        yield case({**base, RC: unrelated}, active, step(["disable"], 1), step(["disable"], 1),
                   enable, enable)
