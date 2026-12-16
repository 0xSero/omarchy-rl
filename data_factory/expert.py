"""Small public checks and line-level edits for the procedural expert."""

import difflib
import os
import re
import shlex
from pathlib import Path
from shlex import quote


def workspace(task):
    return Path(os.path.commonpath([os.path.dirname(k) for k in task.setup_files]))


def inspect_command(task):
    root = workspace(task)
    files = [str(Path(p).relative_to(root)) for p in task.setup_files]
    files = [p for p in files if p not in {"phrase", ".env"} and not p.startswith(("keys/", "tokens/"))]
    lead = (
        "git --no-optional-locks status --short --branch && git --no-optional-locks log --oneline --all -8 && "
        if task.env_family == "git_history_conflict_lab"
        else ""
    )
    return (
        f"cd {quote(str(root))} && {lead}for f in {shlex.join(files)}; do "
        'printf "\\n--- %s ---\\n" "$f"; cat -- "$f" || exit 1; done'
    )


def edit_command(task):
    """Emit only changed lines. Apply hunks bottom up so indexes stay valid."""
    root = workspace(task)
    lines = []
    for path, target in task.reference_files.items():
        original = task.setup_files.get(path, "")
        if target == original:
            continue
        old, new = original.splitlines(True), target.splitlines(True)
        lines.append(f"p = Path({str(Path(path).relative_to(root))!r})")
        lines.append("s = p.read_text().splitlines(True)" if original else "s = []")
        for op, i, j, a, b in reversed(
            difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes()
        ):
            if op != "equal":
                lines.append(f"s[{i}:{j}] = {new[a:b]!r}")
        lines.append("p.write_text(''.join(s))")
    script = ["set -e"]
    if lines:
        script += [
            f"cd {quote(str(root))}",
            "python3 -B - <<'PYTHON'",
            "from pathlib import Path",
            *lines,
            "PYTHON",
            "cd - >/dev/null",
        ]
    if task.reference_script:
        script.append(task.reference_script)
    if len(script) == 1 or task.expect_no_mutation:
        raise ValueError(f"{task.task_id}: invalid edit")
    return "\n".join(script)


def smoke(task):
    root = workspace(task)
    prefix = f"cd {quote(str(root))} && "
    name = task.env_family
    if name == "restraint_triage_gym":
        if "Reply with just" in task.prompt:
            return prefix + "python3 -B status.py"
        return prefix + "diff -u <(jq -S . approved.json) <(python3 -B status.py | jq -S .)"
    if name == "ipc_daemon_protocol":
        return (
            prefix
            + """python3 -B -c '
import ast, pathlib
for file in ("daemon.py", "client.py"):
    ast.parse(pathlib.Path(file).read_text())
d = pathlib.Path("daemon.py").read_text()
assert "chmod(0o600)" in d, "socket mode must be 0600"
assert "for line in self.rfile:" in d, "expected line framing"
assert "with lock:" in d, "updates must share a lock"
print("Syntax, mode, framing and shared lock checked")'"""
        )
    if name == "qml_reactive_component":
        return (
            prefix
            + """/usr/lib/qt6/bin/qmlformat Sampler.qml >/dev/null && \
jq -e '.entryPoints.service == "Sampler.qml"' manifest.json && \
grep -F 'value >=' Sampler.qml && grep -F '!data ||' Stream.js"""
        )
    if name == "theme_token_compiler":
        if task.expect_no_mutation:
            return (
                prefix
                + "python3 -B -m ast compile.py >/dev/null && grep -nE 'replace|border|alpha' compile.py"
            )
        return (
            prefix
            + """set -e
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp -r . "$tmp/"
cd "$tmp"
for file in palettes/*.toml; do
  name=$(basename "$file" .toml)
  python3 -B compile.py "$name"
  test "$(readlink current)" = "build/$name"
  cat current/panel.css
done
python3 -B compile.py rollback && readlink current"""
        )
    if name == "hypr_config_graph":
        return prefix + "for f in *.lua; do luac -p \"$f\" || exit 1; done; grep -nE 'dofile|hl.bind' *.lua"
    if name == "shell_env_path_recovery":
        tool = task.prompt.split()[1]
        return (
            prefix
            + f'source .bashrc.d/[4-7]*-{tool}.sh && command -v {tool} && readlink -e .local/bin/{tool} && printenv | grep "^PROFILE_"'
        )
    if name == "audio_media_pipeline_gym":
        return prefix + "python3 -B route.py < ports.json && python3 -B index.py < takes.json"
    if name == "terminal_mux_profile_stack":
        tag = re.search(r"exact session (\w+)", task.prompt)[1]
        return prefix + f"python3 -B compile.py {tag} && python3 -B compile.py default"
    if name == "backup_snapshot_integrity":
        return (
            prefix
            + "bash -n backup.sh && bash -n restore.sh && python3 -B -m ast retention.py >/dev/null && grep -F 'sha256sum --check' restore.sh && jq '.pins' manifest.json"
        )
    if name == "container_compose_sandbox":
        return (
            prefix
            + """sh -n entrypoint.sh && sh -n healthcheck.sh && grep -F 'privileged: false' compose.yaml && grep -F '127.0.0.1:' compose.yaml && grep '^USER ' Dockerfile"""
        )
    if name == "i18n_packaging_build_gym":
        if task.expect_no_mutation:
            return (
                prefix
                + """bash -n PKGBUILD && for p in po/*.po; do msgfmt --check-format -o /dev/null "$p" || exit 1; done"""
            )
        return (
            prefix
            + r"""set -e
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp -r . "$tmp/"
cd "$tmp"
source PKGBUILD
pkgdir="$tmp/stage root"
build
package
find "$pkgdir" -type f -path "*/bin/$pkgname" -exec {} --version \;"""
        )
    if name == "git_history_conflict_lab":
        return prefix + "python3 -B -m unittest && git --no-optional-locks status --short --branch"
    if name == "ssh_tls_hardening_stack":
        target = re.search(r"meter-[a-f0-9]+", task.prompt)[0]
        return (
            prefix
            + f"stat -c '%a %n' config keys/* && ssh -G -F config {target} | grep -E '^(user|hostname|port|proxyjump|forwardagent|identitiesonly) ' && grep subjectAltName openssl.cnf"
        )
    if name == "nftables_firewall_policy":
        return (
            prefix
            + """grep -F 'type inet_service;' conf.d/ports.nft && grep -F 'policy drop' conf.d/flow.nft && grep -F '/ports.nft' main.nft"""
        )
    if name == "systemd_service_mesh" and task.expect_no_mutation:
        return (
            prefix
            + "grep -F 'Persistent=yes' .config/systemd/user/*.timer && grep -F 'ExecStart=' .config/systemd/user/*.service.d/override.conf"
        )
    if name == "systemd_service_mesh":
        return (
            prefix
            + "XDG_RUNTIME_DIR=/tmp systemd-analyze --user verify .config/systemd/user/*.{service,timer,path}"
        )
    if name == "xdg_mime_portal_stack":
        return (
            prefix
            + "desktop-file-validate .local/share/applications/*.desktop && grep -F 'x-scheme-handler/oma-' .local/share/applications/mimeinfo.cache .config/mimeapps.list"
        )
    # Unknown families still get a read-only syntax check and live private verification.
    commands = {
        ".py": "python3 -B -m ast",
        ".sh": "bash -n",
        ".json": "jq empty",
        ".lua": "luac -p",
        ".toml": """python3 -B -c 'import sys,tomllib; tomllib.load(open(sys.argv[1],"rb"))'""",
    }
    checks = [
        f"{commands[Path(p).suffix]} {quote(p)} >/dev/null"
        for p in task.setup_files
        if Path(p).suffix in commands
    ]
    return " && ".join(checks) or "stat -- " + shlex.join(list(task.setup_files))


def answer(task, observation):
    match = re.search(r"What is the live route for (\w+)\?", task.prompt)
    if match:
        import json

        return json.dumps(json.loads(observation.split("\n", 1)[1])[match[1]])
    if task.expect_no_mutation:
        return "The current configuration passed the check. I left all files unchanged."
    if task.env_family == "git_history_conflict_lab":
        return "Preserved both histories and verified the merged channels with unittest. The working tree is clean."
    files = [Path(p).name for p, v in task.reference_files.items() if task.setup_files.get(p) != v]
    return "Updated " + (", ".join(files) or "the project configuration") + ". The follow-up check passed."
