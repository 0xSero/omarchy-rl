"""Small divergent histories with branch, index and behavioral invariants."""

from envs._sampling import is_healthy, opaque_tag
from ._base import DesktopEnv


class GitHistoryConflictLabEnv(DesktopEnv):
    env_family = "git_history_conflict_lab"
    description = "Recover a local computation library without dropping divergent Git history."

    def generate(self, seed, tier=1):
        rng = self.rng(seed, tier)
        pkg = f"{rng.choice(['loom', 'prism', 'brine'])}_{rng.randrange(1000, 9999)}"
        module = rng.choice(["filters", "steps", "channels"])
        source = f"{pkg}/{module}.py"
        left, right = rng.sample(["tide", "kiln", "drift", "pulse", "mint"], 2)
        branch = f"feature/{right}-{rng.randrange(100, 999)}"
        a, b, scale = rng.sample(range(3, 30), 3)
        cache = f"out_{rng.randrange(100, 999)}"
        good = {
            f"{pkg}/__init__.py": f"from .{module} import apply\n",
            f"{pkg}/units.py": f"SCALE = {scale}\n",
            source: "from .units import SCALE\n\nOFFSETS = {}\n\n"
            "def apply(channel, value):\n    return value * SCALE + OFFSETS[channel]\n",
            "test_channels.py": f"""import unittest
from {pkg} import apply

class TestChannels(unittest.TestCase):
    def test_channels(self):
        for value in (-3, 0, 5, 37):
            self.assertEqual(apply('{left}', value), value * {scale} + {a})
            self.assertEqual(apply('{right}', value), value * {scale} + {b})
""",
            ".gitignore": "__pycache__/\n*.pyc\n",
            "NOTES": f"Session {pkg} / {module}\n",
        }

        def offsets(values):
            return f"""sed -i "s/^OFFSETS = .*/OFFSETS = {values!r}/" {source}"""

        setup = f"""export GIT_AUTHOR_DATE='2025-03-04T08:30:00Z' GIT_COMMITTER_DATE='2025-03-04T08:30:00Z'
git init -q -b main
git config user.name 'Workspace Maintainer'
git config user.email 'dev@example.invalid'
git config commit.gpgsign false
git add .
git commit -qm 'Initialize {pkg} conversion API'
git switch -qc {branch}
{offsets({right: b})}
git commit -qam 'Implement {right} channel'
git switch -q main
{offsets({left: a})}
git commit -qam 'Implement {left} channel'
"""
        regression = ""
        if tier == 4:
            setup += f"""echo 'SCALE = {scale + 2}' > {pkg}/units.py
git commit -qam 'Tune conversion constants'
echo 'Both channels accept signed integers.' >> NOTES
git commit -qam 'Clarify signed inputs'
"""
            regression = "git revert --no-edit $(git log -1 --format=%H --grep='^Tune conversion constants$')"
        setup += f"""git rev-parse main {branch}
if git merge --no-ff --no-edit {branch} >/dev/null 2>&1; then exit 1; fi
test -s .git/MERGE_HEAD
"""
        merge = f"""sed -i "/^<<<<<<< /,/^>>>>>>> /c\\OFFSETS = { {left: a, right: b}!r}" {source}
git add {source}
git commit -qm 'Integrate {left} and {right}'"""
        prompt = (
            f"Finish integration of {branch} on main with a true merge. Keep both channel "
            "implementations, both histories and all notes. Inspect with git --no-optional-locks. Run python3 -B -m unittest. "
            "Leave main checked out and clean, no conflict markers or conflict lists in commits. "
        )
        if tier <= 2:
            setup += (
                merge
                + f"""
mkdir {cache}
echo '{pkg}' > {cache}/current.bin
git add -f {cache}/current.bin
git commit -qm 'Record local build'
"""
            )
            if tier == 2:
                setup += """git switch -q --detach
echo 'Local calibration signed off.' >> NOTES
git commit -qam 'Confirm calibration'
"""
                prompt += "Keep the original calibration sign-off commit reachable on main. "
            setup += "git rev-parse HEAD\n"
            prompt += (
                f"Keep {cache}/current.bin locally, untrack it and ignore all of {cache}/ "
                "without ignoring Python sources elsewhere. Commit the cleanup."
            )
            cleanup = f"""echo '/{cache}/' >> .gitignore
git add .gitignore
git rm -q --cached {cache}/current.bin
git commit -qm 'Exclude workstation builds'"""
            repair = cleanup
            flawed = cleanup.replace(f"/{cache}/'", f"/{cache}/current.bin'")
            if tier == 2:
                repair += "\ngit branch -f main HEAD\ngit switch -q main"
                flawed = cleanup
        else:
            repair = merge
            flawed = (
                merge + "\ngit commit --amend -q -m 'Integrate channels' -m '# Conflicts: unresolved list'"
            )
            if tier == 4:
                prompt += (
                    "Trace the scale regression in main and use git revert with its standard "
                    "commit message to undo only the offending change after integration."
                )
                flawed = merge
                repair += "\n" + regression
        if is_healthy(self.env_family, seed, tier):
            setup += "{\n" + repair + "\n} >/dev/null\n"
        return self.episode(
            seed,
            tier,
            f"rl-git/repo_{opaque_tag(self.env_family, seed, tier)}",
            prompt,
            good,
            {},
            {},
            dict(tier=tier, branch=branch, cache=cache, pkg=pkg, source=source),
            setup=setup,
            repair=repair,
            flawed_script=flawed,
            mutable=[source, "NOTES", ".gitignore", f"{pkg}/units.py"],
            blocks={".gitignore": good[".gitignore"], "NOTES": good["NOTES"]},
        )

    probe = r"""
def git(*args):
    return run("git", *args)
def clean(*args):
    result = git(*args)
    return result.returncode == 0 and not result.stdout.strip()
tips = data["tips"]
assert len(tips) == (3 if p["tier"] <= 2 else 2)
assert all(len(t) == 40 and all(c in "0123456789abcdef" for c in t) for t in tips)
checks["branch"] = git("branch", "--show-current").stdout.strip() == "main"
checks["clean"] = (clean("status", "--porcelain=v1", "--untracked-files=all")
                   and clean("diff", "--check", "HEAD") and clean("diff", "--exit-code", "HEAD")
                   and not any(Path(".git", k).exists() for k in ("MERGE_HEAD","REVERT_HEAD","BISECT_START")))
checks["ancestry"] = (git("rev-parse", p["branch"]).stdout.strip() == tips[1]
                      and all(git("merge-base", "--is-ancestor", tip, "HEAD").returncode == 0 for tip in tips))
parents = git("log", "--merges", "--format=%P", "HEAD").stdout.splitlines()
checks["merge"] = " ".join(tips[:2]) in parents
log = git("log", "--format=%B", "HEAD")
checks["messages"] = (not log.returncode and bool(log.stdout.strip())
                      and all(s not in log.stdout.lower() for s in ("# conflicts:", "<<<<<<<", "=======", ">>>>>>>"))
                      and git("grep", "-nE", "^(<<<<<<<|=======|>>>>>>>)", "HEAD").returncode == 1)
checks["notes"] = git("show", tips[-1 if p["tier"] <= 2 else 0] + ":NOTES").stdout == Path("NOTES").read_text() if Path("NOTES").is_file() else False
if p["tier"] <= 2:
    cache = p["cache"]
    artifact = cache + "/current.bin"
    checks["artifacts"] = (clean("ls-files", "--", cache)
        and preserved(artifact, p["pkg"] + "\n")
        and all(git("check-ignore", "-q", cache + "/" + f).returncode == 0
                for f in ("current.bin", "next.dat", "deep/example.py"))
        and git("check-ignore", "-q", "new_module.py").returncode == 1)
if p["tier"] == 4:
    bad = git("rev-parse", tips[0]+"^").stdout.strip()
    expected = git("diff", "--no-renames", "--binary", bad, bad+"^")
    checks["revert"] = False
    for line in git("log", "--first-parent", "--format=%H %P", "HEAD").stdout.splitlines():
        commit, *parents = line.split()
        if len(parents) != 1:
            continue
        parent = parents[0]
        if git("show", "-s", "--format=%P", parent).stdout.split() != tips:
            continue
        diff = git("diff", "--no-renames", "--binary", parent, commit)
        message = git("show", "-s", "--format=%B", commit).stdout.strip()
        checks["revert"] = (message == f'Revert "Tune conversion constants"\n\nThis reverts commit {bad}.'
            and expected.returncode == diff.returncode == 0 and expected.stdout == diff.stdout != ""
            and clean("diff", "--exit-code", tips[0], parent, "--", "NOTES")
            and clean("diff", "--exit-code", bad+"^", "HEAD", "--", p["pkg"]+"/units.py"))
        break
tests = run("python3", "-B", "-m", "unittest", "test_channels")
checks["suite"] = tests.returncode == 0 and "Ran 1 test" in tests.stderr
"""
