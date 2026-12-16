"""Simulate session policy and export a CD cue index from recorded takes."""

from envs._sampling import opaque_tag
import json

from ._base import DesktopEnv


ROUTER = """import json, subprocess, sys
from pathlib import Path

# We use the strict JSON subset of SPA-JSON. Later matching rules update node properties.
nodes = json.load(sys.stdin)
for path in sorted(Path("rules").glob("*.conf")):
    for rule in json.loads(path.read_text())["monitor.rules"]:
        priority = rule["actions"]["update-props"]["priority.session"]
        if type(priority) is not int:
            raise TypeError("priority.session must be an integer")
        for node in nodes:
            if any(match.items() <= node.items() for match in rule["matches"]):
                node["priority.session"] = priority
rows = "".join(f"{n['node.name']} {n['priority.session']}\\n" for n in nodes
               if n.get("media.class") == "Audio/Sink" and "priority.session" in n)
subprocess.run(["lua", "choose.lua"], text=True, input=rows, check=True)
"""

LUA = """local best, rank = "none", -1
for row in io.lines() do
  local id, score = row:match("^(%S+) (%d+)$")
  score = tonumber(score)
  if score > rank then best, rank = id, score end
end
print(best)
"""

EXPORT = r"""import json, sys

def cue(ms):
    minutes, rest = divmod(ms, 60000)
    seconds, fraction = divmod(rest, 1000)
    return f"{minutes:02}:{seconds:02}:{fraction * 75 // 1000:02}"

offset, seen, index = 0, set(), []
for take in json.load(sys.stdin):
    key = take["take_id"]
    if key in seen:
        continue
    seen.add(key)
    index.append(dict(id=key, title=take["title"], start=cue(offset)))
    offset += take["duration_ms"]
print(json.dumps(index, ensure_ascii=False))
"""


class AudioMediaPipelineGymEnv(DesktopEnv):
    env_family = "audio_media_pipeline_gym"
    description = "Recover studio monitor selection and frame-accurate session cue sheets."

    def generate(self, seed, tier=1):
        rng = self.rng(seed, tier)
        roles = ["studio", "hdmi", "bluez"] + rng.sample(["dock", "loop", "aux"], rng.randint(1, 3))
        rng.shuffle(roles)
        nodes = [
            {
                "node.name": f"{role}_{rng.randrange(1000, 9999)}",
                "media.class": "Audio/Sink",
                "device.profile": rng.choice(["wide", "flat", "near"]),
            }
            for role in roles
        ]
        studio = roles.index("studio")
        thief = roles.index(rng.choice(["hdmi", "bluez"]))
        base = rng.randrange(300, 600)
        ranks = rng.sample(range(50, base), len(nodes))
        ranks[studio], ranks[thief] = base + 200, base + 100

        def rule(i, rank):
            return {
                "matches": [{k: nodes[i][k] for k in ("node.name", "device.profile")}],
                "actions": {"update-props": {"priority.session": rank}},
            }

        def conf(rules):
            return json.dumps({"monitor.rules": rules}, indent=2) + "\n"

        first, override = "rules/12-ports.conf", "rules/64-session.conf"
        catalog = [
            dict(
                take_id=f"t{n}",
                title=f'{rng.choice(["Écho", "風", "Luz"])} "{n}"',
                duration_ms=rng.randrange(1001, 150000),
            )
            for n in rng.sample(range(100, 999), 4 + tier)
        ]
        good = {
            "route.py": ROUTER,
            "choose.lua": LUA,
            "index.py": EXPORT,
            first: conf([rule(studio, ranks[studio])]),
            "rules/38-room.conf": conf([rule(i, r) for i, r in enumerate(ranks) if i not in (studio, thief)]),
            override: conf([rule(thief, ranks[thief])]),
            "ports.json": json.dumps(nodes, indent=2) + "\n",
            "takes.json": json.dumps(catalog + [catalog[1]], ensure_ascii=False, indent=2) + "\n",
        }
        broken = {
            first: conf([rule(studio, str(ranks[studio]))])
            if rng.randrange(2)
            else good[first].replace("\n  ]", ",\n  ]")
        }
        if tier >= 2:
            broken[override] = conf([rule(thief, base + 300)])
        if tier >= 3:
            broken["index.py"] = EXPORT.replace("fraction * 75", "fraction * 100")
        if tier == 4:
            broken["index.py"] = broken["index.py"].replace('key = take["take_id"]', 'key = take["title"]')
        flaw = {first: conf([rule(studio, base + 50)])}
        prompt = (
            f"Restore studio monitoring and session indexing. Run python3 route.py < ports.json. "
            f"Use strict JSON rule files, integer priority.session {ranks[studio]} for "
            f"{nodes[studio]['node.name']} and {ranks[thief]} for {nodes[thief]['node.name']}. "
            "Match only the listed profiles. Highest available sink wins, or none. Preserve other "
            "ports and the router. Run python3 index.py < takes.json to emit UTF-8 JSON cue entries "
            "(id, title, start). Keep the first occurrence of each take_id in input order even if "
            "titles coincide. Use cumulative unique milliseconds and MM:SS:FF at 75 frames/s, "
            "rounding down only at display time. Keep both data files intact."
        )
        return self.episode(
            seed,
            tier,
            f"rl-media/pipe_{opaque_tag(self.env_family, seed, tier)}",
            prompt,
            good,
            broken,
            flaw,
            dict(nodes=nodes, ranks=ranks, catalog=catalog, studio=studio, thief=thief),
        )

    probe = r"""
nodes, ranks = p["nodes"], p["ranks"]
s, t = p["studio"], p["thief"]
for label, active in (("all", nodes), ("reverse", nodes[::-1]), ("silent", []),
                      ("fallback", [n for n in nodes if n != nodes[s]]),
                      ("room", [n for i,n in enumerate(nodes) if i not in (s,t)]),
                      ("profile", [nodes[t], {**nodes[s], "device.profile":"offline"}]),
                      ("input", [{**nodes[s], "media.class":"Audio/Source"}])):
    available = [i for i,n in enumerate(nodes) if n in active]
    winner = nodes[max(available, key=ranks.__getitem__)]["node.name"] if available else "none"
    result = run("python3", "-IB", "route.py", stdin=json.dumps(active))
    checks[label] = result.returncode == 0 and result.stdout == winner + "\n"
for idx, priority in ((s,ranks[s]), (t,ranks[t])):
    # Observe the actual configured score, since winning alone cannot establish priority.
    try:
        table = json.loads(Path("rules/12-ports.conf" if idx==s else "rules/64-session.conf").read_text())
        rule, = table["monitor.rules"]
        checks["policy_"+str(idx)] = (rule["actions"]["update-props"]["priority.session"] == priority
            and rule["matches"] == [{k:nodes[idx][k] for k in ("node.name","device.profile")}])
    except (OSError, ValueError, KeyError, TypeError):
        checks["policy_"+str(idx)] = False
takes = p["catalog"]
dupe = {**takes[0], "title":"reissue", "duration_ms":90000}
same = {**takes[1], "title":takes[0]["title"]}
for i, rows in enumerate((takes+[takes[1]], [takes[0], same, dupe, *takes[2:]],
                          [{**takes[0], "duration_ms":60999}, *takes[1:]], [])):
    expected, used, ms = [], set(), 0
    for row in rows:
        if row["take_id"] in used:
            continue
        used.add(row["take_id"])
        frames = ms * 75 // 1000
        stamp = f"{frames//4500:02}:{frames//75%60:02}:{frames%75:02}"
        expected.append(dict(id=row["take_id"], title=row["title"], start=stamp))
        ms += row["duration_ms"]
    result = run("python3", "-IB", "index.py", stdin=json.dumps(rows))
    checks["cue_"+str(i)] = emits_json(result, expected)
"""
