"""Replay independent Chrome and Chromium flag files, including shared links."""

from .browser_memory_policy import ReplayFamily


class ChromiumFeatureMerge(ReplayFamily):
    env_family = "chromium_feature_merge"
    target = "add-feature.sh"
    description = (
        "Check that adding a Chromium feature preserves my other switches, trial parameters and comments."
    )
    contract = (
        "bash add-feature.sh NAME takes one ASCII alphanumeric name, otherwise exit 1 without writing. "
        "For each existing .config/{chromium,chrome}-flags.conf under HOME, extend its single active "
        "--enable-features= token in place, comma separated. Ignore # comments. A : or < suffix is "
        "part of an existing feature. If absent append a new switch line with a final newline, "
        "separating it from any unterminated line. Preserve all other bytes and links. Exit 0 silently "
        "on valid input. Repeating must cause no writes."
    )

    def fixtures(self, rand, tag, dev):
        tail = "\t--silent # local" if dev else " # local\n"
        return {
            ".config/chromium-flags.conf": f"--enable-features={tag}Long{tail}",
            ".config/chrome-flags.conf": f"# --enable-features={tag}\n--enable-features=Fast<Trial{tail}",
        }

    def implementation(self, dev):
        paths = (
            'base / (browser + "-flags.conf") for browser in ("chrome", "chromium")'
            if dev
            else 'base / "chromium-flags.conf", base / "chrome-flags.conf"'
        )
        return r"""python3 -IB - "$@" <<'PY'
import re, sys
from pathlib import Path
if len(sys.argv) != 2 or not re.fullmatch("[a-zA-Z0-9]+", sys.argv[1]):
    sys.exit(1)
name = sys.argv[1]
base = Path.home() / ".config"
for path in (PATHS):
    if not path.is_file():
        continue
    text = path.read_bytes().decode()
    active = re.sub(r"(?<!\S)#.*", lambda m: " " * len(m[0]), text)
    match = re.search(r"(?<!\S)--enable-features=(\S*)", active)
    if match:
        items = match[1]
        if any(re.split("[:<]", item)[0] == name for item in items.split(",")):
            continue
        pos = match.end()
        text = text[:pos] + ("," if items else "") + name + text[pos:]
    else:
        if text and not text.endswith("\n"):
            text += "\n"
        text += "--enable-features=" + name + "\n"
    path.write_bytes(text.encode())
PY
""".replace("PATHS", paths)

    def faults(self, dev):
        return [
            ('any(re.split("[:<]", item)[0] == name for item in items.split(","))', "name in items"),
            ("match = re.search", "active = text\n    match = re.search"),
            ("pos = match.end()", "pos = len(text.rstrip())"),
            ("if not path.is_file():\n        continue", "path.touch(exist_ok=True)"),
        ]

    partial = ("if not path.is_file():", 'if path.name == "chrome-flags.conf" or not path.is_file():')
    negatives = {
        "rewrite_on_repeat": (
            "            continue",
            "            path.write_text(text)\n            continue",
        ),
        "miss_trial": ('re.split("[:<]", item)[0]', "item"),
        "count_comments": ("match = re.search", "active = text\n    match = re.search"),
        "break_link": ("path.write_bytes", "path.unlink()\n    path.write_bytes"),
    }

    cases = r"""
base = project/".config"
a, b = [base/(name+"-flags.conf") for name in ("chromium", "chrome")]
for args in ([], [""], ["a-b"], ["two words"], ["a_b"], ["A,B"], ["é"]):
    run("bash", "add-feature.sh", *args, status=1, stderr=None)
n = "Test" + params["tag"] + "3"
flag = "--enable-features="
line = flag+n+"\n"
comment = "# "+line
longer = flag+n+"More"
tail = "\t--other # keep\n"
trial = flag+"A,"+n+"<Study,B\n"
param = flag+n+":key/value,B"
# Explicit before/after byte pairs are independent of the candidate parser.
for left, right, shared in [
    ((longer+tail, longer+","+n+tail), (comment, comment+line), False),
    ((trial, trial), (param, param), False),
    ((flag+" # text", flag+n+" # text"), ("--other", "--other\n"+line), False),
    ((comment+" --x "+flag+"A:B", comment+" --x "+flag+"A:B,"+n), None, False),
    (None, ("", line), False),
    ((flag+"A<Trial"+tail, flag+"A<Trial,"+n+tail), None, True),
]:
    a.unlink(missing_ok=True)
    b.unlink(missing_ok=True)
    expected = {}
    if shared:
        dest = base/"shared flags"
        a.symlink_to(dest.name)
        b.symlink_to(dest.name)
        expected[dest] = left
    else:
        if left:
            expected[a] = left
        if right:
            expected[b] = right
    for path, (old, new) in expected.items():
        put(path, old)
    for repeat in (False, True):
        writable = [p for p, (old, new) in expected.items() if old != new and not repeat]
        run("bash", "add-feature.sh", n, outputs=writable)
        for path, (_, new) in expected.items():
            assert not path.is_symlink() and path.read_bytes() == new.encode(), path
        if shared:
            assert a.readlink() == b.readlink() == Path(dest.name)
"""
