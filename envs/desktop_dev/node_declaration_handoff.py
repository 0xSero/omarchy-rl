"""Retire a redundant Node pin without disturbing installed runtimes."""
import json

from envs.sysops.soundwire_enumeration_wait import Replay, Replace, case, step

LATEST = 'node = "latest"\n'
GLOBAL = '[tools]\npython = "3.13"\n'
QUERY = "declares\0node\0"
CLEAN = "mise\0unuse\0-g\0--no-prune\0node@latest\0"


def profile(state, pin, version, error=0):
    return {"declarations.json": json.dumps({"node": state, "python": "active", "error": error}),
            "global.toml": GLOBAL + pin, "project.toml": '[tools]\nnode = "20"\n',
            "runtimes.json": json.dumps(["node@" + version, "node@20", "python@3.13"])}


class NodeHandoff(Replay):
    env_family = "node_declaration_handoff"
    main = "retire-node.sh"
    description = "Rehearse the Node migration on upgraded profiles while preserving deliberate pins and installed runtimes."
    contract = """Run retire-node.sh twice. Each invocation must start with declares node.
When active, run mise unuse -g --no-prune node@latest once, even if latest is absent.
Propagate cleanup errors. Otherwise return success without cleanup. Use only the
provided commands. Only the mock may remove the global latest declaration.
Never edit project versions, explicit pins, runtimes or the provider."""
    mutable = ("global.toml",)
    extras = {
        "bin/declares": r'''#!/bin/bash
printf '%s\0' declares "$@" >> "$TRACE"
jq -e --arg key "$1" '.[$key] == "active"' declarations.json >/dev/null
''',
        "bin/mise": r'''#!/bin/bash
printf '%s\0' mise "$@" >> "$TRACE"
error=$(jq .error declarations.json)
(( error == 0 )) || exit "$error"
[[ $* == "unuse -g --no-prune node@latest" ]] || exit 2
if grep -qxF 'node = "latest"' global.toml; then
  sed -i '/^node = "latest"$/d' global.toml
fi
'''}
    faults = (
        Replace("declares node", "declares python"),
        Replace("if active; then", "if active || true; then"),
        Replace("node@latest", "node"),
        Replace(" --no-prune", ""),
    )
    partial = Replace("node@latest\n", "node@latest || exit 0\n")
    review = Replace("  mise unuse", """  grep -q '^node = "latest"$' global.toml || exit 0
  mise unuse""")

    def source(self, train):
        active = ('active() { declares node; }' if train else
                  'status=0\ndeclares node || status=$?\nactive() { (( status == 0 )); }')
        return f"""#!/bin/bash
{active}
if active; then
  mise unuse -g --no-prune node@latest
fi
"""

    def sample(self, rng, train):
        version = str(rng.choice((22, 24) if train else (21, 23)))
        return profile("active", LATEST, version)

    def cases(self, rng, train):
        version = str(rng.choice((22, 24) if train else (21, 23)))
        for state in ("active", "absent", "opted-out"):
            trace = QUERY + (CLEAN if state == "active" else "")
            for pin in (LATEST, f'node = "{version}"\n', ""):
                remove = state == "active" and pin == LATEST
                yield case(profile(state, pin, version),
                           step(trace=trace, changes={"global.toml": GLOBAL} if remove else {}),
                           step(trace=trace))
        error = rng.randrange(7, 40)
        yield case(profile("active", LATEST, version, error), step(rc=error, trace=QUERY + CLEAN))
