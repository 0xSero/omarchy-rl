"""Isolated Hyprland Lua profiles with layered binding overrides."""
from envs._sampling import opaque_tag
from ._base import HOME, SysopsEnv


class HyprConfigGraphEnv(SysopsEnv):
    env_family = "hypr_config_graph"
    description = "Repair a Hyprland Lua include graph and its effective dispatch rules."

    def generate(self, seed, tier=1):
        r = self.rng(seed, tier)
        tag = opaque_tag(self.env_family, seed, tier)
        root = f"{HOME}/.config/hypr/rl_profile_{tag}"
        main, base, user, route, keys = [
            f"{root}/{n}.lua" for n in ("hyprland", "fallback", "personal",
                                       r.choice(["outputs", "layout", "placement"]),
                                       r.choice(["shortcuts", "actions", "keys"]))]

        def include(path):
            return f'dofile("{path}")\n'

        combo = f'SUPER + {r.choice(["SHIFT", "ALT", "CTRL"])} + {r.choice("ACDFGJKLMNPRSTUVXYZ")}'
        monitor = f'{r.choice(["DP", "HDMI-A"])}-{r.randint(1, 8)}'
        ws = str(r.randint(2, 48))
        scale = r.choice([1, 1.25, 1.5, 2])
        cls = r.choice(["Slate", "Orbit", "Prism"]) + tag
        command = f"hyprctl dispatch workspace {ws}"
        banner = f"-- Personal note {tag}: keep this comment verbatim.\n"
        bind = f'hl.unbind("{combo}")\nhl.bind("{combo}", hl.dsp.exec_cmd("{command}"))\n'
        good = {
            main: include(user) + include(base) + include(route),
            base: f'hl.unbind("{combo}")\nhl.bind("{combo}", hl.dsp.exec_cmd("foot"))\n',
            user: 'hl.bind("SUPER + F11", hl.dsp.exec_cmd("foot --title=notes"))\n',
            route: (f'hl.monitor({{ output = "{monitor}", mode = "preferred", position = "auto", scale = {scale} }})\n'
                    f'hl.workspace_rule({{ workspace = "{ws}", monitor = "{monitor}" }})\n'
                    f'hl.window_rule({{ match = {{ class = "^{cls}$" }}, workspace = "{ws} silent" }})\n'
                    + include(keys)),
            keys: banner + bind,
        }
        missing = bind.replace(combo, combo.split(" + ", 1)[1])
        later = include(user) + include(route) + include(base)
        wrong = good[route].replace(f'"{ws} silent"', '"1 silent"')
        if tier == 1:
            broken = {keys: banner + r.choice([missing, bind.rstrip()[:-1] + "\n"])}
        elif tier == 2:
            broken = {route: wrong, keys: banner + missing}
        elif tier == 3:
            broken = r.choice([{main: later}, {keys: banner + include(route) + bind}])
        else:
            broken = {main: later, route: wrong.replace(f'"{monitor}" }}', '"DP-99" }'),
                      keys: banner + missing + include(main)}
        prompt = (
            f"Audit the standalone Hyprland Lua profile {main}. On every load, {monitor} "
            f"should use preferred mode, auto position, scale {scale}, and host workspace {ws}. "
            f"Send class {cls} (exact match) to {ws} silently. The only active bindings should be "
            f"the personal shortcut and {combo} running '{command}' once. Retain the include tree "
            "using absolute dofile calls and the existing hl API. Load each module once. Keep "
            "personal.lua, fallback.lua and the personal comment byte-exact."
        )
        return self.episode(seed, tier, prompt, good, broken, {keys: banner + bind.replace(command, "foot")}, [user, base],
                            dict(main=main, paths=list(good), monitor=monitor, scale=scale,
                                 ws=ws, cls=cls, combo=combo, command=command),
                            blocks={keys: banner})

    probe = r'''
# Execute real Lua in a restricted environment that records the dispatch calls.
# Only allow the generated modules. Active stack and duplicate includes both fail.
lua = r"""
local files, seen, bindings, monitors, routes, rules = {}, {}, {}, {}, {}, {}
for i=1,#arg do files[arg[i]] = true end
local function chord(s)
  local parts = {}
  for key in s:upper():gmatch("%w+") do parts[#parts+1] = key end
  table.sort(parts)
  return table.concat(parts,"+")
end
local hl = {
  dsp = {exec_cmd = function(s) return s end},
  unbind = function(k) bindings[chord(k)] = nil end,
  bind = function(k,v)
    k = chord(k)
    assert(not bindings[k])
    bindings[k] = v
  end,
  monitor = function(t) table.insert(monitors,t) end,
  workspace_rule = function(t) table.insert(routes,t) end,
  window_rule = function(t) table.insert(rules,t) end
}
local scope = {hl=hl}
function scope.dofile(path)
  assert(files[path] and not seen[path])
  seen[path] = true
  assert(loadfile(path,"t",scope))()
end
scope.dofile(arg[1])
for path in pairs(files) do assert(seen[path]) end
local n = 0
for _ in pairs(bindings) do n = n+1 end
assert(n == 2 and bindings[chord("SUPER + F11")] == "foot --title=notes")
assert(bindings[chord(os.getenv("COMBO"))] == os.getenv("COMMAND"))
local m,w,r = monitors[1], routes[1], rules[1]
assert(#monitors==1 and #routes==1 and #rules==1)
assert(m.output==os.getenv("MONITOR") and m.scale==tonumber(os.getenv("SCALE")))
assert(m.position=="auto" and m.mode=="preferred" and not m.disabled)
assert(w.monitor==m.output and w.workspace==os.getenv("WS"))
assert(r.match.class=="^"..os.getenv("CLS").."$" and r.workspace==w.workspace.." silent")
assert(next(r.match,"class")==nil and next(r.match)=="class")
"""
scope = {k.upper():str(v) for k,v in p.items() if k != "paths"}
checks["effective_graph"] = run("lua", "-", *p["paths"], stdin=lua, extra=scope).returncode == 0
# Do not submit a recursive graph to the compositor's config parser.
checks["hyprland"] = False
if checks["effective_graph"]:
    result = run("Hyprland", "--verify-config", "-c", p["main"])
    checks["hyprland"] = result.returncode == 0 and "config ok" in result.stdout + result.stderr
'''
