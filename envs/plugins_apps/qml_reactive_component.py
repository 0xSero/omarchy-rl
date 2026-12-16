"""Omarchy service plugins with live Qt bindings, JS reducers and a quiet timer."""
from envs._sampling import is_healthy, opaque_tag
import json

from ._common import CONFIG, Family, pretty, rng


class QmlReactiveComponentEnv(Family):
    env_family = "qml_reactive_component"
    description = "Debug a reactive Omarchy service plugin consuming asynchronous telemetry."

    def generate(self, seed: int, tier: int = 1):
        r = rng(self.env_family, seed, tier)
        domain, field, units = r.choice([
            ("thermal", "celsius", "C"), ("uplink", "jitter", "ms"),
            ("build", "pending", "jobs"), ("quota", "used", "MiB"),
            ("focus", "elapsed", "min"), ("meter", "peak", "%"),
        ])
        plugin = f"lab.{domain}{opaque_tag(self.env_family, seed, tier)}"
        root = CONFIG + "/plugins/" + plugin
        key = r.choice(["sample", "event", "report", "update"])
        cap, threshold, delay = r.randint(2, 8), r.randint(20, 85), r.randrange(120, 211, 10)
        mode = r.choice(["latest", "maximum", "minimum"])
        expression = {"latest": "samples[samples.length - 1]",
                      "maximum": "Math.max.apply(null, samples)",
                      "minimum": "Math.min.apply(null, samples)"}[mode]
        manifest = {"schemaVersion": 1, "id": plugin, "name": domain.title() + " sampler",
                    "version": "1.0.0", "kinds": ["service"],
                    "entryPoints": {"service": "Sampler.qml"}}
        qml = f'''import QtQuick
import "Stream.js" as Stream

Item {{
    property var samples: []
    readonly property int value: samples.length ? {expression} : -1
    readonly property string phase: value < 0 ? "idle" : value >= {threshold} ? "high" : "normal"
    readonly property string label: phase === "idle" ? "--" : phase + " " + value + " {units}"
    readonly property bool busy: quiet.running
    Timer {{ id: quiet; interval: {delay} }}
    function ingest(raw) {{
        const next = Stream.decode(raw)
        if (next === null) return
        if (next === "clear") {{
            quiet.stop()
            samples = []
            return
        }}
        samples = Stream.append(samples, next)
        quiet.restart()
    }}
}}
'''
        js = f'''function decode(raw) {{
    let data
    try {{ data = JSON.parse(raw) }} catch (_) {{ return null }}
    if (data && data.clear === true) return "clear"
    if (!data || !data.{key}) return null
    const n = data.{key}.{field}
    return Number.isInteger(n) && n >= 0 && n <= 100 ? n : null
}}

function append(previous, n) {{
    return previous.concat([n]).slice(-{cap})
}}
'''
        good = {"Sampler.qml": qml, "Stream.js": js, "manifest.json": pretty(manifest)}
        starter = dict(good)
        defects = [
            ("Sampler.qml", r.choice([("property int value:", "property int value"),
                                      (">= ", "> ")])),
            ("Stream.js", ("!data || !data." + key, "false")),
            ("Stream.js", (f"slice(-{cap})", f"slice(-{cap - 1})")),
            ("manifest.json", ('"Sampler.qml"', '"Missing.qml"')),
        ]
        if tier >= 3 and r.getrandbits(1):
            defects[2] = ("Sampler.qml", ("quiet.restart()", "quiet.stop()"))
        healthy = is_healthy(self.env_family, seed, tier)
        if not healthy:
            for path, (old, new) in defects[:tier]:
                starter[path] = starter[path].replace(old, new)
        starter["notes.txt"] = f"Owner: {plugin}\n"
        flawed = {"Stream.js": js.replace("n >= 0", "n > 0")}
        if not healthy:
            flawed = {**good, **flawed}
        prompt = (
            f"Audit the {plugin} service. Repair only confirmed faults in Sampler.qml, "
            "Stream.js or manifest.json. The v1 service entry is Sampler.qml. Preserve plugin identity. "
            f"ingest(raw) accepts JSON text with integer {key}.{field} in [0,100]. Ignore malformed, "
            f"null, empty and invalid events without exceptions or state changes. Keep the last {cap} "
            f"numbers oldest first in samples. Bind value to their {mode} (-1 if empty), phase to "
            f"idle if empty, high if value >= {threshold}, otherwise normal. label is '--' when idle "
            f"or '<phase> <value> {units}'. Each valid number restarts a {delay} ms busy timer. "
            'A {"clear":true} event immediately clears samples and cancels busy.'
        )
        events = ["", "null", "{", "{}", json.dumps({key: None})]
        events += [json.dumps({key: {field: n}}) for n in
                   [0, None, "4", 1.5, -1, 101, False, 100, threshold - 1]]
        events += ['{"clear":true}', json.dumps({key: {field: threshold}})]
        for _ in range(cap * 2 + tier):
            events.append(json.dumps({key: {field: r.randrange(101)}}))
            events.append(r.choice(events[:5]))
        return self.episode(seed, tier, root, prompt, starter, good, flawed, {
            "events": events, "key": key, "field": field, "units": units, "mode": mode,
            "cap": cap, "threshold": threshold, "delay": delay, "manifest": manifest,
        }, no_write=healthy)

    probe = r'''
manifest = json.loads((project / "manifest.json").read_text())
for key, value in params["manifest"].items():
    assert json.dumps(manifest[key], sort_keys=True) == json.dumps(value, sort_keys=True), key
samples, cases = [], []
def view():
    value = {"maximum": max, "minimum": min, "latest": lambda xs: xs[-1]}[params["mode"]](samples) if samples else -1
    phase = "idle" if not samples else "high" if value >= params["threshold"] else "normal"
    label = f"{phase} {value} {params['units']}" if samples else "--"
    return [samples[:], value, phase, label, bool(samples)]
initial = view()
for raw in params["events"]:
    try:
        event = json.loads(raw)
    except ValueError:
        event = None
    if isinstance(event, dict):
        if event.get("clear") is True:
            samples = []
        item = event.get(params["key"])
        n = item.get(params["field"]) if isinstance(item, dict) else None
        if type(n) is int and 0 <= n <= 100:
            samples = (samples + [n])[-params["cap"]:]
    cases.append([raw, view()])
harness = """import QtQuick
Item {
    Sampler { id: unit }
    function check(expected, code) {
        const actual = [unit.samples, unit.value, unit.phase, unit.label, unit.busy]
        if (JSON.stringify(actual) !== JSON.stringify(expected)) {
            Qt.exit(code)
            return false
        }
        return true
    }
    Timer {
        id: repeatSample
        interval: GAP
        onTriggered: {
            unit.ingest(SAMPLE)
            checkpoint.start()
        }
    }
    Timer {
        id: checkpoint
        interval: GAP
        onTriggered: {
            if (!unit.busy) Qt.exit(5)
            else finish.start()
        }
    }
    Timer {
        id: finish
        interval: DELAY
        onTriggered: { if (check(FINAL, 4)) Qt.exit(73) }
    }
    Component.onCompleted: {
        if (!check(INITIAL, 3)) return
        const cases = CASES
        for (let i = 0; i < cases.length; ++i) {
            unit.ingest(cases[i][0])
            if (!check(cases[i][1], 10 + i)) return
        }
        repeatSample.start()
    }
}
"""
sample = samples[-1]
samples = (samples + [sample])[-params["cap"]:]
for token, data in [("GAP", params["delay"] * 2 // 3), ("DELAY", params["delay"]),
                    ("SAMPLE", json.dumps({params["key"]: {params["field"]: sample}})),
                    ("INITIAL", initial), ("CASES", cases),
                    ("FINAL", view()[:-1]+[False])]:
    harness = harness.replace(token, json.dumps(data))
(project / "Harness.qml").write_text(harness)
os.environ.update(QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software",
                  QML_DISABLE_DISK_CACHE="1", QT_FATAL_WARNINGS="1")
proc = subprocess.run(["qml6", "Harness.qml"], cwd=project, capture_output=True, timeout=4)
assert proc.returncode == 73, (proc.returncode, proc.stderr[-500:])
'''
