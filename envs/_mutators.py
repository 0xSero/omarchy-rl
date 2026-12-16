"""Composable, SWE-smith-style fault mutators for Omarchy 4.6 artifacts.

A family describes its *correct* workspace (shell, Lua, TOML, systemd, plain
config) and a catalog of `Mutator`s. Each mutator is a small, named, typed
text transform that must hit its anchor exactly once, so a catalog that stops
matching its fixture fails loudly at generation time instead of silently
producing a healthy "broken" episode.

    chain(rng, catalog, tier)   -> 1-3 compatible faults (tier-scaled, spread over files)
    compose(files, mutators)    -> broken workspace (every step must change text)
    distractors(rng, names, n)  -> realistic, health-independent decoy files

All randomness comes from the caller's private, keyed `random.Random`
(see envs/_sampling.py). Nothing here reads a seed, a clock or the network,
and nothing here ever crosses the sandbox boundary except the files it builds.
Underscore module: never registered as an environment.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Mechanism taxonomy shared by every family (and by the cycle-2 target sheet).
CATEGORIES = {
    "shell_quoting": "an expansion lost its quotes or its escaping",
    "errexit_pipefail": "set -e / pipefail aborts on an expected non-zero status",
    "user_manager_env": "a variable never reaches the systemd user manager or the child",
    "env_scope_leak": "a per-process override leaks into, or is shadowed by, global state",
    "toml_comment_fallback": "inline comments or fallback keys are mishandled in TOML",
    "config_section": "a key sits in the wrong section, block or entry",
    "guard_scope": "a hardware or allowlist guard is too broad, too narrow or inverted",
    "file_kind_errors": "missing file vs directory vs unreadable file are conflated",
    "nonidempotent_append": "a re-run duplicates or clobbers existing content",
    "wrong_fix": "a plausible repair that moves the problem somewhere else",
}

# Faults per tier: T1 one, T2 two, T3 two or three, T4 three (when the catalog allows).
FAULTS_PER_TIER = {1: (1,), 2: (2,), 3: (2, 3), 4: (3,)}


class MutationError(ValueError):
    """A mutator no longer matches the artifact it was written for."""


# --------------------------------------------------------------------------- edits
@dataclass(frozen=True)
class Replace:
    old: str
    new: str

    def __call__(self, text):
        hits = text.count(self.old)
        if hits != 1:
            raise MutationError(f"anchor matched {hits}x: {self.old!r}")
        return text.replace(self.old, self.new)


@dataclass(frozen=True)
class DropLine:
    pattern: str  # regex matched against each line (without newline)

    def __call__(self, text):
        lines = text.splitlines(keepends=True)
        hits = [i for i, line in enumerate(lines) if re.search(self.pattern, line.rstrip("\n"))]
        if len(hits) != 1:
            raise MutationError(f"line matched {len(hits)}x: {self.pattern!r}")
        del lines[hits[0]]
        return "".join(lines)


@dataclass(frozen=True)
class MoveLine:
    """Move the single line matching `pattern` directly before (or after) `anchor`."""

    pattern: str
    anchor: str
    after: bool = False

    def __call__(self, text):
        lines = text.splitlines(keepends=True)
        src = [i for i, line in enumerate(lines) if re.search(self.pattern, line.rstrip("\n"))]
        if len(src) != 1:
            raise MutationError(f"line matched {len(src)}x: {self.pattern!r}")
        moved = lines.pop(src[0])
        dst = [i for i, line in enumerate(lines) if re.search(self.anchor, line.rstrip("\n"))]
        if len(dst) != 1:
            raise MutationError(f"anchor matched {len(dst)}x: {self.anchor!r}")
        lines.insert(dst[0] + self.after, moved)
        return "".join(lines)


@dataclass(frozen=True)
class AppendText:
    text: str
    create: bool = True

    def __call__(self, text):
        if text and not text.endswith("\n"):
            text += "\n"
        return text + self.text


# --------------------------------------------------------------------------- mutators
@dataclass(frozen=True)
class Mutator:
    """A named fault on one file. `group` marks a shared anchor: two mutators in
    the same group never chain. `symptom` is the user-visible effect, phrased
    without naming the file or line."""

    name: str
    category: str
    path: str
    edits: tuple
    symptom: str = ""
    group: str = ""
    min_tier: int = 1
    extra: tuple = field(default=())  # ((path, edits), ...) for multi-file wrong fixes

    def __post_init__(self):
        if self.category not in CATEGORIES:
            raise ValueError(f"unknown category {self.category}")

    def touched(self):
        return {self.path, *(p for p, _ in self.extra)}

    def apply(self, files):
        out = dict(files)
        for path, edits in ((self.path, self.edits), *self.extra):
            if path not in out and not all(isinstance(e, AppendText) and e.create for e in edits):
                raise MutationError(f"{self.name}: missing {path}")
            before = out.get(path, "")
            text = before
            for edit in edits:
                text = edit(text)
            if text == before:
                raise MutationError(f"{self.name}: no-op on {path}")
            out[path] = text
        return out


# Typed constructors for the recurring Omarchy mechanisms. They only build edits;
# families supply the exact anchors from their own fixtures.
def unquote(path, quoted, *, name, symptom="", group="", min_tier=1, bare=None):
    """"$x" -> $x (or a supplied bare form): word splitting / globbing returns."""
    if not (quoted.count('"') >= 2):
        raise ValueError("unquote needs a quoted anchor")
    return Mutator(name, "shell_quoting", path, (Replace(quoted, bare or quoted.replace('"', "")),),
                   symptom, group, min_tier)


def drop_status_guard(path, line_with_guard, guard=" || true", *, name, symptom="", group="", min_tier=1):
    """Remove `|| true` (or similar) so set -e / pipefail aborts the script."""
    if guard not in line_with_guard:
        raise ValueError("guard not in anchor")
    return Mutator(name, "errexit_pipefail", path, (Replace(line_with_guard, line_with_guard.replace(guard, "")),),
                   symptom, group, min_tier)


def drop_idempotency_guard(path, guarded, unguarded, *, name, symptom="", group="", min_tier=1):
    """`grep -qxF ... || printf >>` -> unconditional append."""
    return Mutator(name, "nonidempotent_append", path, (Replace(guarded, unguarded),), symptom, group, min_tier)


def append_to_truncate(path, appending, *, name, symptom="", group="", min_tier=1):
    """`>> file` -> `> file`: the first run clobbers what was already there."""
    if ">>" not in appending:
        raise ValueError("anchor has no >>")
    return Mutator(name, "nonidempotent_append", path, (Replace(appending, appending.replace(">>", ">", 1)),),
                   symptom, group, min_tier)


def widen_guard(path, old, new, *, name, symptom="", group="", min_tier=1):
    """Over-broad, over-narrow or inverted hardware / allowlist predicate."""
    return Mutator(name, "guard_scope", path, (Replace(old, new),), symptom, group, min_tier)


def drop_guard_line(path, pattern, *, name, symptom="", group="", min_tier=1, category="guard_scope"):
    return Mutator(name, category, path, (DropLine(pattern),), symptom, group, min_tier)


def systemd_drop_key(path, key, *, name, symptom="", group="", min_tier=1):
    """Remove `Key=` (e.g. Environment=, ConditionEnvironment=) from a unit."""
    return Mutator(name, "user_manager_env", path, (DropLine(rf"^{re.escape(key)}="),), symptom, group, min_tier)


def ini_move_key(path, key, to_section, *, name, symptom="", group="", min_tier=1):
    """Move a `key=` line into a different `[Section]` (systemd units, mako, etc.)."""
    return Mutator(name, "config_section", path,
                   (MoveLine(rf"^{re.escape(key)}\s*=", rf"^\[{re.escape(to_section)}\]\s*$", after=True),),
                   symptom, group, min_tier)


def toml_drop_key(path, key, *, name, symptom="", group="", min_tier=1):
    """Remove a fallback key (e.g. `selection_foreground`) from colors.toml."""
    return Mutator(name, "toml_comment_fallback", path, (DropLine(rf"^\s*{re.escape(key)}\s*="),),
                   symptom, group, min_tier)


def toml_inline_comment(path, key, comment, *, name, symptom="", group="", min_tier=1):
    """Annotate `key = "value"` with a trailing `# comment` (a data-side trigger for naive parsers)."""

    class _Annotate:
        def __call__(self, text):
            value = r"""(?:"[^"\n]*"|'[^'\n]*'|[^\s#]+)"""
            pattern = re.compile(rf"^([ \t]*{re.escape(key)}[ \t]*=[ \t]*{value})[ \t]*$", re.M)
            if len(pattern.findall(text)) != 1:
                raise MutationError(f"toml key matched !=1: {key}")
            return pattern.sub(lambda m: f"{m.group(1)}  # {comment}", text)

    return Mutator(name, "toml_comment_fallback", path, (_Annotate(),), symptom, group, min_tier)


def file_kind(path, old, new, *, name, symptom="", group="", min_tier=1):
    """Conflate missing / directory / unreadable (e.g. -e -> -f, die -> exit 0)."""
    return Mutator(name, "file_kind_errors", path, (Replace(old, new),), symptom, group, min_tier)


def hoist_line(path, pattern, anchor, *, name, symptom="", group="", min_tier=1, category="env_scope_leak"):
    """Hoist a per-iteration declaration above its loop (state leaks across iterations),
    or reorder an export / import pair."""
    return Mutator(name, category, path, (MoveLine(pattern, anchor),), symptom, group, min_tier)


def edit(path, old, new, *, name, category, symptom="", group="", min_tier=1, extra=()):
    return Mutator(name, category, path, (Replace(old, new),), symptom, group, min_tier, extra)


# --------------------------------------------------------------------------- composition
def compose(files, mutators):
    """Apply faults in order. Every step must match exactly and change the text."""
    out = dict(files)
    for m in mutators:
        out = m.apply(out)
    return out


def _compatible(picked):
    groups = [m.group for m in picked if m.group]
    return len(groups) == len(set(groups)) and len({m.name for m in picked}) == len(picked)


def chain(rng, catalog, tier, files=None):
    """Draw a tier-scaled chain of compatible faults. Deterministic given `rng`.

    T3+/multi-file catalogs prefer chains that span at least two files, so the
    agent has to localise more than one defect. When `files` is given the chain
    is test-applied, so an incompatible pair can never reach a guest."""
    eligible = [m for m in catalog if m.category != "wrong_fix" and m.min_tier <= tier]
    if not eligible:
        raise ValueError("empty catalog")
    want = min(rng.choice(FAULTS_PER_TIER[tier]), len(eligible))
    spread = tier >= 3 and len({m.path for m in eligible}) >= 2
    for _ in range(400):
        picked = rng.sample(eligible, want)
        if not _compatible(picked) or (spread and want > 1 and len({m.path for m in picked}) < 2):
            continue
        if files is not None:
            try:
                compose(files, picked)
            except MutationError:
                continue
        return tuple(picked)
    raise ValueError("no compatible chain")


def changed_paths(before, after):
    return sorted(p for p in before.keys() | after.keys() if before.get(p) != after.get(p))


# --------------------------------------------------------------------------- distractors
_WORDS = ("amber", "basalt", "cedar", "dune", "ember", "fjord", "garnet", "harbor", "indigo", "juniper",
          "kelp", "lumen", "mesa", "nimbus", "opal", "pine", "quartz", "rowan", "slate", "tundra")


def _word(rng):
    return rng.choice(_WORDS)


def _d_readme_extra(rng, names):
    return "notes/HISTORY.md", (
        "# History\n\n"
        f"- Moved the {_word(rng)} keybinding to SUPER+{rng.choice('BDGJKLMPQ')}.\n"
        f"- Renamed the {_word(rng)} profile; old name kept as an alias.\n"
        "- Cleaned up stale comments in the helpers.\n"
    )


def _d_bindings(rng, names):
    key = rng.choice("BDGJKLMPQ")
    return "hypr/bindings.conf", (
        "# Local overrides, loaded after the Omarchy defaults\n"
        f"bindd = SUPER SHIFT, {key}, {_word(rng).title()}, exec, omarchy-launch-or-focus {_word(rng)}\n"
        f"bindd = SUPER ALT, {rng.choice('RTUVWXYZ')}, Toggle bar, exec, pkill -SIGUSR1 waybar\n"
    )


def _d_mako(rng, names):
    return "mako/config", (
        f"anchor={rng.choice(['top-right', 'top-center', 'bottom-right'])}\n"
        f"default-timeout={rng.choice([3, 5, 8])}000\n"
        "\n[mode=do-not-disturb]\ninvisible=1\n"
    )


def _d_colors(rng, names):
    def hexc():
        # A letter in the middle keeps digit runs short, so no decoy can spell a seed.
        return "#" + f"{rng.randrange(256):02x}" + rng.choice("abcdef") + f"{rng.randrange(4096):03x}"

    return "theme/colors.toml", (
        f'accent = "{hexc()}"\nforeground = "{hexc()}"  # {_word(rng)}\nbackground = "{hexc()}"\n'
    )


def _d_log(rng, names):
    lines = [f"[{rng.choice(['info', 'info', 'debug'])}] {_word(rng)}: {msg}" for msg in rng.sample([
        "loaded profile", "refreshed icon cache", "skipped optional plugin", "theme unchanged",
        "font cache up to date", "no pending migrations", "keyboard layout restored",
    ], 4)]
    return f"logs/{_word(rng)}.log", "\n".join(lines) + "\n"


def _d_cursor(rng, names):
    size = rng.choice([24, 28, 32, 36])
    return "extras/cursor-size.sh", (
        "#!/bin/bash\n# Personal preference: bigger cursor on the external display\n"
        f"hyprctl setcursor Bibata-Modern-Classic {size}\n"
    )


def _d_waybar(rng, names):
    return "waybar/style.css", (
        f"#clock {{ margin: 0 {rng.choice([4, 6, 8])}px; }}\n"
        f"#tray {{ padding: 0 {rng.choice([2, 4])}px; }}\n"
    )


def _d_editorconfig(rng, names):
    return ".editorconfig", (
        "root = true\n\n[*]\nindent_style = space\n"
        f"indent_size = {rng.choice([2, 4])}\ninsert_final_newline = true\n"
    )


DISTRACTORS = (_d_readme_extra, _d_bindings, _d_mako, _d_colors, _d_log, _d_cursor, _d_waybar, _d_editorconfig)
DISTRACTORS_PER_TIER = {1: (0, 1), 2: (1, 2), 3: (2, 3), 4: (3, 4)}


def distractors(rng, tier, names=None, taken=()):
    """Decoy files drawn independently of episode health (never from the reference)."""
    n = rng.choice(DISTRACTORS_PER_TIER[tier])
    out = {}
    for make in rng.sample(DISTRACTORS, len(DISTRACTORS)):
        if len(out) >= n:
            break
        path, text = make(rng, names or {})
        if path not in taken and path not in out:
            out[path] = text
    return out


# --------------------------------------------------------------------------- self-test
_UNIT = """[Unit]
Description=Index content
ConditionEnvironment=XDG_SESSION_CLASS=user

[Service]
Environment=LANG=C.UTF-8
ExecStart=%h/.local/bin/indexer

[Install]
WantedBy=graphical-session.target
"""
_TOML = 'foreground = "#d8dee9"\nselection_foreground = "#2e3440"\nbackground = "#2e3440"\n'
_SH = """set -euo pipefail
lang=$(grep -s '^LANG=' "$conf" | cut -d= -f2- || true)
grep -qxF "$line" "$out" || printf '%s\\n' "$line" >> "$out"
[[ -d $f ]] && exit 1
"""


def selftest():
    """Host-side smoke test for every constructor. Returns the number of checks run."""
    import random

    files = {"u.service": _UNIT, "c.toml": _TOML, "s.sh": _SH}
    muts = [
        unquote("s.sh", '"$conf"', name="q"),
        drop_status_guard("s.sh", "cut -d= -f2- || true)", name="p"),
        drop_idempotency_guard("s.sh", 'grep -qxF "$line" "$out" || printf', "printf", name="i", group="g"),
        append_to_truncate("s.sh", '>> "$out"', name="a"),
        file_kind("s.sh", "[[ -d $f ]]", "[[ -f $f ]]", name="k"),
        systemd_drop_key("u.service", "ConditionEnvironment", name="c"),
        ini_move_key("u.service", "Environment", "Install", name="m"),
        toml_drop_key("c.toml", "selection_foreground", name="t"),
        toml_inline_comment("c.toml", "background", "base", name="n"),
        widen_guard("s.sh", "-d $f", "-e $f", name="w", group="g2"),
        hoist_line("s.sh", r"^lang=", r"^set -euo", name="h"),
    ]
    checks = 0
    for m in muts:
        out = m.apply(files)
        assert changed_paths(files, out) == [m.path], m.name
        checks += 1
    moved = muts[6].apply(files)["u.service"]
    assert moved.index("Environment=LANG") > moved.index("[Install]")
    assert "  # base" in muts[8].apply(files)["c.toml"]
    try:
        Mutator("bad", "guard_scope", "s.sh", (Replace("nope", "x"),)).apply(files)
        raise AssertionError("anchor miss must raise")
    except MutationError:
        checks += 1
    for tier in (1, 2, 3, 4):
        a = chain(random.Random(f"t{tier}"), muts, tier, files)
        b = chain(random.Random(f"t{tier}"), muts, tier, files)
        assert a == b and len(a) in FAULTS_PER_TIER[tier] and _compatible(a)
        compose(files, a)
        checks += 1
    d1 = distractors(random.Random("x"), 4)
    assert d1 == distractors(random.Random("x"), 4) and 3 <= len(d1) <= 4
    return checks + 1


if __name__ == "__main__":
    print("mutator selftest checks:", selftest())
