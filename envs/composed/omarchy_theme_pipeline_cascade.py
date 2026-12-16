"""Local Omarchy theme builder with an isolated, replace-on-success release tree."""

from envs import _mutators as M
from .omarchy_dev_toolchain_cascade import SplitCascade


class ThemePipelineCascade(SplitCascade):
    env_family = "omarchy_theme_pipeline_cascade"
    description = "Diagnose inconsistent Omarchy 4.6 theme switches."
    root = "/home/omarchy/theme-workbench"
    symptom = "After I switch themes on Omarchy 4.6, parts of my desktop sometimes keep the old look."
    preview = "python3 -B theme.py"

    validation_edits = (
        ("palette.py", 'return data["defaults"] | data["colors"]',
         'colors = data["defaults"].copy()\n    colors.update(data["colors"])\n    return colors'),
        ("compile_theme.py", 'return {path.stem: path.read_text().format_map(colors)\n'
         '            for path in Path("templates").glob("*.tpl")}',
         'outputs = {}\n    for path in Path("templates").glob("*.tpl"):\n'
         '        outputs[path.stem] = path.read_text().format_map(colors)\n    return outputs'),
        ("dispatch.py", 'subprocess.check_output(["bash", hook, name], text=True)',
         'subprocess.run(["bash", hook, name], check=True, text=True, stdout=subprocess.PIPE).stdout'),
        ("switch.py", "os.replace(pending, state / slot)", "pending.replace(state / slot)"),
    )

    stages = (
        (
            M.edit(
                "palette.py",
                'data["colors"]',
                'data["defaults"]',
                name="fallback_table",
                category="config_section",
            ),
            M.edit(
                "palette.py",
                'data["colors"]',
                'data["colors"] | data["defaults"]',
                name="override_order",
                category="toml_comment_fallback",
            ),
        ),
        (
            M.edit(
                "compile_theme.py",
                'glob("*.tpl")',
                'glob("*.css.tpl")',
                name="css_only",
                category="guard_scope",
            ),
            M.edit(
                "compile_theme.py",
                "path.stem",
                "path.name",
                name="output_suffix",
                category="file_kind_errors",
            ),
        ),
        (
            M.widen_guard("dispatch.py", "if hook.is_file()", "if hook.is_dir()", name="skip_hooks"),
            M.edit(
                "dispatch.py",
                "sorted(hooks.iterdir())",
                "sorted(hooks.iterdir(), reverse=True)",
                name="reverse_hooks",
                category="config_section",
            ),
        ),
        (
            M.edit("switch.py", '"current"', '"previous"', name="inactive_slot", category="config_section"),
            M.edit(
                "switch.py", '"releases/" + name', "name", name="dangling_link", category="file_kind_errors"
            ),
        ),
    )

    def workspace(self, rng):
        return {
            "README.md": """Run python3 -B theme.py to preview, or pass PALETTE STATE RELEASE to publish.
Use [colors] over [defaults]. Expand every templates/*.tpl with these values,
removing just .tpl. Run regular hooks in filename order with the release name.
Keep their stdout in reload.log. Only on success, atomically replace current
with a relative link to releases/RELEASE. Never modify previous releases.
""",
            "sample.toml": self.palette(rng),
            "templates/ghostty.tpl": "background = {background}\nforeground = {foreground}\n",
            "templates/waybar.css.tpl": "@define-color accent {accent};\n",
            "templates/walker.css.tpl": "#entry {{ background: @accent; }}\n@define-color accent {accent};\n",
            "hooks/10-bar": 'echo "waybar: $1"\n',
            "hooks/20-launcher": 'echo "walker: $1"\n',
            "palette.py": """import tomllib

def load(path):
    data = tomllib.loads(path.read_text())
    return data["defaults"] | data["colors"]
""",
            "compile_theme.py": """from pathlib import Path

def compile_templates(colors):
    return {path.stem: path.read_text().format_map(colors)
            for path in Path("templates").glob("*.tpl")}
""",
            "dispatch.py": """from pathlib import Path
import subprocess

def reload_log(name):
    hooks = Path("hooks")
    return "".join(subprocess.check_output(["bash", hook, name], text=True)
                   for hook in sorted(hooks.iterdir()) if hook.is_file())
""",
            "switch.py": """import os

def link(name):
    return "current", "releases/" + name

def publish(state, name):
    slot, target = link(name)
    pending = state / ".pending"
    pending.symlink_to(target)
    os.replace(pending, state / slot)
""",
            "theme.py": """import sys
from pathlib import Path
from palette import load
from compile_theme import compile_templates
from dispatch import reload_log
from switch import link, publish

preview = len(sys.argv) == 1
palette, base, name = ("sample.toml", ".", "preview") if preview else sys.argv[1:]
outputs = compile_templates(load(Path(palette)))
outputs["reload.log"] = reload_log(name)
if preview:
    for path, text in sorted(outputs.items()):
        print(path, text, sep="\\n", end="")
    print(*link(name), sep=" -> ")
else:
    state = Path(base)
    release = state / "releases" / name
    release.mkdir(parents=True)
    for path, text in outputs.items():
        (release / path).write_text(text)
    publish(state, name)
""",
        }

    @staticmethod
    def palette(rng):
        accent, bg, fg = rng.sample(["#adfbee", "#dadbee", "#fabbad", "#abcdef", "#deafbe"], 3)
        return (
            f'[defaults]\nforeground = "{fg}"\nbackground = "#aaaaaa"\naccent = "#bbbbbb"\n'
            f'[colors]\nbackground = "{bg}"\naccent = "{accent}"  # desktop highlight\n'
        )

    driver = r"""
import ctypes, shutil, struct

def changes(state, argv, cwd):
    libc = ctypes.CDLL(None)
    fd = libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
    assert fd >= 0
    events = []
    try:
        # MOVED_FROM, MOVED_TO, CREATE, DELETE. Only a single rename into current is valid.
        assert libc.inotify_add_watch(fd, bytes(state), 0x3c0) >= 0
        rc, _, _ = call(argv, cwd=cwd)
        while True:
            try:
                data = os.read(fd, 65536)
            except BlockingIOError:
                break
            while data:
                _, mask, _, size = struct.unpack_from("iIII", data)
                assert not mask & 0x4000  # queue overflow
                if data[16:16+size].rstrip(b"\0") == b"current":
                    events.append(mask)
                data = data[16+size:]
        return rc, events
    finally:
        os.close(fd)

def run(case):
    with scratch() as tmp:
        base = Path(tmp)
        project = shutil.copytree(ROOT, base / "project", symlinks=True)
        state = base / "theme state"
        old = state / "releases" / "old"
        old.mkdir(parents=True)
        (old / "keep").write_text("local")
        (state / "current").symlink_to("releases/old")
        palette = base / "palette.toml"
        # Deltas keep failure diagnostics within the shared verifier's 4K limit.
        results = []
        before = tree(state)
        for name, text in case["switches"]:
            palette.write_text(text)
            if name == "hook-error":
                (project / "hooks/30-final").write_text("touch attempted\nexit 9\n")
            rc, events = changes(state, ["python3", "-B", "theme.py", palette, state, name], project)
            after = tree(state)
            delta = {p: after.get(p) for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
            results.append([rc == 0, delta, events, (project / "attempted").exists()])
            before = after
        return results
"""

    def cases(self, world, rng, tier):
        import tomllib

        switches, expected = [], []
        for name in rng.sample(["Night Sky", "Soft Rain", "Warm Sand", "Cloud Cover"], 2):
            palette = self.palette(rng)
            switches.append([name, palette])
            data = tomllib.loads(palette)
            bg, fg, accent = (
                data["colors"]["background"],
                data["defaults"]["foreground"],
                data["colors"]["accent"],
            )
            release = "releases/" + name
            delta = {"current": ["link", release], release: ["dir", "0o755"]}
            outputs = {
                "ghostty": f"background = {bg}\nforeground = {fg}\n",
                "waybar.css": f"@define-color accent {accent};\n",
                "walker.css": "#entry { background: @accent; }\n" + f"@define-color accent {accent};\n",
                "reload.log": f"waybar: {name}\nwalker: {name}\n",
            }
            for path, content in outputs.items():
                delta[f"{release}/{path}"] = ["file", content, "0o644"]
            expected.append([True, delta, [0x80], False])
        switches.append(["invalid", "[colors"])
        expected.append([False, {}, [], False])
        switches.append(["hook-error", self.palette(rng)])
        expected.append([False, {}, [], True])
        return [(dict(switches=switches), expected)]
