"""Observe ga in the caller's shell, including argv and failed checkouts."""

from envs.plugins_apps.browser_memory_policy import ReplayFamily

_HARNESS = r"""root=$PWD
: > "$root/trace"
record() { jq -cn --args '$ARGS.positional' -- "$@" >> "$root/trace"; }
git() {
  record git "$@"
  [[ $FAIL_ADD != 1 ]] || return 23
  mkdir -- "$5"
}
mise() { record mise "$@"; }
source topic.sh
cd -- "$REPO" || exit 2
ga "$@"
status=$?
record cwd "$(pwd -P)"
exit "$status"
"""


class WorktreeEntryContract(ReplayFamily):
    env_family = "worktree_entry_contract"
    target = "topic.sh"
    description = "Check that opening a topic from a spaced directory leaves my shell in the new checkout."
    contract = (
        "Keep ga as a sourced Bash function. With no nonempty branch print Usage: ga [branch name] "
        "and return 1. Run git worktree add -b BRANCH ../BASE--SLUG, keeping the branch unchanged. "
        "BASE is the current directory basename. Replace every slash with a hyphen in SLUG. "
        "On failure return 1 in the original directory without trusting. On success run mise trust "
        "on that same relative path then enter it and return 0. No extra output. Use the doubles in "
        "replay.sh with REPO set to a sample directory and FAIL_ADD=1 for failure."
    )

    def fixtures(self, rand, tag, dev):
        base = ("Topic tree " if dev else "Code ") + tag
        return {"replay.sh": _HARNESS, base + "/notes": "feature/a/b\n" if dev else "topic/demo\n"}

    def implementation(self, dev):
        base = '$(basename -- "$PWD")' if dev else "${PWD##*/}"
        slug = """$(tr '/' '-' <<< "$branch")""" if dev else r"${branch//\//-}"
        return r"""ga() {
  [[ -n ${1:-} ]] || { echo "Usage: ga [branch name]"; return 1; }
  local branch="$1" base="BASE"
  local slug="SLUG"
  local path="../$base--$slug"
  git worktree add -b "$branch" "$path" || return 1
  mise trust "$path"
  cd "$path" || return 1
}
""".replace("BASE", base).replace("SLUG", slug)

    def faults(self, dev):
        first = ("tr '/' '-'", "sed 's|/|-|'") if dev else (r"branch//\/", r"branch/\/")
        return [
            ('-b "$branch"', '-b "$slug"'),
            first,
            ('"$path"', "$path"),
            (" $path || return 1\n  mise", " $path\n  mise"),
        ]

    partial = ('cd "$path"', '(cd "$path")')
    negatives = {
        "trust_on_failure": (
            '"$path" || return 1\n  mise',
            '"$path" || { mise trust "$path"; return 1; }\n  mise',
        ),
        "cd_on_failure": ('"$path" || return 1\n  mise', '"$path" || { cd "$path"; return 1; }\n  mise'),
        "first_slash": ("local path=", """slug=$(sed 's|/|-|' <<< "$branch")\n  local path="""),
    }

    cases = r"""
trace = project/"trace"
for i, (args, fail) in enumerate([([], False), ([""], False), (["topic"], False),
                                  (["feature/a/b"], False), (["feature/a/b"], True),
                                  (["dev/"+params["tag"]+"/patch"], False)]):
    repo = work/f"Sample Repo {i}"
    repo.mkdir()
    branch = args[0] if args else ""
    cwd, expected, outputs = repo, [], [trace]
    if branch:
        rel = "../"+repo.name+"--"+branch.replace("/", "-")
        dest = (repo/rel).resolve()
        expected.append(["git", "worktree", "add", "-b", branch, rel])
        if fail:
            dest.mkdir()  # an existing sibling makes an erroneous cd observable
        else:
            expected.append(["mise", "trust", rel])
            cwd = dest
            outputs.append(dest)
    expected.append(["cwd", str(cwd)])
    run("bash", "replay.sh", *args, status=int(fail or not branch), outputs=outputs,
        stdout=b"" if branch else b"Usage: ga [branch name]\n",
        extra={"REPO": str(repo), "FAIL_ADD": str(int(fail))})
    assert [json.loads(row) for row in trace.read_text().splitlines()] == expected
    assert cwd.is_dir() and not cwd.is_symlink() and not list(cwd.iterdir())
"""
