"""Observe microphone feedback through a deterministic command recorder."""

import json

from .browser_memory_policy import ReplayFamily

_RECORDER = r"""record() { jq -cn --args '$ARGS.positional' -- "$@" >> trace; }
wpctl() {
  local index
  index=$(grep -c '"get-volume"' trace || :)
  record wpctl "$@"
  if [[ $1 == get-volume ]]; then
    jq -r ".reads[$index] // empty" responses.json
  fi
}
omarchy-brightness-keyboard-mute() { record led "$@"; }
omarchy-i18n() { record translate "$@"; jq -r --arg key "$1" '.messages[$key]' responses.json; }
omarchy-osd() { record osd "$@"; }
: > trace
source mic-feedback.sh
"""


class MicrophoneIndicatorSync(ReplayFamily):
    env_family = "microphone_indicator_sync"
    target = "mic-feedback.sh"
    description = "Check microphone light and on-screen feedback with the bundled recorder."
    contract = (
        "Run bash replay.sh on a copy. Use wpctl get-volume @DEFAULT_AUDIO_SOURCE@. Without a line "
        "starting Volume: print 'No microphone found.' on stderr, show only microphone-off with "
        "audio.noMicrophone and exit 1. Otherwise set-mute on that source with toggle, read again, "
        "and use the new MUTED flag. Set keyboard mute LED on for muted, off otherwise. Translate "
        "audio.micMuted or audio.micOn and display microphone-muted or microphone respectively. "
        "Use the supplied functions and OSD -i ICON -m MESSAGE. No other output. Exit 0 on success."
    )

    def fixtures(self, rand, tag, dev):
        initial = f"Volume: 0.{rand.randrange(10, 99)}"
        reads = [initial + " [MUTED]", initial] if dev else [initial, initial + " [MUTED]"]
        messages = {f"audio.{k}": k + " " + tag for k in ("noMicrophone", "micMuted", "micOn")}
        return {"replay.sh": _RECORDER, "responses.json": json.dumps(dict(reads=reads, messages=messages))}

    def implementation(self, dev):
        check = (
            "[[ $first != Volume:* && $first != *$'\\n'Volume:* ]]"
            if dev
            else """! grep -q '^Volume:' <<< "$first" """.strip()
        )
        return """source_id=@DEFAULT_AUDIO_SOURCE@
feedback() {
  omarchy-osd -i "$1" -m "$(omarchy-i18n "$2")"
}
first=$(wpctl get-volume "$source_id")
if CHECK; then
  echo "No microphone found." >&2
  feedback microphone-off audio.noMicrophone
  exit 1
fi
wpctl set-mute "$source_id" toggle
after=$(wpctl get-volume "$source_id")
if [[ $after == *MUTED* ]]; then
  omarchy-brightness-keyboard-mute on
  feedback microphone-muted audio.micMuted
else
  omarchy-brightness-keyboard-mute off
  feedback microphone audio.micOn
fi
""".replace("CHECK", check)

    def faults(self, dev):
        return [
            ("AUDIO_SOURCE", "AUDIO_SINK"),
            ("  echo", '  wpctl set-mute "$source_id" toggle\n  echo'),
            ("$after ==", "$first =="),
            ("audio.micMuted", "audio.micOn"),
        ]

    partial = ("microphone-muted audio.micMuted", "microphone audio.micMuted")
    negatives = {
        "guess_inverse": ("$after ==", "$first !="),
        "indented_decoy": (
            'first=$(wpctl get-volume "$source_id")',
            "first=$(wpctl get-volume \"$source_id\" | sed 's/^ *//')",
        ),
    }

    cases = r"""
src = "@DEFAULT_AUDIO_SOURCE@"
read = ["wpctl", "get-volume", src]
live = "Volume: 0.62"
mute = live+" [MUTED]"
inputs = project/"responses.json"
messages = json.loads(inputs.read_text())["messages"]
trace = project/"trace"
for first, after, muted in [(live, mute, 1), (live, live, 0), (mute, mute, 1),
                            (mute, live, 0), ("notice\n"+live, mute, 1),
                            (" Volume: 0.7", mute, None), ("", live, None)]:
    put(inputs, json.dumps(dict(reads=[first, after], messages=messages)))
    expected = [read]
    if muted is None:
        icon, key = "microphone-off", "audio.noMicrophone"
    else:
        expected += [["wpctl", "set-mute", src, "toggle"], read, ["led", "on" if muted else "off"]]
        icon, key = ("microphone-muted", "audio.micMuted") if muted else ("microphone", "audio.micOn")
    expected += [["translate", key], ["osd", "-i", icon, "-m", messages[key]]]
    run("bash", "replay.sh", status=int(muted is None), outputs=[trace],
        stderr=b"No microphone found.\n" if muted is None else b"")
    assert [json.loads(row) for row in trace.read_text().splitlines()] == expected, first
"""
