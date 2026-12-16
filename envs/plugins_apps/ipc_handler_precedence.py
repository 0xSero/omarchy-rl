"""Exercise the JavaScript registry under Qt, against an independent event model."""

import json

from .browser_memory_policy import ReplayFamily

_HARNESS = r"""import QtQuick
import "handler-order.js" as Registry
Item {
    Component.onCompleted: {
        const objects = OBJECTS
        const events = EVENTS
        const targets = TARGETS
        const calls = objects.map(() => [])
        function ping(arg) {
            const id = objects.indexOf(this)
            calls[id].push(arg)
            return id + "/" + arg
        }
        for (const obj of objects) obj.ping = ping
        const history = []
        for (const [action, id, value] of events) {
            const obj = objects[id]
            if (action === "register") Registry.register(obj)
            else if (action === "remove") Registry.unregister(obj)
            else obj[action] = value
            const ids = Registry.handlers.map(h => objects.indexOf(h))
            const leaders = objects.map(h => Registry.leads(h))
            const routes = []
            for (const target of targets) {
                const arg = target + history.length
                const handler = Registry.handlerFor(target)
                const output = Registry.dispatch(target, arg)
                routes.push([handler === null ? -1 : objects.indexOf(handler), output])
            }
            history.push([ids, leaders, routes, calls.map(row => row.slice()),
                          Registry.handlers.map(h => objects.indexOf(h))])
        }
        console.log(JSON.stringify(history))
        Qt.exit(73)
    }
}
"""


class IpcHandlerPrecedence(ReplayFamily):
    env_family = "ipc_handler_precedence"
    target = "handler-order.js"
    description = "Check which live widget receives each request as handlers change."
    contract = (
        "Keep the Qt JS API. Replay handlers.json and route-transitions.json (zero-based indices). "
        "register appends once by object identity. unregister removes that object. Keep handlers in "
        "registration order through external enabled and target changes. leads(h) selects the first "
        "registered object per nonempty target regardless of enabled. handlerFor(target) returns "
        "the first enabled match or null. dispatch(target,arg) calls exactly that object's ping(arg) "
        "once and returns its result, or null without calling. No extra output."
    )

    def fixtures(self, rand, tag, dev):
        a, b = "panel" + tag, "menu" + tag
        objects = [dict(target=a, enabled=True) for _ in range(3)] + [dict(target="", enabled=True)]
        order = [2, 0, 1] if dev else [0, 1, 2]
        first, second, last = order
        events = [["register", i] for i in [*order, first, 3]]
        events += [
            ["enabled", first, False],
            ["enabled", first, True],
            ["target", first, b],
            ["remove", second],
            ["target", 3, b],
            ["enabled", first, False],
            ["remove", first],
            ["register", second],
            ["remove", last],
        ]
        return {"handlers.json": json.dumps(objects), "route-transitions.json": json.dumps(events)}

    def implementation(self, dev):
        lookup = (
            """    return handlers.find(h => h.enabled && h.target === target) || null"""
            if dev
            else """    for (const h of handlers)
        if (h.enabled && h.target === target) return h
    return null"""
        )
        return """var handlers = []
function register(h) {
    if (handlers.indexOf(h) < 0) handlers.push(h)
}
function unregister(h) {
    const index = handlers.indexOf(h)
    if (index >= 0) handlers.splice(index, 1)
}
function leads(h) {
    return !!h.target && handlers.find(x => x.target === h.target) === h
}
function handlerFor(target) {
LOOKUP
}
function dispatch(target, arg) {
    const h = handlerFor(target)
    return h ? h.ping(arg) : null
}
""".replace("LOOKUP", lookup)

    def faults(self, dev):
        return [
            (
                ("return handlers.find(" if dev else "of handlers)"),
                ("return handlers.slice().reverse().find(" if dev else "of handlers.slice().reverse())"),
            ),
            ("h.enabled && ", ""),
            self.partial,
            ("handlers.splice(index, 1)", "handlers.slice(index, 1)"),
        ]

    partial = ("if (handlers.indexOf(h) < 0) ", "")
    negatives = {
        "collapse_twins": ("handlers.indexOf(h) < 0", "!handlers.some(x => x.target === h.target)"),
        "disabled_leader": ("x.target === h.target", "x.enabled && x.target === h.target"),
        "double_call": ("h.ping(arg)", "(h.ping(arg), h.ping(arg))"),
        "stale_target": ("h.enabled && h.target", "h.enabled && (h.initial || (h.initial = h.target))"),
        "no_promotion": ("handlers.splice(index, 1)", "handlers.slice(index, 1)"),
    }

    cases = r"""
objects = json.loads((project/"handlers.json").read_text())
events = json.loads((project/"route-transitions.json").read_text())
targets = [objects[0]["target"], "menu"+params["tag"], "unknown"]
events += [["register", 3], ["target", 3, targets[0]], ["enabled", 3, False], ["remove", 3]]
qml = (project/"Replay.qml")
source = HARNESS.replace("OBJECTS", json.dumps(objects)).replace("EVENTS", json.dumps(events))
put(qml, source.replace("TARGETS", json.dumps(targets)))
order, expected, calls = [], [], [[] for _ in objects]
for step, (action, i, *value) in enumerate(events):
    if action == "register":
        if i not in order:
            order.append(i)
    elif action == "remove":
        order.remove(i)
    else:
        objects[i][action] = value[0]
    leaders, enabled = {}, {}
    for j in order:
        name = objects[j]["target"]
        if name:
            leaders.setdefault(name, j)
            if objects[j]["enabled"]:
                enabled.setdefault(name, j)
    routes = []
    for target in targets:
        j = enabled.get(target, -1)
        arg = target+str(step)
        if j != -1:
            calls[j].append(arg)
        routes.append([j, None if j == -1 else f"{j}/{arg}"])
    expected.append([order[:], [k in leaders.values() for k in range(len(objects))],
                     routes, [row[:] for row in calls], order[:]])
log = "qml: "+json.dumps(expected, separators=(",",":"))+"\n"
run("qml6", "Replay.qml", status=73, stderr=log.encode(),
    extra={"QT_FORCE_STDERR_LOGGING":"1", "QT_LOGGING_RULES":"qml.debug=true",
           "QT_QPA_PLATFORM":"offscreen", "QT_QUICK_BACKEND":"software", "QML_DISABLE_DISK_CACHE":"1"})
""".replace("HARNESS", repr(_HARNESS))
