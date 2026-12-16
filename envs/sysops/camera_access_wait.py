"""Replay platform, udev and changing media permissions without device nodes."""
import json

from .soundwire_enumeration_wait import Replay, Replace, case, step


def inventory(names, frames, platform="Qualcomm"):
    return {"platform.txt": platform + "\n", "media.json": json.dumps(names),
            "access.json": json.dumps(frames)}


class CameraAccess(Replay):
    env_family = "camera_access_wait"
    main = "wait-media.sh"
    description = "Check the camera sign-in delay against the recorded media inventory and access timeline."
    contract = """Run wait-media.sh N. Only on Qualcomm, query tags exactly once in inventory
order for each existing media* non-directory. Keep devices tagged :uaccess:.
All selected devices must have both r and w. Check every tick, stopping when ready.
On each denied pass use sleep 0.1, including the last of N. Always return 0.
Use the supplied probes. Never edit permissions."""
    extras = {"media.bash": r'''tick=0
qualcomm() { [[ $(<platform.txt) == Qualcomm ]]; }
inventory() { jq -r '.[] | select(.exists and (.dir|not)) | .name' media.json; }
tags() {
  printf 'tags %s\n' "$*" >> "$TRACE"
  jq -r --arg name "$1" '.[] | select(.name==$name) | .tags' media.json
}
access() {
  jq -r --argjson t "$tick" --arg d "$1" '(.[$t] // .[-1])[$d] // ""' access.json
}
sleep() { printf 'sleep %s\n' "$*" >> "$TRACE"; ((++tick)); }
'''}
    faults = (
        Replace("qualcomm || exit 0", "qualcomm || :"),
        Replace("*:uaccess:*", "*uaccess*"),
        Replace("*r* && $mode == *w*", "*r* || $mode == *w*"),
        Replace("    fi\n  done", "    else\n      exit 0\n    fi\n  done"),
    )
    partial = Replace("sleep 0.1", "sleep 1")
    review = Replace("  sleep 0.1", "  (( i + 1 < $1 )) && sleep 0.1")

    def source(self, train):
        scan = ('while read -r dev; do', 'done < <(inventory)') if train else (
            'mapfile -t nodes < <(inventory)\nfor dev in "${nodes[@]}"; do', 'done')
        return f"""#!/bin/bash
source ./media.bash
qualcomm || exit 0
devices=()
{scan[0]}
  [[ $dev == media* ]] || continue
  [[ $(tags "$dev") == *:uaccess:* ]] && devices+=("$dev")
{scan[1]}
for ((i=0; i<$1; i++)); do
  waiting=0
  for dev in "${{devices[@]}}"; do
    mode=$(access "$dev")
    if ! [[ $mode == *r* && $mode == *w* ]]; then
      waiting=1
    fi
  done
  (( waiting )) || break
  sleep 0.1
done
exit 0
"""

    @staticmethod
    def nodes(rng, train):
        n = rng.randrange(1, 15) if train else rng.randrange(16, 40)
        return [dict(name=f"media{n+i}", tags=tag, exists=True, dir=False)
                for i, tag in enumerate((":seat:uaccess:", ":uaccess:", ":uaccessory:"))]

    def sample(self, rng, train):
        nodes = self.nodes(rng, train)
        a, b, _ = [d["name"] for d in nodes]
        return inventory(nodes, [{a: "rw", b: "r"}, {a: "rw", b: "rw"}])

    def cases(self, rng, train):
        nodes = self.nodes(rng, train)
        a, b, _ = [d["name"] for d in nodes]
        calls = "".join("tags " + d["name"] + "\n" for d in nodes)
        nodes += [dict(nodes[0], name="mediaDir", dir=True),
                  dict(nodes[0], name="mediaGone", exists=False), dict(nodes[0], name="video0")]
        yield case(inventory(nodes, [{}], "Other"), step(["3"]))
        yield case(inventory(nodes[2:], [{}]), step(["3"], trace=calls.splitlines(True)[-1]))
        yield case(inventory([], [{}]), step(["3"]))
        ready = {a: "rw", b: "rw"}
        for n, frames, ticks in [(3, [ready], 0), (3, [{a: "rw", b: "r"}, ready], 1),
                                 (4, [{a: "w", b: "rw"}, {a: "rw", b: "r"}, ready], 2),
                                 (3, [{a: "rw", b: "w"}], 3), (1, [{}], 1)]:
            yield case(inventory(nodes, frames), step([str(n)], trace=calls + "sleep 0.1\n" * ticks))
