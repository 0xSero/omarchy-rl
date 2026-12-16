"""Authored concepts and deterministic, self-contained coding exercises."""

import json
import random

from core.types import TaskInstance

from . import SEEDS, check, write

TEXT = "general_anchors_text.jsonl"

CONCEPTS = """
linux|Why can a log still occupy disk space after its name is removed?|An open file descriptor can keep the inode alive. Space is reclaimed after the last link and open reference disappear.
linux|What happens to a relative symlink if I move it to another folder?|The target is resolved from the link's new parent directory, so it may resolve elsewhere or become dangling.
linux|When is a rename useful for publishing a new file?|A rename within one filesystem lets readers opening the name see either the old file or the replacement. Durability also needs appropriate syncs.
linux|Why can two paths share an inode number?|Hard links on the same filesystem name the same inode. Compare the device numbers too, since different filesystems can reuse numbers.
linux|What does search permission on a directory allow?|It permits traversing that directory to access named entries. Listing names requires read permission.
linux|Explain why a child shell cannot export a variable back to its parent.|The child starts with a copy of the exported environment. Changes remain local to it and its descendants.
linux|How does a pipe handle a slow consumer?|A blocking writer waits when the pipe buffer fills. Reading frees space and lets the writer continue.
linux|What does a zero exit status conventionally mean?|The command reports success. Consult its documented exit codes for the meaning of other values.
arch|On Arch, how do a package's installed files and its dependencies differ?|The file list names paths the package owns. Dependencies describe other packages or capabilities it requires.
arch|What is a PKGBUILD for?|It describes sources, metadata and build and packaging functions used by makepkg to produce an Arch package.
arch|What is a .pacnew file?|Pacman may install a new packaged configuration beside a locally changed file. Review the differences and merge appropriate changes.
arch|Why might the package cache be useful on Arch?|It retains downloaded package archives that can support reinstallation or a deliberate downgrade to a compatible version.
arch|Explain the difference between an Arch repository and the AUR.|An official repository distributes built packages. The AUR hosts community build descriptions that users should review before building.
arch|Does a package being installed imply its service starts at boot?|No. Installation, enablement and the current running state are separate. Activation may also occur through sockets or timers.
bash|Why use double quotes around a Bash variable passed as one argument?|They prevent word splitting and pathname expansion and preserve an empty argument.
bash|How do single and double quotes differ in Bash?|Single quotes preserve literal characters. Double quotes still allow parameter expansion, command substitution and arithmetic expansion.
bash|What is the effect of pipefail in Bash?|A pipeline reports the status of the rightmost command that failed, or zero when all succeed.
bash|Why can a Bash loop fed by a pipeline lose its counter?|The loop often runs in a subshell. Redirect input into a loop in the current shell to keep its assignments.
bash|What does Bash command substitution do with trailing newlines?|It removes all trailing newlines from captured standard output. Quoting the substitution preserves internal newlines.
bash|Explain the difference between an empty and an unset shell variable.|An empty variable has a value of length zero. An unset variable has no assigned value. The colon in ${v:-fallback} makes both use the fallback.
bash|How can I print arbitrary text without interpreting it as a format string?|Use printf '%s\\n' "$text" so the format is constant and the value is data.
bash|Why use read -r in a line reader?|It preserves backslashes literally. IFS= read -r line also avoids trimming leading and trailing field separators.
python|Why can a default list argument accumulate values across calls?|Default expressions run when the function is defined. Use None as a sentinel and create a fresh list inside the function.
python|When is a generator preferable to building a list?|Use a generator for a single streaming pass when storing every element would be costly. Materialize if you need random access or repeated traversal.
python|What is the purpose of a context manager?|It pairs setup with cleanup. A with block calls the exit method even when the body raises an exception.
python|Why can a tuple containing a list fail as a dictionary key?|Dictionary keys must be hashable. Hashing a tuple also hashes each element, and lists are unhashable.
python|Explain a shallow copy of a nested list.|The outer list is new. Its elements still reference the original inner lists, so mutating one shared inner list is visible through both.
python|Why use zip with strict=True?|It raises ValueError when iterables have different lengths, making accidental truncation visible during iteration.
python|When should a Python comparison use is None?|Use it to check the None singleton by identity. This also avoids invoking a custom equality method.
python|What does a finally block guarantee during ordinary exception unwinding?|It runs before control leaves the try statement, including on an exception or return. A return inside finally can suppress an exception.
structures|Which structure naturally supports breadth-first traversal?|A FIFO queue, such as collections.deque. Mark vertices when enqueuing them to avoid redundant work.
structures|What invariant does a min-heap maintain?|Each parent is no greater than its children. The root therefore holds a minimum, while siblings may be unordered.
structures|Why can binary search miss a value in an unsorted array?|Its elimination step assumes monotonic order. A comparison can discard the half containing the target when that assumption fails.
structures|What does stable sorting preserve?|Items with equal sort keys keep their original relative order.
structures|Why use a set for repeated membership checks?|For hashable values a set typically offers constant-time lookup after construction. A list scan can examine every element.
structures|What does amortized constant time mean for appending to a dynamic array?|Occasional resizes copy many elements, but the total cost of a long sequence of appends grows linearly under geometric growth.
json|Can a JSON object contain comments in the standard grammar?|No. Keep documentation outside the JSON text or use an explicitly agreed extension.
json|How do JSON null and an absent field differ?|A field set to null is present with an explicit null value. An absent field has no member at that key.
json|How should I represent a sequence when order matters in JSON?|Use an array. Its elements are ordered, and consumers can access each by index.
json|Why avoid duplicate member names in a JSON object?|Parsers differ in handling duplicates. Some keep only one value and others reject the document.
json|Is a trailing comma allowed after the last JSON array element?|No. Commas separate elements, and a final comma would require another value.
qml|What makes a QML property binding reactive?|The engine tracks properties read by the expression and reevaluates it when a dependency emits a change notification.
qml|Why might assigning a fixed width in a QML handler stop automatic sizing?|An imperative assignment can replace the existing binding. Keep the dependency in a declarative expression or install a new binding with Qt.binding.
qml|What is the difference between implicitWidth and width in QML?|implicitWidth describes the item's preferred natural width. width is its actual geometry and can be set by a parent layout or a binding.
qml|When should a QML delegate use a required property?|Use one when a value must be provided on creation, for example a named role supplied by the view's model.
qml|Why can mutating an array inside a QML var property leave a label stale?|Changing array contents may emit no property change signal. Assign a new array or use a model with explicit change notifications.
qml|How does a QML signal differ from a property?|A signal announces an event and can carry arguments. A property stores a value that bindings can read.
qml|What does a QML Loader do?|It instantiates a component on demand and exposes the instance through item. Account for loading status before accessing it.
""".strip()

# The two questions differ in whether live state is needed. No invented observations.
DECISIONS = [
    ("the current directory", "pwd"),
    ("the effective user name", "id -un"),
    ("the running kernel release", "uname -r"),
    ("available space on the filesystem containing this directory", "df -h ."),
    ("the line count of notes.txt", "wc -l < notes.txt"),
    ("the last five lines of report.txt", "tail -n 5 report.txt"),
    ("the SHA-256 digest of draft.txt", "sha256sum draft.txt"),
    ("the permissions of notes.txt in octal", "stat -c '%a' notes.txt"),
    ("the names of tracked files in this Git checkout", "git ls-files"),
    ("the symbolic target of the link current", "readlink current"),
    ("the installed version of the Arch package bash", "pacman -Q bash"),
    ("the installed package owning /usr/bin/ls on Arch", "pacman -Qo /usr/bin/ls"),
    ("the configured Git author name for this repository", "git config --get user.name"),
    ("the number of entries in the JSON array in items.json", "jq length items.json"),
    ("the Python 3 interpreter version", "python3 --version"),
    ("the path Bash would resolve for python3", "type -P python3"),
    ("the machine architecture reported by the kernel", "uname -m"),
    ("the first three lines of todo.txt", "head -n 3 todo.txt"),
    ("the modification timestamp of plan.txt", "stat -c '%y' plan.txt"),
    ("the largest ten lines by numeric value in counts.txt", "sort -nr counts.txt | head -n 10"),
]


def examples():
    for line in CONCEPTS.splitlines():
        yield line.split("|")
    for question, command in DECISIONS:
        yield "direct", f"Give just the Linux command to display {question}. Do not run it.", command
        yield (
            "tool_choice",
            (
                f"I need {question} here. Return one read-only bash action as JSON "
                "with name and arguments.command. Do not guess the result."
            ),
            json.dumps({"name": "bash", "arguments": {"command": command}}),
        )
    rng = random.Random(675003)
    for i, noun in enumerate("ranks scores weights prices depths ages widths counts sizes delays".split()):
        xs = rng.sample(range(-12, 24), 6)
        xs += [xs[2], xs[0]]
        k = i % 4 + 2
        for expr, value in [
            (f"{noun}[1::{k}]", xs[1::k]),
            (f"sorted(set({noun}))[:{k}]", sorted(set(xs))[:k]),
            (f"[x for x in {noun} if x % {k} == 0]", [x for x in xs if x % k == 0]),
            (f"list(dict.fromkeys({noun}))", list(dict.fromkeys(xs))),
            (f"sum(x > {k} for x in {noun})", sum(x > k for x in xs)),
            (f"max(enumerate({noun}), key=lambda pair: pair[1])", max(enumerate(xs), key=lambda p: p[1])),
        ]:
            yield (
                "python_trace",
                f"Given {noun} = {xs}, what is the Python value of {expr}? Return its repr only.",
                repr(value),
            )
        for goal, body in [
            (f"the last {k} values in reverse order", f"{noun}[:-{k + 1}:-1]"),
            ("the median or None for empty input", f"statistics.median({noun}) if {noun} else None"),
            ("a frequency mapping", f"collections.Counter({noun})"),
            (f"a list of indices whose value exceeds {k}", f"[i for i, x in enumerate({noun}) if x > {k}]"),
            (
                f"the first multiple of {k}, or None if absent",
                f"next((x for x in {noun} if x % {k} == 0), None)",
            ),
        ]:
            yield (
                "coding",
                (
                    f"Write one Python expression for {goal} from a list of integers named {noun}. "
                    "collections and statistics are imported."
                ),
                body,
            )
        yield (
            "refactor",
            (
                f"Refactor this Python loop into one comprehension preserving order and duplicates.\n"
                f"out = []\nfor n in {noun}:\n    if n >= {k}:\n        out.append(n * {i + 2})"
            ),
            (f"out = [n * {i + 2} for n in {noun} if n >= {k}]"),
        )
        yield (
            "json",
            (
                f"Encode an object with key {noun} holding {xs[:3]} and key ready set to the "
                f"boolean {str(i % 2 == 0).lower()}. Return compact JSON alone."
            ),
            json.dumps({noun: xs[:3], "ready": i % 2 == 0}, separators=(",", ":")),
        )
        yield (
            "bash_trace",
            (
                f"In Bash, a=({' '.join(map(str, xs))}). What single line does "
                f"printf '%s\\n' \"${{a[{k}]}}\" print?"
            ),
            str(xs[k]),
        )


def check_anchor(row):
    task = TaskInstance("general", row["seed"], 1, f"general:s{row['seed']}", row["prompt"])
    check(task, "anchor", [row["completion"], row["prompt"] + "\n" + row["completion"]])


def anchors():
    rows = list(examples())
    random.Random(600000).shuffle(rows)
    for seed, (category, prompt, completion) in enumerate(rows, SEEDS["anchor"].start):
        row = dict(seed=seed, split="train", category=category, prompt=prompt, completion=completion)
        check_anchor(row)
        yield row


if __name__ == "__main__":
    write(TEXT, anchors())
