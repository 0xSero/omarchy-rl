"""Re-host Omawrite's open-before-first-save regression in a shell editor helper."""

from envs import _mutators as M

from ._wave2 import SymptomRepair


class CliPathErrorTriage(SymptomRepair):
    env_family = "cli_path_error_triage"
    description = (
        "Keep the first-save path for missing notes and distinguish directory and permission errors."
    )
    origin = ("omacom/omawrite", 13)
    stems = ("note-launcher", "journal-cli", "editor-bridge")

    def world(self, rng, tier):
        main = rng.choice(("notes.sh", "edit.sh", "journal.sh"))
        lib = rng.choice(("lib/document.sh", "lib/open.sh", "lib/check.sh"))
        directory, denied = rng.sample(range(2, 9), 2)
        files = {
            main: f"""#!/bin/bash
set -eu
source "$(dirname "$0")/{lib}"
path=$2
check_path "$path"
case $1 in
  open) printf '%s\\n' "$path" ;;
  save) mkdir -p -- "$(dirname -- "$path")"
        cat > "$path" ;;
  *) exit 1 ;;
esac
""",
            lib: f"""check_path() {{
  local p=$1
  if [[ -d $p ]]; then
    echo "directory: $p" >&2
    exit {directory}
  elif [[ -L $p && ! -e $p ]] || [[ -e $p && ! -r $p ]]; then
    echo "unreadable: $p" >&2
    exit {denied}
  fi
}}
""",
            "README.md": f"Run bash {main} open PATH to select a document. Pass its output as PATH to save.\n",
        }
        return dict(files=files, editable={main, lib}, main=main, lib=lib, directory=directory, denied=denied)

    def catalog(self, w):
        main, lib = w["main"], w["lib"]
        return [
            M.file_kind(
                lib,
                "-e $p && ! -r",
                "! -r",
                name="reject_new",
                group="read",
                symptom="selecting a new note fails if it has never been saved",
            ),
            M.file_kind(
                lib,
                "! -r $p",
                "! -w $p",
                name="test_write",
                group="read",
                symptom="a write-only note opens as if it were blank",
            ),
            M.file_kind(
                lib,
                "-d $p",
                "-f $p",
                name="directory_swap",
                symptom="opening a folder looks like opening a document",
            ),
            M.file_kind(
                lib,
                "[[ -L $p && ! -e $p ]] || ",
                "",
                name="broken_link",
                min_tier=2,
                symptom="opening a dangling shortcut silently selects a new document",
            ),
            M.unquote(
                main,
                'check_path "$path"',
                bare="check_path $path",
                name="split_path",
                min_tier=2,
                symptom="a folder with spaces in its name gets accepted as a note",
            ),
            M.file_kind(
                main,
                "open) printf",
                'open) [[ -e $path ]] || touch -- "$path"\n        printf',
                name="early_create",
                symptom="opening a new note leaves an empty file even after cancelling",
            ),
            M.file_kind(
                main,
                'cat > "$path"',
                'cat >> "$path"',
                name="save_append",
                min_tier=2,
                symptom="saving an edited note leaves its old text at the top",
            ),
        ]

    def wrong_fixes(self, w):
        return [
            M.edit(
                w["main"],
                'check_path "$path"',
                'if [[ -r $path ]]; then check_path "$path"; fi',
                name="ignore_unreadable",
                category="wrong_fix",
            ),
            M.edit(
                w["main"],
                "open) printf",
                "open) [[ -e $path ]] || exit 0\n        printf",
                name="blank_path",
                category="wrong_fix",
            ),
        ]

    def contract(self, w):
        return (
            "open PATH prints the original path plus a newline, even for a missing note or parent, without "
            "writing anything. save PATH creates missing parents and replaces the note with stdin. Both "
            f"commands must reject directories (exit {w['directory']}, stderr 'directory: PATH') and "
            f"unreadable files or dangling links (exit {w['denied']}, stderr 'unreadable: PATH') without "
            "changes. Errors are one line with no stdout. Success exits zero with no other output."
        )

    def cases(self, w, rng, tier):
        cases = []
        for kind in ("missing", "nested", "file", "directory", "unreadable", "write_only", "link"):
            path = rng.choice(("daily log", "new note", "trip report")) + rng.choice((".txt", ".md"))
            if kind == "nested":
                path = "my notes/" + path
            payload = rng.choice(("draft\nnext", "revised\n", "résumé\n"))
            case = dict(kind=kind, path=path, payload=payload, old="original\n")
            if kind in ("directory", "unreadable", "write_only", "link"):
                reason = "directory" if kind == "directory" else "unreadable"
                error = [w["directory" if kind == "directory" else "denied"], "", f"{reason}: {path}\n"]
                want = [error, True, error, True]
            else:
                want = [[0, path + "\n", ""], True, [0, "", ""], True]
            cases.append((case, want))
        rng.shuffle(cases)
        return cases

    driver = r"""
def run(case):
    if os.geteuid() == 0:
        raise RuntimeError("permission tests require an unprivileged user")
    with scratch() as tmp:
        kind, path = case["kind"], case["path"]
        p = Path(tmp, path)
        if kind == "directory":
            p.mkdir()
        elif kind == "link":
            p.symlink_to("absent")
        elif kind in ("file", "unreadable", "write_only"):
            p.write_text(case["old"])
            if kind != "file":
                p.chmod(0o200 if kind == "write_only" else 0)
        cmd = ["/bin/bash", Path(ROOT, case["world"]["main"])]
        env = dict(PATH="/usr/bin:/bin", HOME=tmp)
        before = tree(tmp)
        opened = call(cmd + ["open", path], env, tmp)
        untouched = tree(tmp) == before
        selected = opened[1].removesuffix("\n") if opened[0] == 0 else path
        if selected != path:
            return [opened, untouched]
        saved = call(cmd + ["save", selected], env, tmp, case["payload"])
        after = tree(tmp)
        if kind in ("directory", "unreadable", "write_only", "link"):
            correct = after == before
        else:
            correct = p.is_file() and not p.is_symlink() and read(p) == case["payload"] and set(after) == (
                {path, "my notes"} if kind == "nested" else {path})
        return [opened, untouched, saved, correct]
"""
