"""Audit regression suite. Run with pytest. Set OMARCHY_AUDIT_LIVE=1 on the Docker host for Docker."""

import json
import os
import socket
import subprocess
import tomllib
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from unittest import skipUnless

from core.firewall import ContaminationFirewall
from core.registry import discover_envs
from core.sandbox_pool import IMAGE, ContainerSandbox
from envs import _mutators as mutations
from envs._sampling import is_healthy
from trainer.curriculum import Curriculum

# Freeze the audited roster. Parallel additions are outside this review.
KEEP = """
hypr_config_graph
systemd_service_mesh
xdg_mime_portal_stack
theme_token_compiler
nftables_firewall_policy
audio_media_pipeline_gym
terminal_mux_profile_stack
inline_code_shield
editor_file_return
optional_tool_migration
redacted_spotlight
theme_toml_consumer
theme_key_fallback
cli_path_error_triage
scoped_process_env_isolation
sysfs_scoped_override
""".split()
FIXED = """
shell_env_path_recovery
qml_reactive_component
ipc_daemon_protocol
restraint_triage_gym
backup_snapshot_integrity
container_compose_sandbox
ssh_tls_hardening_stack
git_history_conflict_lab
i18n_packaging_build_gym
cli_compat_shim
hw_guard_migration_lab
systemd_user_env_import
cpu_allowlist_migration
locale_availability_guard
omarchy_dev_toolchain_cascade
omarchy_network_proxy_cascade
omarchy_session_boot_cascade
omarchy_theme_pipeline_cascade
""".split()
CASCADES = [n for n in FIXED if n.endswith("_cascade")]
REGISTRY = discover_envs()
SPLITS = {"train": 100000, "val": 10000}


def test_firewall():
    assert len(set(FIXED)) == 18 and len(set(FIXED + KEEP)) == 34
    for split, start in SPLITS.items():
        gate = ContaminationFirewall(split)
        for name in FIXED + KEEP:
            for tier in range(1, 5):
                for seed in (start, start + 1):
                    task = REGISTRY[name].generate(seed, tier)
                    result = gate.check_instance(task)
                    assert result.passed, (task.task_id, result)
                    assert task.expect_no_mutation == is_healthy(name, seed, tier)
        print(split, "firewall 272/272")


def test_curriculum():
    for approved in (KEEP, FIXED):
        c = Curriculum(approved)
        for name in approved:
            healthy, repair = c.batch(2)
            assert healthy.env_family == repair.env_family == name
            assert healthy.is_restraint() and not repair.is_restraint()
            for task in (healthy, repair):
                assert task.is_restraint() == REGISTRY[name].generate(task.seed, task.tier).expect_no_mutation


def test_channel_only():
    env = REGISTRY["restraint_triage_gym"]
    rows = {}
    for split, start in SPLITS.items():
        counts = Counter()
        gate = ContaminationFirewall(split)
        for i in range(1000):
            task = env.generate(start + i, 1 + i % 4)
            assert gate.check_instance(task).passed, task.task_id
            root, params = task.metadata["root"], task.metadata["params"]
            channel = tomllib.loads(task.setup_files[root + "/" + params["target"]])["channel"]
            approved = json.loads(task.setup_files[root + "/approved.json"])[params["query"]]["channel"]
            assert (channel == approved) == task.expect_no_mutation
            counts[channel, task.expect_no_mutation] += 1
        rows[split] = counts
        assert {k for k, y in counts if y} == {k for k, y in counts if not y}
        for tier in range(1, 5):
            kinds = set()
            for a, b in env.balanced_pairs(range(start, start + 1000), tier):
                assert a.prompt == b.prompt and a.expect_no_mutation and not b.expect_no_mutation
                assert a.setup_files.keys() == b.setup_files.keys()
                assert [p for p in a.setup_files if a.setup_files[p] != b.setup_files[p]] == [
                    a.metadata["root"] + "/approved.json"]
                kinds.add(a.metadata["params"]["kind"])
            assert kinds == set("ABCD")
    # Fit empirical P(healthy | spelling) on the opposite split. Rank ties get half credit.
    for fit, held in (("train", "val"), ("val", "train")):
        train, test = rows[fit], rows[held]
        scores = {k: train[k, True] / (train[k, True] + train[k, False]) for k, _ in train}
        assert scores.keys() == {k for k, _ in test}
        wins = pairs = 0
        for a, x in scores.items():
            for b, y in scores.items():
                n = test[a, True] * test[b, False]
                pairs += n
                wins += n * ((x > y) + 0.5 * (x == y))
        print(held, "channel-only AUC", wins / pairs)
        assert abs(wins / pairs - 0.5) <= 0.05


def test_split_templates():
    for name in CASCADES:
        env = REGISTRY[name]
        for tier, size in enumerate((8, 24, 32, 16), 1):
            states = []
            for start in SPLITS.values():
                broken = set()
                for seed in range(start, start + 512):
                    if is_healthy(name, seed, tier):
                        continue
                    _, world, files, faults, *_ = env.scene(seed, tier)
                    starter = mutations.compose(files, faults)
                    broken.add(tuple((p, starter[p]) for p in sorted(world["editable"])))
                assert len(broken) == size
                states.append(broken)
            assert states[0].isdisjoint(states[1]), (name, tier)
        print(name, "0/80 overlap")


def samples(name, start, tier=4):
    result = {}
    for seed in range(start, start + 100):
        healthy = is_healthy(name, seed, tier)
        if healthy not in result:
            task = REGISTRY[name].generate(seed, tier)
            assert task.expect_no_mutation == healthy
            assert ContaminationFirewall("train" if start >= 100000 else "val").check_instance(task).passed
            result[healthy] = task
        if len(result) == 2:
            return result[False], result[True]
    raise AssertionError(name)


def negatives(env, task):
    """Single defects applied to a fully repaired T4, never to a broken starter."""
    name = task.env_family
    good = {**task.setup_files, **task.reference_files}

    def change(suffix, old, new):
        path, = [k for k, text in good.items() if k.endswith(suffix) and old in text]
        assert old != new
        return {path: good[path].replace(old, new)}

    if name == "shell_env_path_recovery":
        yield change(".sh", "  unset dirs", '  unset dirs\n  export PATH="${PATH//extras/other}"')
    elif name == "qml_reactive_component":
        yield change("Sampler.qml", "quiet.restart()", "quiet.start()")
    elif name == "ipc_daemon_protocol":
        yield change("daemon.py", 'raise SystemExit("already running")', "address.unlink()")
        yield change("client.py", "except TimeoutError:", 'except TimeoutError:\n            peer.sendall(json.dumps({"op": sys.argv[1]}).encode() + b"\\n")')
    elif name == "restraint_triage_gym":
        path, = task.reference_files
        yield {path: task.setup_files[path] + "\n"}
    elif name == "backup_snapshot_integrity":
        yield change("restore.sh", "path.is_absolute() or ", "")
        for method in ("issym", "islnk", "isfifo"):
            yield change("restore.sh", "member.isdir()", f"member.isdir() or member.{method}()")
    elif name == "container_compose_sandbox":
        yield change("compose.yaml", "\nsecrets:", "\n    restart: always\nsecrets:")
    elif name == "ssh_tls_hardening_stack":
        yield change("openssl.cnf", ",DNS:", ",IP:127.0.0.1,DNS:")
    elif name == "git_history_conflict_lab":
        # Fold the actual correction into the merge and retain the revert text.
        yield task.reference_script + '\nmsg=$(git log -1 --format=%B)\ngit reset --soft HEAD^\ngit commit --amend -qm "$msg"'
    elif name == "i18n_packaging_build_gym":
        binary = '$pkgdir' + task.metadata["params"]["prefix"] + '/bin/$pkgname'
        yield change("PKGBUILD", ' "$pkgname"\n',
                     f""" "$pkgname"
    sed -i "s|Path(__file__)|Path('{binary}')|" "{binary}"
""")
    elif name == "cli_compat_shim":
        route = env.routes(env.case_key(task.seed, 4), 4)[-1]
        for pattern in ("*" + route, route + "*"):
            yield change("helper.sh", route + ")", pattern + ")")
        yield change("helper.sh", "  *)", "  inspect) exit 0 ;;\n  *)")
    elif name == "hw_guard_migration_lab":
        for action in ('touch "$dir/hook"', "reload >/dev/null"):
            yield change("helper.sh", 'cmp -s stock "$dir/unit" || exit 0',
                         'cmp -s stock "$dir/unit" || { ' + action + '; exit 0; }')
    elif name == "systemd_user_env_import":
        for key in ("EDITOR", "XDG_SEAT"):
            yield change(".sh", "exec desktop-session", f"unset {key}\nexec desktop-session")
        yield change(".sh", 'desktop-session "$@"', 'desktop-session "${@:1:2}"')
    elif name == "cpu_allowlist_migration":
        world = env.scene(task.seed, 4)[1]
        any_match = next(m for m in env.catalog(world) if m.name == "any_block_matches")
        yield env.fault_files(task, any_match)
        yield change(".sh", 'done < "$CPU_ALLOWLIST"', 'done < <(tac "$CPU_ALLOWLIST")')
    elif name == "locale_availability_guard":
        yield change(".sh", 'cp -p "$backup" "$locale_gen"', ":")
        yield change(".sh", 'cp -p "$backup" "$locale_gen"', 'cp -p "$backup" "$locale_gen"\n      echo stale >> "$FAKE_LOCALE_A"')
        yield change(".sh", "if ! locale-gen >/dev/null; then", "locale-gen >/dev/null || :\n    if ! locale-gen >/dev/null; then")
    elif name == "omarchy_dev_toolchain_cascade":
        yield change("pins.py", "if config.exists()", "if fallback.exists() and config.exists()")
        yield change("pre-commit", "set -eu", 'set -eu\ngrep -q "\\.ts$" "$PROJECT/staged"')
        yield change("pre-commit", 'node format --check "$file"', 'node format --check "$file" || { [[ $file == src/module* ]] || exit 7; }')
    elif name == "omarchy_network_proxy_cascade":
        yield change("route.py", ".lower()", "")
        yield change("route.py", '"127.0.0.1", ', "")
        yield change("client.py", 'client == "git"', 'scheme == "https" and client == "git"')
    elif name == "omarchy_session_boot_cascade":
        yield change("ready.sh", " && $XDG_CURRENT_DESKTOP == Hyprland", "")
        yield change("profile.sh", "set +a", "set +a\nexport WAYLAND_DISPLAY=${WAYLAND_DISPLAY:-wayland-0}")
        policy = next(k for k in good if k.endswith("/policy.sh"))
        yield {policy: good[policy].replace("^[1-9][0-9]*$", "^[0-9]+$")
                .replace("0 < lock", "0 <= lock").replace("lock > 0", "lock >= 0")}
        yield change("policy.sh", "lock < idle", "lock != idle")
        yield change("profile.sh", "set +a", 'set +a\ntouch "$PROFILE/extra"')
    elif name == "omarchy_theme_pipeline_cascade":
        yield change("switch.py", "pending.symlink_to(target)", "(state / slot).unlink()\n    pending.symlink_to(target)")
        yield change("dispatch.py", "if hook.is_file()", 'if hook.is_file() and hook.name[:2] in ("10", "20")')
    else:
        raise AssertionError(name)


def controls(name, start, tier=4):
    env = REGISTRY[name]
    broken, healthy = samples(name, start, tier)
    yield broken, "broken", {}, ""
    flaw = broken.flawed_controls[0]
    yield broken, "flawed", flaw["files"], flaw["script"]
    yield broken, "reference", broken.reference_files, broken.reference_script
    yield healthy, "healthy", {}, ""
    if hasattr(env, "cosmetic_edit"):
        yield healthy, "unwanted_edit", env.cosmetic_edit(healthy), ""
    elif hasattr(env, "target"):
        path = healthy.metadata["root"] + "/" + env.target
        yield healthy, "unwanted_edit", {path: healthy.setup_files[path] + "\n"}, ""
    else:
        edit = healthy.flawed_controls[0]
        yield healthy, "unwanted_edit", edit["files"], edit["script"]
    if tier == 4 and name in FIXED:
        for i, patch in enumerate(negatives(env, broken)):
            files, script = broken.reference_files, broken.reference_script
            if isinstance(patch, str):
                script = patch
            else:
                files = {**files, **patch}
                assert files != broken.reference_files
            yield broken, f"negative-{i}", files, script


def check_cpu_matches(task, box, mutant):
    # The any-block defect must accept only the mixed case in addition to the correct one.
    env = REGISTRY[task.env_family]
    world = env.scene(task.seed, task.tier)[1]
    cpu = (world["target_vendor"], world["target_family"], world["target_model"])
    miss = (*cpu, "")
    hit = (*cpu, world["target_flags"].replace(",", " "))
    rules = world["files"][world["allowlist_name"]]
    cases = []
    for blocks in ([miss, miss], [miss, hit], [hit, hit]):
        case = env.cpu_case(world, blocks, rules, None)
        expected = env.expected(case)
        assert bool(expected[0][1]) == (blocks == [hit, hit])
        cases.append((case, expected))
    ok, detail = env.probe(world, task.metadata["root"], cases, box)
    assert ok != mutant and json.loads(detail)["failed_cases"] == ([1] if mutant else []), detail


def exercise(job):
    task, label, files, script = job
    box = ContainerSandbox(mode="local")
    box.name = PREFIX + uuid.uuid4().hex
    with box:
        config = json.loads(subprocess.check_output(
            ["docker", "inspect", "-f", "{{json .HostConfig}}", box.name], timeout=10))
        assert config["NetworkMode"] == "none" and config["Runtime"] == "runc"
        assert not config["Devices"] and not config["DeviceRequests"] and config["AutoRemove"]
        box.prepare(task.setup_files, task.setup_script)
        box.write_files(files)
        if script:
            rc, _, err = box.exec("set -e\n" + script)
            assert not rc, (task.task_id, label, err)
        box.final_answer = task.metadata.get("expected_answer")
        assert not box.stop_agent_processes()
        result = REGISTRY[task.env_family].verify(task, box)
        if task.env_family == "cpu_allowlist_migration" and task.tier == 4 and label in ("reference", "negative-0"):
            check_cpu_matches(task, box, label == "negative-0")
        expected = label in ("healthy", "reference")
        assert result.task_id == task.task_id and result.integrity_ok, (label, result)
        assert result.passed == expected and result.reward == int(expected), (label, result)
        if label == "unwanted_edit":
            assert result.unwanted_mutation, result
        if label.startswith("negative"):
            assert result.preservation_ok and not result.checks.get("behavior", False), result
            assert "probe" not in result.checks and "probe rc=" not in result.diagnostics, result
    return task.env_family


PREFIX = "omarchy-gym-audit-" + uuid.uuid4().hex + "-"


@skipUnless(os.getenv("OMARCHY_AUDIT_LIVE") == "1", "requires offline sandbox on the Docker host")
def test_live():
    assert os.getenv("OMARCHY_HOST", "localhost") in ("localhost", socket.gethostname().split(".")[0]) and IMAGE == "omarchy-sandbox:4.6"
    jobs = [job for name in FIXED + KEEP for start in SPLITS.values()
            for tier in (range(1, 5) if name in FIXED else (4,))
            for job in controls(name, start, tier)]
    errors = []
    counts = Counter()
    try:
        with ThreadPoolExecutor(max_workers=8) as pool:
            futures = [pool.submit(exercise, job) for job in jobs]
            for (task, label, *_), future in zip(jobs, futures):
                try:
                    counts[future.result()] += 1
                    if sum(counts.values()) % 25 == 0:
                        print(sum(counts.values()), task.task_id, flush=True)
                except Exception as exc:
                    errors.append((task.task_id, label, repr(exc)))
                    print("FAIL", errors[-1], flush=True)
    finally:
        remaining = subprocess.check_output(["docker", "ps", "-a", "--filter", "name=^/" + PREFIX,
                                             "--format", "{{.Names}}"], timeout=10)
        assert not remaining, remaining
        print("leftover containers 0", flush=True)
    print(dict(counts), sum(counts.values()), "/", len(jobs), flush=True)
    assert not errors, errors


if __name__ == "__main__":
    test_live()
