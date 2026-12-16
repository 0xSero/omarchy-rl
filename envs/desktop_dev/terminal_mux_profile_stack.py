"""Compile a small documented tmux dialect alongside per-session terminal settings."""

from envs._sampling import opaque_tag
import json

from ._base import DesktopEnv


COMPILER = r"""import configparser, json, shlex, subprocess, sys, tomllib
from pathlib import Path

# Only this workstation's three directives are supported. Includes resolve at project root.
keys, options, seen = {}, {}, set()
def load(path):
    if path in seen:
        raise ValueError(f"repeated include: {path}")
    seen.add(path)
    for line in Path(path).read_text().splitlines():
        match shlex.split(line, comments=True):
            case []:
                continue
            case ["source-file", include]:
                load(include)
            case ["bind-key", "-n", key, action]:
                if key in keys:
                    raise ValueError(f"conflicting binding: {key}")
                keys[key] = action
            case ["set", "-g", name, value]:
                options[name] = value
            case _:
                raise ValueError(line)

load("tmux.conf")
prompt = configparser.ConfigParser(interpolation=None)
prompt.read("prompt.ini")
profile = subprocess.check_output(["bash", "select.sh", sys.argv[1]], text=True).strip()
base = tomllib.loads(Path("profiles.toml").read_text())
local = tomllib.loads(Path("local.toml").read_text())
print(json.dumps(dict(profile=profile, display=base[profile] | local.get(profile, {}),
                      prompt=dict(prompt[profile]), keys=keys, mux=options)))
"""


class TerminalMuxProfileStackEnv(DesktopEnv):
    env_family = "terminal_mux_profile_stack"
    description = "Resolve layered workstation profiles and multiplexed shortcuts."

    def generate(self, seed, tier=1):
        rng = self.rng(seed, tier)
        desk, travel = [f"{s}{rng.randrange(10, 99)}" for s in ("bench", "field")]
        tag = rng.choice(["roam", "battery", "train"]) + str(rng.randrange(100))
        fonts = rng.sample(["Cascadia Mono", "Iosevka", "JetBrains Mono", "Fira Code"], 3)
        size = rng.randrange(8, 41) * 1000
        colors = [f"#{rng.randrange(0x1000000):06x}" for _ in range(2)]
        bells = rng.sample(["visual", "off", "urgent"], 2)
        keys = [f"M-{c}" for c in rng.sample("abcdefgkmnpqrsuvwxyz", 3)]
        actions = rng.sample(["new-window", "next-window", "previous-window", "detach-client"], 3)
        bindings = dict(zip(keys, actions))
        snippet = f"mux/{desk}.conf"
        user = f"# local preferences ({desk})\n[personal]\nligatures = false\n"
        footer = f"# keep this workspace setting\nset -g history-limit {size}\n"
        display, prompt, tables = {}, {}, []
        for i, name in enumerate((desk, travel)):
            display[name] = dict(fonts=fonts[i:] + fonts[:i], scrollback=size // (i + 1), bell=bells[i])
            prompt[name] = dict(accent=colors[i], symbol=(">" if i else "+"))
            tables.append(
                f"[{name}]\n" + "".join(f"{k} = {json.dumps(v)}\n" for k, v in display[name].items())
            )
        good = {
            "compile.py": COMPILER,
            "profiles.toml": "\n".join(tables),
            "local.toml": f"[{travel}]\n# inherits display defaults\n\n" + user,
            "prompt.ini": "".join(
                f"[{k}]\naccent={v['accent']}\nsymbol={v['symbol']}\n" for k, v in prompt.items()
            ),
            "tmux.conf": f"source-file mux/basic.conf\nsource-file {snippet}\n",
            "mux/basic.conf": f"bind-key -n {keys[0]} {actions[0]}\n",
            snippet: "".join(f"bind-key -n {k} {bindings[k]}\n" for k in keys[1:]) + footer,
            "select.sh": f'if [[ "$1" == "{tag}" ]]; then echo {travel}; else echo {desk}; fi\n',
        }
        broken = {snippet: good[snippet].replace(keys[1], keys[0])}
        if tier >= 2:
            broken["profiles.toml"] = good["profiles.toml"].replace(fonts[0], fonts[0] + r"\q", 1)
        if tier >= 3:
            broken["local.toml"] = good["local.toml"].replace(
                "# inherits display defaults", f"scrollback = {size}"
            )
        if tier == 4:
            broken["select.sh"] = good["select.sh"].replace("==", "!=")
        flaw = {snippet: good[snippet].replace(actions[1], actions[0])}
        prompt_text = (
            f"Repair the workspace resolved by python3 compile.py SESSION. Only the exact session "
            f"{tag} selects {travel}, otherwise use {desk}. Keep the original display defaults "
            f"including font order, bells and scrollback ({size} for {desk}, {size // 2} for {travel}). "
            f"Use the unescaped font name {fonts[0]}. Preserve prompt colors, the personal section "
            f"and history setting verbatim. Each global key must have one action across includes. "
            + ", ".join(f"{k} runs {v}" for k, v in bindings.items())
            + ". Keep the compiler unchanged."
        )
        return self.episode(
            seed,
            tier,
            f"rl-term/env_{opaque_tag(self.env_family, seed, tier)}",
            prompt_text,
            good,
            broken,
            flaw,
            dict(tag=tag, desk=desk, travel=travel, display=display, prompt=prompt, keys=bindings, size=size),
            blocks={"local.toml": user, snippet: footer},
        )

    probe = r"""
for session in (p["tag"], p["tag"]+"2", "", p["desk"]):
    name = p["travel"] if session == p["tag"] else p["desk"]
    result = run("python3", "-IB", "compile.py", session)
    target = dict(profile=name, display=p["display"][name], prompt=p["prompt"][name],
                  keys=p["keys"], mux={"history-limit":str(p["size"])})
    checks["session_"+session] = emits_json(result, target)
"""
