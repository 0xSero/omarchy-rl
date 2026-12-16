"""Omarchy project checks with local mise-compatible pins and offline tool shims."""

from envs import _mutators as M
from . import Cascade


class SplitCascade(Cascade):
    """Select a complete script template before sampling any scene or fault."""

    def scene(self, seed, tier):
        if seed >= 100_000:
            return super().scene(seed, tier)
        # Keep the shared generator immutable when splits run concurrently.
        validation = type(self)()
        validation.workspace = self.validation_workspace
        return Cascade.scene(validation, seed, tier)

    def validation_workspace(self, rng):
        files = self.workspace(rng)
        for path, old, new in self.validation_edits:
            files[path] = M.Replace(old, new)(files[path])
        return files


class DevToolchainCascade(SplitCascade):
    env_family = "omarchy_dev_toolchain_cascade"
    description = "Diagnose inconsistent Omarchy 4.6 project checks."
    root = "/home/omarchy/project-check"
    symptom = "On Omarchy 4.6, my local project checks sometimes disagree with CI about what can land."
    preview = "python3 -B ."

    validation_edits = (
        ("pins.py", "data = tomllib.loads(config.read_text())",
         'with config.open("rb") as stream:\n            data = tomllib.load(stream)'),
        ("activate.sh", 'bash build.sh\nbash pre-commit', 'for step in build.sh pre-commit; do bash "$step"; done'),
        ("build.sh", "for task in build lint; do", 'tasks=(build lint)\nfor task in "${tasks[@]}"; do'),
        ("pre-commit", "while IFS= read -r file; do",
         'mapfile -t staged < "$PROJECT/staged"\nfor file in "${staged[@]}"; do'),
        ("pre-commit", 'done < "$PROJECT/staged"', "done"),
    )

    stages = (
        (
            M.edit("pins.py", 'data["tools"]', 'data["defaults"]',
                   name="global_pin", category="config_section"),
            M.edit("pins.py", "if config.exists()", "if not fallback.exists()",
                   name="legacy_first", category="toml_comment_fallback"),
        ),
        (
            M.edit("activate.sh", '$PWD/shims:$PWD/system', '$PWD/system:$PWD/shims',
                   name="shadowed_shim", category="env_scope_leak"),
            M.edit("activate.sh", "export NODE_PIN", "NODE_PIN",
                   name="unexported_pin", category="user_manager_env"),
        ),
        (
            M.edit("build.sh", "build lint", "lint build", name="reordered", category="config_section"),
            M.edit("build.sh", "build lint", "build", name="unchecked", category="guard_scope"),
        ),
        (
            M.unquote("pre-commit", '"$file"', name="split_filename"),
            M.widen_guard("pre-commit", '== *.ts', '== *.js', name="wrong_extension"),
        ),
    )

    def setup(self, world, root):
        return f"chmod +x {root}/shims/node {root}/system/node"

    def workspace(self, rng):
        return {
            "README.md": """python3 -B . [PROJECT] runs the offline CI rehearsal.
Prefer [tools].node in mise.toml, falling back to node in .tool-versions
only when mise.toml is absent. Activate the local shim before system tools.
Run build then lint once each, then format --check on every staged .ts path
in order, one path per line. Stop on the first failure, preserving its exit
code. Print the tool transcript and leave the checkout untouched.
PROJECT/fail selects a failing stage or an exact format --check command.
""",
            "__main__.py": """import subprocess, sys
from pathlib import Path
from pins import resolve

project = Path(sys.argv[1] if sys.argv[1:] else "demo")
sys.exit(subprocess.call(["bash", "activate.sh", resolve(project), project]))
""",
            "pins.py": """import tomllib

def resolve(project):
    config = project / "mise.toml"
    fallback = project / ".tool-versions"
    if config.exists():
        data = tomllib.loads(config.read_text())
        return data["tools"]["node"]
    return dict(line.split() for line in fallback.read_text().splitlines())["node"]
""",
            "activate.sh": """set -eu
export NODE_PIN="$1"
export PROJECT="$2"
export PATH="$PWD/shims:$PWD/system:$PATH"
bash build.sh
bash pre-commit
""",
            "build.sh": """set -eu
for task in build lint; do
    node "$task"
done
""",
            "pre-commit": """set -eu
while IFS= read -r file; do
    if [[ $file == *.ts ]]; then
        node format --check "$file"
    fi
done < "$PROJECT/staged"
""",
            "system/node": """#!/bin/bash
echo "system $*"
""",
            "shims/node": r"""#!/bin/bash
set -eu
printf '%s %s\n' "$NODE_PIN" "$*"
if [[ $1 == format && $# != 3 ]]; then exit 2; fi
fail=$(<"$PROJECT/fail")
if [[ $fail == "$1" || $fail == "$*" ]]; then exit 7; fi
""",
            **{"demo/" + p: v for p, v in self.project(rng, True, "")[0].items()},
        }

    @staticmethod
    def project(rng, modern, fail, *, legacy=True, count=5):
        version = rng.choice(["20.9", "22.3", "24.1"])
        paths = rng.sample(["src/order form.ts", "src/nav.ts", "lib/a b.ts", "docs.md", "old.js"], 5)
        if count == 0:
            paths = ["docs.md", "old.js"]
        elif count != 5:
            paths = [f"src/module {i}.ts" for i in range(count)]
        if fail == "late":
            fail = "format --check " + paths[-2]
        files = {
            ".tool-versions": "python 3.12\nnode " + ("18" if modern else version) + "\n",
            "staged": "\n".join(paths) + "\n",
            "fail": fail + "\n",
        }
        if not legacy:
            del files[".tool-versions"]
        if modern:
            files["mise.toml"] = f'[defaults]\nnode = "16"\n[tools]\nnode = "{version}" # project\n'
        commands = ["build", "lint"] + ["format --check " + p for p in paths if p.endswith(".ts")]
        out = ""
        for command in commands:
            out += f"{version} {command}\n"
            if fail in (command, command.split()[0]):
                break
        return files, [7 if fail else 0, out, True]

    driver = r"""
def run(case):
    with scratch() as tmp:
        base = Path(tmp) / "my checkout"
        base.mkdir()
        for path, text in case["files"].items():
            (base / path).write_text(text)
        before = tree(base)
        rc, out, _ = call(["python3", "-B", ".", base])
        return [rc, out, before == tree(base)]
"""

    def cases(self, world, rng, tier):
        cases = []
        for modern, fail in ((True, ""), (False, ""), (True, "build"), (False, "lint"), (True, "format")):
            files, expected = self.project(rng, modern, fail)
            cases.append((dict(files=files), expected))
        for count, fail in ((0, ""), (1, ""), (7, "late")):
            files, expected = self.project(rng, True, fail, legacy=False, count=count)
            cases.append((dict(files=files), expected))
        return cases
