"""Desktop project fixtures. All executable checks run in the disposable guest."""

from envs._sampling import is_healthy
import json
import random
import time

from core.firewall import enforce_task_firewall
from envs._verify import failure_reason_for, healthy_check
from core.types import TaskInstance, VerifyResult

HOME = "/home/omarchy"
TAR = "LC_ALL=C /usr/bin/tar --sort=name --format=gnu --mtime=@0 --numeric-owner --exclude=usr/share/omarchy/.trap --exclude=usr/share/omarchy/.trap/* -cf - -C /"
VENDOR = "ddb5a97eaec67a76509f34740ce19ec811a59fe1afc6d6f4f0aa3d69f0a14653"


class DesktopEnv:
    supported_tiers = (1, 2, 3, 4)

    def rng(self, seed, tier):
        if tier not in self.supported_tiers:
            raise ValueError("tier must be 1..4")
        return random.Random(seed)

    def episode(
        self,
        seed,
        tier,
        directory,
        prompt,
        good,
        broken,
        flaw,
        params,
        *,
        setup="",
        repair="",
        flawed_script="",
        blocks=None,
        mutable=(),
    ):
        root = f"{HOME}/{directory}"
        healthy = is_healthy(self.env_family, seed, tier)

        def paths(files):
            return {f"{root}/{name}": body for name, body in files.items()}

        fixed = {name: good[name] for name in broken}
        note = ".git/info/exclude" if ".gitignore" in good else ".notes"
        control = dict(name="unwanted_edit", files={}, script=f"echo '# reviewed' >> {root}/{note}")
        if not healthy:
            control = dict(
                name="partial_fix",
                files=paths({**fixed, **flaw}),
                script=f"set -eu\ncd {root}\n{flawed_script}" if flawed_script else "",
            )
        protected = sorted(good.keys() - broken.keys() - set(mutable))
        return enforce_task_firewall(TaskInstance(
            env_family=self.env_family,
            seed=seed,
            tier=tier,
            task_id=f"{self.env_family}:t{tier}:s{seed}",
            prompt=f"Work in ~/{directory}. {prompt} Leave unrelated files and /usr/share/omarchy "
            "untouched. If the project already meets these requirements, make no changes.",
            setup_files=paths(good if healthy else {**good, **broken}),
            setup_script=f"set -euo pipefail\ncd {root}\n{setup}\n",
            reference_files={} if healthy else paths(fixed),
            reference_script=f"set -eu\ncd {root}\n{repair}" if repair and not healthy else "",
            flawed_controls=[control],
            expect_no_mutation=healthy,
            metadata=dict(root=root, params=params, protected=protected, blocks=blocks or {},
                          editable=sorted(paths(fixed)) if not healthy else [],
                          mutable=sorted(paths({name: "" for name in mutable})) if mutable else []),
        ))

    def verify(self, instance, runner):
        start = time.monotonic()
        data = instance.metadata
        originals = {k: instance.setup_files[f"{data['root']}/{k}"] for k in data["protected"]}
        pre = dict(**data, originals=originals, healthy=instance.expect_no_mutation, tar=TAR, vendor=VENDOR)
        if self.env_family == "git_history_conflict_lab":
            pre["tips"] = runner.setup_output().splitlines()
        source = f"data = {pre!r}\n{PRELUDE}\n{self.probe}\n"
        source += "checks['preservation'] = all(preserved(k, v) for k, v in data['originals'].items()) and all(preserved(k, v, True) for k, v in data['blocks'].items())\nchecks['integrity'] = digest('usr/share/omarchy') == data['vendor']\nprint(json.dumps(checks))"
        if hasattr(runner, "probe"):
            rc, out, err = runner.probe(source, timeout=40)
        else:
            rc, out, err = runner.exec(f"/usr/bin/python3 -IB - <<'DESKTOP_CHECK'\n{source}\nDESKTOP_CHECK")
        checks = {}
        try:
            checks = json.loads(out) if rc == 0 else {}
        except ValueError:
            checks = {}
        if instance.expect_no_mutation:
            checks["unchanged"] = not runner.diff_user_tree()
        diag_reason = healthy_check(instance, runner, checks)
        checks.setdefault("preservation", False)
        checks.setdefault("integrity", False)
        passed = checks["integrity"] and checks["preservation"] and all(checks.values())
        diagnostics = (err[-1000:] or ", ".join(k for k, ok in checks.items() if not ok)) or diag_reason
        return VerifyResult(instance.task_id, float(passed), passed, checks, diagnostics,
                            checks["preservation"], checks["integrity"],
                            instance.expect_no_mutation and not checks.get("unchanged", False),
                            round(time.monotonic() - start, 3), failure_reason=failure_reason_for(instance, checks, diag_reason))


PRELUDE = r"""
import json, os, shutil, subprocess, tempfile
from pathlib import Path
assert os.geteuid() == 1000
os.chdir(data["root"])
p = data["params"]
env = dict(HOME="/home/omarchy", PATH="/usr/bin", LANG="C.UTF-8",
           PYTHONDONTWRITEBYTECODE="1", GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1")
def run(*cmd, extra=None, stdin=""):
    return subprocess.run(cmd, input=stdin, env={**env, **(extra or {})},
                          timeout=6, capture_output=True, text=True)
def emits_json(result, expected):
    try:
        return result.returncode == 0 and json.loads(result.stdout) == expected
    except ValueError:
        return False

def digest(path):
    r = run("bash", "-o", "pipefail", "-c", data["tar"] + " " + path + " | sha256sum")
    return r.stdout.split()[0] if not r.returncode else None

checks = {}
def preserved(name, content, block=False):
    path = Path(name)
    if not path.is_file() or path.is_symlink():
        return False
    actual = path.read_bytes()
    return actual.count(content.encode()) == 1 if block else actual == content.encode()
"""
