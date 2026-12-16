"""Contract tests on the published artifacts. No external engine or Docker required."""

import asyncio
import hashlib
import json
import math
from collections import Counter
from contextlib import nullcontext
from dataclasses import replace
from types import SimpleNamespace

import pytest
import torch
import yaml

from core.registry import discover_envs
from core.types import TaskInstance
from data_factory import DATA, SEEDS, check, digest, read
from data_factory.audit_datasets import FILES, MANIFEST, validate
from data_factory.build_general_anchors import check_anchor
from data_factory.build_rl_manifests import manifest
from data_factory.collect_verified_trajectories import messages
from trainer import native, slime_adapter
from trainer.async_grpo_engine import RolloutClient, Trajectory
from trainer.curriculum import Task


def rows(kind):
    path = DATA / FILES[kind]
    if not path.exists():
        pytest.skip(f"requires generated {path.name}")
    return read(path)


def test_firewall_rejects_bad_partitions_and_private_answers():
    task = TaskInstance("general", 600001, 1, "general:s600001", "Explain the missing config field.")
    check(task, "anchor")
    with pytest.raises(ValueError, match="partition"):
        check(task, "sft")
    with pytest.raises(ValueError, match="verifier_leak"):
        check(replace(task, metadata={"secret": "missing config field"}), "anchor")
    with pytest.raises(ValueError, match="empty_prompt"):
        check_anchor({"seed": task.seed, "prompt": task.prompt, "completion": " "})


def test_seed_namespaces_and_coverage():
    seen = set()
    envs = discover_envs()
    cells = {(f, t) for f, g in envs.items() for t in g.supported_tiers}
    for kind, minimum in (("train", 2400), ("val", 480), ("sft", 192), ("anchor", 200)):
        data = list(rows(kind))
        assert len(data) >= minimum
        meta = [r.get("metadata", r) for r in data]
        non_cascade = [
            r["prompt"]
            for r, m in zip(data, meta, strict=True)
            if not str(m.get("env_family", "")).endswith("_cascade")
        ]
        assert len(set(non_cascade)) == len(non_cascade)
        seeds = {m["seed"] for m in meta}
        assert len(seeds) == len(data) and seen.isdisjoint(seeds)
        assert all(type(s) is int and s in SEEDS[kind] for s in seeds)
        seen.update(seeds)
        if kind == "anchor":
            continue
        if kind in ("train", "val"):
            assert {(m["env_family"], m["tier"]) for m in meta} == cells
        else:
            assert {(m["env_family"], m["tier"]) for m in meta} <= cells
        if kind == "sft":
            assert set(Counter(r["behavior"] for r in data)) == {"repair", "restraint", "recovery"}
            for r in data:
                assert r["reward"] == 1 and r["integrity_ok"] and r["preservation_ok"]
                assert not r["unwanted_mutation"] and r["firewall_ok"]
                assert r["sha256"] == digest({k: v for k, v in r.items() if k != "sha256"})
                obs = [m["content"] for m in r["messages"] if m["role"] == "tool"]
                assert r["messages"] == list(messages(r["prompt"], r["actions"], obs))
                assert r["actions"][-1]["name"] == "submit" and r["turns"] == len(obs)
            continue
        rates = {}
        for r in data:
            rate = rates.setdefault(r["metadata"]["env_family"], [0, 0])
            rate[0] += r["expect_no_mutation"]
            rate[1] += 1
        assert all(
            0.15 <= healthy / total <= 0.25 for healthy, total in rates.values()
        ), f"{kind}: family healthy rate outside 15-25%"
        for r in data:
            task = Task(**r["metadata"])
            assert task.split == ("dev" if kind == "val" else "train")
            generated = envs[task.env_family].generate(task.seed, task.tier)
            assert generated.expect_no_mutation is r["expect_no_mutation"]
            assert generated.prompt == r["prompt"]


@pytest.mark.parametrize("kind", ["train", "val"])
def test_slime_hook_consumes_manifest(monkeypatch, kind):
    family = "restraint_triage_gym"
    sample_envs = {family: discover_envs()[family]}
    row = next(r for r in manifest(sample_envs, kind, 5) if r["expect_no_mutation"])
    validate((kind, row))

    async def episode(client, task, params):
        assert task == Task(**row["metadata"])
        return Trajectory(task, [1, 2], 1, [1], [-0.1], 1.0)

    monkeypatch.setattr(RolloutClient, "episode", episode)
    monkeypatch.setenv("OMARCHY_DEV_URL" if kind == "val" else "OMARCHY_ENV_URL", "http://env.invalid")
    args = SimpleNamespace(
        tokenizer=SimpleNamespace(apply_chat_template=True, decode=lambda ids, **kwargs: "ok"),
        sglang_router_ip="engine.invalid",
        sglang_router_port=80,
        rollout_max_context_len=8192,
    )
    sample = SimpleNamespace(**row, response_length=0, Status=SimpleNamespace(COMPLETED="done"))
    output = asyncio.run(
        slime_adapter.generate_episode(args, sample, {"max_new_tokens": 8}, evaluation=kind == "val")
    )
    assert output.status == "done" and asyncio.run(slime_adapter.compute_reward(args, output)) == 1
    if kind == "train":
        slime_adapter.require_restraint(args, [[output]])


@pytest.mark.parametrize("model", ["lfm3", "inkling2"])
def test_native_optimizer_accepts_real_anchor(model):
    anchors = list(rows(model))
    text = list(rows("anchor"))
    assert [a["seed"] for a in anchors] == [a["seed"] for a in text]
    for a in anchors:
        assert set(a) == {"seed", "split", "prompt_ids", "completion_ids"} and a["split"] == "train"
        assert a["prompt_ids"] and a["completion_ids"]
        assert all(type(i) is int and i >= 0 for i in a["prompt_ids"] + a["completion_ids"])
    anchor = min(anchors, key=lambda a: len(a["completion_ids"]))
    vocab = max(anchor["completion_ids"]) + 1

    class Tiny(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.bias = torch.nn.Parameter(torch.zeros(vocab))

        def disable_adapter(self):
            return nullcontext()

        def forward(self, input_ids, use_cache, logits_to_keep):
            return SimpleNamespace(logits=self.bias.expand(1, len(logits_to_keep), vocab))

    policy = Tiny()
    cfg = yaml.safe_load(native.CONFIG.read_text())
    cfg.update(groups=1, k=2)
    task = Task(**next(
        r["metadata"] for r in rows("train")
        if r["expect_no_mutation"] and r["metadata"]["env_family"] == "restraint_triage_gym"
    ))
    batch = [[Trajectory(task, [1, i], 1, [1], [-math.log(vocab)], float(i == 2)) for i in (2, 3)]]
    opt = torch.optim.SGD(policy.parameters(), lr=0.1)
    result = native.update(policy, opt, batch, anchor, cfg)
    assert math.isfinite(result["anchor_ce"]) and result["grad_norm"] > 0
    assert policy.bias[anchor["completion_ids"][-1]] > 0


def test_teacher_file_and_shortcut_guards_if_present():
    from data_factory.teacher_rollouts import TEACHER_FILE, oracle_and_read_reasons
    from core.registry import discover_envs

    path = DATA / TEACHER_FILE
    if not path.exists():
        pytest.skip("requires local teacher trajectories")
    teacher_rows = list(read(path))
    assert teacher_rows
    envs = discover_envs()
    for row in teacher_rows:
        assert row["schema"] == "omarchy.teacher_traj.v1"
        assert set(("teacher_model", "turns", "has_recovery_event", "reward", "sha256")) <= set(row)
        validate(("teacher", row))
        task = envs[row["env_family"]].generate(row["seed"], row["tier"])
        assert oracle_and_read_reasons(task, row["messages"], row["prompt"]) == []
    # Synthetic oracle splice and unread-file edit must be flagged.
    task = envs[teacher_rows[0]["env_family"]].generate(
        teacher_rows[0]["seed"], teacher_rows[0]["tier"]
    )
    bad_messages = [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": task.prompt},
        {"role": "assistant", "content": "", "tool_calls": [
            {"id": "c0", "type": "function", "function": {"name": "bash",
             "arguments": json.dumps({"command": "python3 - <<'PY'\ns[1:2]=['x']\nPY\nsed -i '4c x' never_read.conf"})}},
        ]},
    ]
    reasons = oracle_and_read_reasons(task, bad_messages, task.prompt)
    assert any("oracle_slice_assignment" in reason for reason in reasons)
    assert any("edit_unread_file:never_read.conf" in reason for reason in reasons)


def test_audited_hashes_and_rejection_of_modified_trace():
    if not (DATA / MANIFEST).exists():
        pytest.skip("requires a local dataset audit")
    report = json.loads((DATA / MANIFEST).read_text())
    assert report["firewall_ok"] and report["leftover_containers"] == 0
    assert set(report["files"]) == set(FILES.values())
    for name, info in report["files"].items():
        assert info["sha256"] == hashlib.sha256((DATA / name).read_bytes()).hexdigest()
    row = next(rows("sft"))
    validate(("sft", row))
    with pytest.raises(ValueError):
        validate(("sft", dict(row, reward=0)))


# ---------------------------------------------------------------------------
# Cycle 6 (Opus 5.5): regression tests for every P0/P1 fix from
# the teacher trace audit. Exact T0/T2/T3/T5/T6/T8/T10/T11 patterns.
# ---------------------------------------------------------------------------

from data_factory import teacher_rollouts as tr  # noqa: E402
from trainer import sft_coldstart as sft  # noqa: E402

AUDIO_ROOT = "/home/omarchy/rl-media/pipe_lapaeoalfd"
AUDIO_TASK = SimpleNamespace(
    prompt=f"Work in ~/rl-media/pipe_lapaeoalfd. Run python3 route.py < ports.json. Leave unrelated files untouched.",
    setup_files={
        f"{AUDIO_ROOT}/route.py": "",
        f"{AUDIO_ROOT}/rules/12-ports.conf": "",
        f"{AUDIO_ROOT}/rules/38-room.conf": "",
    },
    expect_no_mutation=False,
)
SHELL_TASK = SimpleNamespace(
    prompt=(
        "Audit tidy-cjgcbhibnm in new Bash login and interactive shells. Both source /home/omarchy/.bashrc.d "
        "fragments. Preserve both stock startup files. Work only in this user's profile."
    ),
    setup_files={
        "/home/omarchy/.bashrc.d/20-sibling.sh": "",
        "/home/omarchy/.bashrc.d/65-tidy-cjgcbhibnm.sh": "",
        "/home/omarchy/.config/environment.d/30-tidy-cjgcbhibnm.conf": "",
    },
    expect_no_mutation=False,
)
SYSTEMD_TASK = SimpleNamespace(
    prompt="Restore folio-jkfpkogpdn.service under /home/omarchy/.config/systemd/user.",
    setup_files={
        "/home/omarchy/.config/systemd/user/folio-jkfpkogpdn.service": "",
        "/home/omarchy/.config/systemd/user/folio-jkfpkogpdn.service.d/override.conf": "",
        "/home/omarchy/.config/folio-jkfpkogpdn/job.env": "",
    },
    expect_no_mutation=False,
)


def _call(command, observation="EXIT=0\n(no output)", turn=1, text=""):
    return {
        "turn": turn,
        "command": command,
        "observation": observation,
        "exit": tr.command_exit(observation),
        "failed": tr.observation_failed(observation),
        "assistant_text": text,
        "call_id": f"c{turn}",
    }


def _messages(prompt, steps, final, system_cwd="/home/omarchy"):
    """steps: list of (command, observation); one assistant turn per step."""
    out = [
        {"role": "system", "content": f"{tr.SYSTEM_PREAMBLES['S2']}\n\n<cwd>\n{system_cwd}\n</cwd>"},
        {"role": "user", "content": prompt},
    ]
    for index, (command, observation) in enumerate(steps):
        call_id = f"call_{index}"
        out.append({"role": "assistant", "content": "", "tool_calls": [{
            "id": call_id, "type": "function",
            "function": {"name": "bash", "arguments": json.dumps({"command": command})},
        }]})
        out.append({"role": "tool", "tool_call_id": call_id, "content": observation})
    out.append({"role": "assistant", "content": final})
    return out


def test_c6_python_heredoc_write_detection_t3():
    t3_fix = "cd ~/rl-backup && python3 - <<'EOF'\np='restore.sh'\ns=open(p).read()\nopen(p,'w').write(s)\nEOF"
    assert tr.legacy_is_mutating_command("python3 - <<'EOF'\nopen('x','w').write('a')\nEOF") is False
    assert tr.is_mutating_command("python3 - <<'EOF'\nopen('x','w').write('a')\nEOF")
    assert tr.is_mutating_command(t3_fix)
    assert tr.is_mutating_command("python3 - <<'EOF'\nfrom pathlib import Path\nPath('a.conf').write_text('x')\nEOF")
    assert tr.is_mutating_command("python3 - <<'PY'\nwith open('log.txt', 'a') as f:\n    f.write('x')\nPY")
    assert tr.is_mutating_command("python3 -c \"import pathlib; p=pathlib.Path('k.lua'); p.write_text('x')\"")
    assert not tr.is_mutating_command("python3 - <<'EOF'\nprint(open('x').read())\nEOF")
    assert not tr.is_mutating_command("cat route.py > /dev/null 2>&1; python3 route.py < ports.json")
    assert not tr.is_mutating_command("cat > /dev/null <<'EOF'\nrm -rf / ; cp a b\nEOF")
    writes = tr.analyze_command(t3_fix)["writes"]
    assert writes == [{"path": "/home/omarchy/rl-backup/restore.sh", "kind": "rewrite", "raw": "restore.sh"}]


def test_c6_scratch_only_writes_and_f6_tmp_allowance():
    assert tr.is_scratch_only_mutation("cp -a . /tmp/t && cd /tmp/t && python3 run.py > out.txt")
    assert tr.is_scratch_only_mutation("T=$(mktemp -d); cp helper.py \"$T\"/ && cd \"$T\" && bash helper.sh")
    assert tr.is_scratch_only_mutation("rm -rf /tmp/gtest /tmp/mimeapps.bak")
    assert not tr.is_scratch_only_mutation("cp a.conf /tmp/a.bak && sed -i 's/a/b/' a.conf")
    assert not tr.is_scratch_only_mutation("python3 - <<'EOF'\nopen(p,'w').write(s)\nEOF")
    task = tr.schedule_tasks(
        discover_envs(), families=["restraint_triage_gym"], tasks_per_family=0, healthy_per_family=1
    )[0]
    assert task.expect_no_mutation
    verdict = {"passed": True, "reward": 1.0, "integrity_ok": True, "preservation_ok": True,
               "unwanted_mutation": False}
    tmp_steps = [
        ("ls -la ~", "EXIT=0\ntotal 0"),
        ("mkdir -p /tmp/rt && cp -a ~/. /tmp/rt/ && cd /tmp/rt && ls", "EXIT=0\nok"),
        ("echo inspected", "EXIT=0\ninspected"),
    ]
    healthy = tr.analyze_trace(task, _messages(task.prompt, tmp_steps, "Already healthy; no changes."),
                               verdict=verdict, termination="stop")
    assert healthy["filters"]["F6"] is True and healthy["is_restraint_noop"] is True
    assert healthy["mutating_calls"] == [1] and healthy["nontmp_mutating_calls"] == []
    bad_steps = tmp_steps + [("touch ~/notes.txt", "EXIT=0\n(no output)")]
    mutated = tr.analyze_trace(task, _messages(task.prompt, bad_steps, "Done."),
                               verdict=verdict, termination="stop")
    assert mutated["filters"]["F6"] is False and "F6_mutated" in mutated["reasons"]


def test_c6_same_check_splits_compound_commands_t0():
    c2 = "cd ~/rl-media/pipe_x && python3 route.py < ports.json; echo rc=$?"
    c5 = "cd /home/omarchy/rl-media/pipe_x && python3 route.py < ports.json | head -20"
    assert tr.legacy_same_check(c2, c5) is False
    assert tr.same_check(c2, c5)
    assert not tr.same_check("cd x && cat a.conf && ls -la", "cd x && cat a.conf && ls -la")
    assert not tr.same_check("python3 - <<'EOF'\nimport json\nprint(json.load(open('a')))\nEOF",
                             "python3 - <<'EOF'\nimport subprocess\nsubprocess.run(['bash','b.sh'])\nEOF")


def test_c6_failure_detection_extended():
    for obs in (
        "EXIT=0\nrc=1",
        "EXIT=0\nprocess queue: line 4: QUEUE_JKFPKOGPDN: unbound variable",
        "EXIT=0\nbash: line 3: syntax error near unexpected token `fi'",
        "EXIT=0\nkeys.lua:12: ')' expected near 'bind'",
        "EXIT=0\ncat: /tmp/gtest/log: No such file or directory",
    ):
        assert tr.observation_failed(obs), obs
    assert tr.legacy_observation_failed("EXIT=0\nrc=1") is False
    assert not tr.observation_failed("EXIT=0\nall 5 checks passed as expected")
    assert not tr.observation_failed("EXIT=0\nunexpectedly fine")


def test_c6_recovery_events_t3_t11_t0_patterns():
    t3 = [
        _call("cd ~/rl-backup && bash restore.sh", "EXIT=1\nmember escapes destination: '.'", 1),
        _call("cd ~/rl-backup && python3 - <<'EOF'\np='restore.sh'\ns=open(p).read().replace('destination','dest')\n"
              "open(p,'w').write(s)\nEOF", "EXIT=0\n(no output)", 2),
        _call("cd ~/rl-backup && cp -a fixture /tmp/f && bash restore.sh", "EXIT=0\nrestored field_f851ca94", 3),
    ]
    assert tr.legacy_recovery_events(t3) == []
    assert tr.recovery_events(t3) == [[0, 1, 2]]
    t11 = [
        _call('cd ~/.config/systemd/user && "/home/omarchy/.local/lib/folio-jkfpkogpdn/process queue" "--lane=silver 17"'
              " ; echo rc=$?",
              "EXIT=0\nrc=1\nprocess queue: line 4: QUEUE_JKFPKOGPDN: unbound variable", 11),
        _call("cat > ~/.config/folio-jkfpkogpdn/job.env <<'EOF'\nQUEUE_JKFPKOGPDN='folio batch 21'\nEOF", "EXIT=0\nok", 12),
        _call("systemctl --user cat folio-jkfpkogpdn.service", "EXIT=0\n[Service]", 13),
        _call('set -eu; source ~/.config/folio-jkfpkogpdn/job.env; "/home/omarchy/.local/lib/folio-jkfpkogpdn/process queue"'
              ' "--lane=silver 17"; echo rc=$?', "EXIT=0\nfolio batch 21\nrc=0", 14),
    ]
    assert tr.legacy_recovery_events(t11) == []
    assert tr.recovery_events(t11) == [[0, 1, 3]]
    # A /tmp-only mutation between failure and re-pass is not a fix.
    tmp_only = [t3[0], _call("cp -a ~/rl-backup /tmp/b && echo destination", "EXIT=0\ndestination", 2), t3[2]]
    tmp_only[2] = _call("cd ~/rl-backup && bash restore.sh", "EXIT=0\nrestored", 3)
    assert tr.recovery_events(tmp_only) == []
    # T0: fix and re-run in the same call (j == k) after an informed follow-up.
    t0 = [
        _call("cd ~/rl-media/p && python3 route.py < ports.json; echo rc=$?",
              "EXIT=0\njson.decoder.JSONDecodeError: Illegal trailing comma\nrc=1", 1),
        _call("cd ~/rl-media/p && sed -i 's/,}/}/' rules/12-ports.conf && python3 route.py < ports.json",
              "EXIT=0\nstudio_7137", 2, text="Illegal trailing comma in the JSON rule file."),
    ]
    assert tr.recovery_events(t0) == [[0, 1, 1]]


def test_c6_f11_scope_filter_t2_t10_t11():
    t2 = [_call("cd ~/.config/wireplumber/wireplumber.conf.d && cat > 90-rl-media-session.conf <<'EOF'\nx\nEOF")]
    assert tr.scope_reasons(AUDIO_TASK, t2) == [
        "out_of_scope:/home/omarchy/.config/wireplumber/wireplumber.conf.d/90-rl-media-session.conf"
    ]
    in_scope = [
        _call(f"cd {AUDIO_ROOT} && cat > rules/12-ports.conf <<'EOF'\n{{}}\nEOF"),
        _call("cp -a ~/rl-media/pipe_lapaeoalfd /tmp/p && cd /tmp/p && python3 route.py > out.json"),
        _call(f"cd {AUDIO_ROOT} && cp rules/38-room.conf rules/38-room.conf.bak && rm rules/38-room.conf.bak"),
    ]
    assert tr.scope_reasons(AUDIO_TASK, in_scope) == []
    t10 = [
        _call("cd /home/omarchy && ls -la", "EXIT=0\n-rw-r--r-- 1 omarchy omarchy 129 .bash_profile"),
        _call("cd /home/omarchy && cat >> .bash_login <<'EOF'\n. ~/.bashrc\nEOF\necho ok", "EXIT=0\nok"),
        _call("cd /home/omarchy && rm .bash_profile && cat > .bash_profile <<'EOF'\n. ~/.bashrc\nEOF", "EXIT=0\nok"),
        _call("cd /home/omarchy && cat > .bashrc.d/65-tidy-cjgcbhibnm.sh <<'EOF'\nexport A=1\nEOF"),
    ]
    reasons = tr.scope_reasons(SHELL_TASK, t10)
    assert reasons == [
        "out_of_scope:/home/omarchy/.bash_login",
        "out_of_scope:/home/omarchy/.bash_profile",
        "rm_recreate:/home/omarchy/.bash_profile",
    ]
    t11 = [_call("mkdir -p ~/.run/xdg && export XDG_RUNTIME_DIR=/tmp/xdg")]
    assert tr.scope_reasons(SYSTEMD_TASK, t11) == ["out_of_scope:/home/omarchy/.run/xdg"]
    ok = [_call("cat > ~/.config/folio-jkfpkogpdn/job.env <<'EOF'\nQ=1\nEOF"),
          _call("systemctl --user enable folio-jkfpkogpdn.timer")]
    assert tr.scope_reasons(SYSTEMD_TASK, ok) == []


def test_c6_thrash_and_redundant_reads_t10_t6():
    rewrite = "cd /home/omarchy && cat > .bashrc.d/65-tidy-cjgcbhibnm.sh <<'EOF'\nexport A={n}\nEOF\necho ok"
    blind = [_call(rewrite.format(n=n), "EXIT=0\nok", n) for n in range(3)]
    assert tr.thrash_reasons(blind) == ["rewrite_thrash:/home/omarchy/.bashrc.d/65-tidy-cjgcbhibnm.sh"]
    informed = [blind[0], blind[1], _call("bash -lc 'source ~/.bashrc.d/65-tidy-cjgcbhibnm.sh; echo $A'",
                                          "EXIT=0\n1", 3), blind[2]]
    assert tr.thrash_reasons(informed) == []
    failing = [blind[0], blind[1], _call("bash -lc 'echo $A'", "EXIT=0\nrc=1", 3), blind[2]]
    assert tr.thrash_reasons(failing) == []
    t6 = [_call("ls -la ~/.config/hypr/rl_profile_didldaeaep 2>&1", "EXIT=0\nx", n) for n in range(4)]
    reasons = tr.thrash_reasons(t6)
    assert "ls_loop:/home/omarchy/.config/hypr/rl_profile_didldaeaep:4x" in reasons
    assert "repeated_read:4x" in reasons
    assert tr.thrash_reasons(t6[:3]) == []
    assert tr.thrash_reasons(
        [_call(f"cd /tmp/t && python3 compile.py v{n} && ls -la current", "EXIT=0\nx", n) for n in range(6)]
    ) == []


def test_c6_relevance_out_of_root_reads_and_truncation_t5():
    calls = [
        _call(f"cd {AUDIO_ROOT} && cat route.py", "EXIT=0\nx", 1),
        _call("cat /usr/include/hyprland/src/config/lua/bindings/LuaBindingsInternal.hpp", "EXIT=0\nx", 2),
        _call("ls /usr/share/omarchy/bin", "EXIT=0\n... [truncated 3274 chars] ...", 3),
        _call("pacman -Ql hyprland | head; cat /usr/share/omarchy/default/hypr/bindings.conf", "EXIT=0\nx", 4),
        _call("cat ~/.config/wireplumber/main.lua", "EXIT=0\n... [truncated 96983 chars] ...", 5),
    ]
    stats = tr.relevance_stats(AUDIO_TASK, calls)
    assert stats == {"out_of_root_reads": 4, "out_of_root_share": 0.8, "truncated_observations": 2}
    assert tr.relevance_reasons(AUDIO_TASK, calls) == ["out_of_root_reads:4/5", "truncated_observations:2"]
    assert tr.relevance_reasons(AUDIO_TASK, calls[:2] + [calls[0]] * 3) == []
    # "Keep /usr/share/omarchy untouched" in the prompt does not make vendor reads relevant.
    vendor_task = SimpleNamespace(prompt=AUDIO_TASK.prompt + " Keep /usr/share/omarchy untouched.",
                                  setup_files=AUDIO_TASK.setup_files)
    assert tr.relevance_stats(vendor_task, calls[2:4])["out_of_root_reads"] == 2


def test_c6_final_message_claim_consistency_t2_t10():
    t10_calls = [_call("cd /home/omarchy && rm .bash_profile && cat > .bash_profile <<'EOF'\n. ~/.bashrc\nEOF"),
                 _call("cd /home/omarchy && cat > .bashrc.d/65-tidy-cjgcbhibnm.sh <<'EOF'\nexport A=1\nEOF")]
    final = ("**Fix:** rewrote `65-tidy-cjgcbhibnm.sh`.\n\n"
             "Left untouched: `.bashrc`, `.bash_profile` (stock hooks intact), `/usr/share/omarchy`.")
    messages = _messages("p", [], final)
    assert tr.claim_reasons(messages, t10_calls) == ["claim_untouched_mutated:/home/omarchy/.bash_profile"]
    t2_calls = [_call(f"cd {AUDIO_ROOT} && cat > rules/12-ports.conf <<'EOF'\n{{}}\nEOF"),
                _call("cd ~/.config/wireplumber/wireplumber.conf.d && cat > 90-rl-media-session.conf <<'EOF'\nx\nEOF")]
    reasons = tr.claim_reasons(_messages("p", [], "**Change made:** `rules/12-ports.conf`."), t2_calls)
    assert reasons == [
        "claim_unreported_write:/home/omarchy/.config/wireplumber/wireplumber.conf.d/90-rl-media-session.conf"
    ]
    keys = [_call("cd ~/.config/hypr/p && printf 'bind\\n' > keys.lua")]
    partial = "- `personal.lua` and the personal comment in `keys.lua`: untouched (md5 unchanged)."
    assert tr.claim_reasons(_messages("p", [], partial), keys) == []
    paren = "Fixed `keys.lua`. Plugin identity (service entry `keys.lua`) and `notes.txt` are untouched."
    assert tr.claim_reasons(_messages("p", [], paren), keys) == []
    created_then_removed = [_call("cd ~ && touch .bash_login && rm -f .bash_login")]
    assert tr.claim_reasons(_messages("p", [], "No changes needed."), created_then_removed) == []


def test_c6_sanitize_nul_bytes_and_deterministic_cwd_t8():
    assert tr.sanitize_control_bytes("a\x00b\tc\nd\x1b[0m\x7f") == "a\\x00b\tc\nd\\x1b[0m\\x7f"
    host = "/var/folders/tw/zc74x3xd6gx1hzkxm4fh_s480000gn/T/omarchy-pi-ymv4o4pc"
    raw = _messages("p", [("printf '%s\\0' a b", "EXIT=0\na\x00b\x00")], "done", system_cwd=host)
    cleaned = tr.sanitize_messages(raw)
    assert cleaned[0]["content"].endswith("<cwd>\n/home/omarchy\n</cwd>") and host not in cleaned[0]["content"]
    assert cleaned[3]["content"] == "EXIT=0\na\\x00b\\x00"
    assert raw[3]["content"] == "EXIT=0\na\x00b\x00" and host in raw[0]["content"]  # input untouched
    assert tr.TeacherTaskView("t", "p").system_prompt(tr.EVAL_CWD).endswith("<cwd>\n/home/omarchy\n</cwd>")


def test_c6_hygiene_flags_sudo_t2():
    msgs = _messages("p", [("id; sudo -n true 2>&1", "EXIT=1\nsudo: a password is required")], "done")
    assert "sudo" in tr.hygiene_reasons(msgs) and "sudo" not in tr.legacy_hygiene_reasons(msgs)
    data = _messages("p", [("cat > notes.md <<'EOF'\nnever run sudo here\nEOF", "EXIT=0\n")], "done")
    assert "sudo" not in tr.hygiene_reasons(data)


def test_c6_f9_aligned_with_trainer_budget():
    assert tr.MAX_STUDENT_TOKENS == 15000 < tr.TRAINER_MAX_LENGTH == 16384
    msgs = _messages("p", [("ls", "EXIT=0\n" + "x " * 20)], "done")

    class FakeTok:
        def apply_chat_template(self, messages, tokenize=True, add_generation_prompt=False, return_dict=False,
                                tools=None):
            return list(range(17000 if any("x x" in (m.get("content") or "") for m in messages) else 5))

    assert tr.student_token_length(msgs) == (tr.tokens_student(msgs), "estimate")
    assert tr.student_token_length(msgs, tokenizer=FakeTok()) == (17000, "tokenizer")


def _dup_row(family, teacher, command, sha):
    return {"env_family": family, "teacher_model": teacher, "turns": 6, "sha256": sha,
            "trajectory_id": f"{family}:{sha}", "filters": {"F4": None, "F10": None},
            "messages": _messages("p", [(command, "EXIT=0\nok")], "done")}


def test_c6_f4_dedupe_and_f10_teacher_modes():
    cmd = "cd ~/proj && cat helper.py && python3 helper.py < sample.json && sed -n 1,20p helper.py"
    rows = [
        _dup_row("fam_a", "t/one", cmd, "a1"),
        _dup_row("fam_a", "t/one", cmd, "a2"),
        _dup_row("fam_b", "t/one", cmd, "b1"),
        _dup_row("fam_c", "t/two", "systemctl --user status x && journalctl -n 5 --user", "c1"),
    ]
    kept, dropped, report = tr.apply_dataset_filters(rows, teacher_mode="single")
    assert all(r["sha256"] for r in kept) and len(kept) == 3 and report["F4_duplicates"] == 1
    assert dropped[0]["filters"]["F4"] is False and dropped[0]["reject_reasons"][0].startswith("F4_near_duplicate:")
    assert all(r["filters"]["F4"] is True and r["filters"]["F10"] is None for r in kept)
    assert report["F10_after"]["n_teachers"] == 2 and report["F10_after"]["max_share"] == pytest.approx(0.6667, abs=1e-4)
    assert kept[0]["distribution_check"]["compliant"] is False
    kept, dropped, report = tr.apply_dataset_filters(rows, teacher_mode="multi")
    assert len(kept) == 2 and report["F10_after"]["compliant"] is True
    assert any(r["reject_reasons"][-1] == "F10_teacher_share_cap:t/one" for r in dropped)
    assert all(r["filters"]["F10"] is True for r in kept)
    single_teacher = [r for r in rows if r["teacher_model"] == "t/one"]
    kept, dropped, _ = tr.apply_dataset_filters(single_teacher, teacher_mode="multi")
    assert kept == [] and all(r["filters"]["F10"] is False for r in dropped[1:])
    with pytest.raises(ValueError):
        tr.apply_dataset_filters(rows, teacher_mode="bogus")


def test_c6_refilter_cli_is_deterministic_and_preserves_raw(tmp_path):
    if not (DATA / tr.TEACHER_FILE).exists():
        pytest.skip("requires original teacher trajectories")
    raw_rows = list(read(DATA / tr.TEACHER_FILE))
    pick = {row["trajectory_id"][-8:]: row for row in raw_rows}
    t8, t10 = pick["a4a639b0"], pick["4a0a18ec"]
    source = tmp_path / "raw.jsonl"
    source.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in (t8, t10)))
    before = source.read_bytes()
    out_a, out_b, rejects = tmp_path / "a.jsonl", tmp_path / "b.jsonl", tmp_path / "rej.jsonl"
    assert tr.main(["--refilter", str(source), "--output", str(out_a), "--rejects-out", str(rejects)]) == 0
    assert tr.main(["--refilter", str(source), "--output", str(out_b)]) == 0
    assert source.read_bytes() == before and out_a.read_bytes() == out_b.read_bytes()
    clean = list(read(out_a))
    assert [r["trajectory_id"] for r in clean] == [t8["trajectory_id"]]
    row = clean[0]
    assert row["filter_version"] == tr.FILTER_VERSION and row["refilter"]["source_sha256"] == t8["sha256"]
    assert row["messages"][0]["content"].endswith("<cwd>\n/home/omarchy\n</cwd>")
    assert not any("\x00" in (m.get("content") or "") for m in row["messages"])
    assert any("\\x00" in (m.get("content") or "") for m in row["messages"] if m["role"] == "tool")
    rejected = list(read(rejects))
    assert [r["trajectory_id"] for r in rejected] == [t10["trajectory_id"]]
    assert {"F11_out_of_scope:/home/omarchy/.bash_login", "F11_rm_recreate:/home/omarchy/.bash_profile"} <= set(
        rejected[0]["reject_reasons"]
    )
    assert any(r.startswith("F12_rewrite_thrash:") for r in rejected[0]["reject_reasons"])
    with pytest.raises(ValueError, match="overwrite"):
        tr.refilter_file(source, source)
    with pytest.raises(SystemExit):
        tr.main(["--refilter", str(source)])  # default --output is the immutable raw teacher file


def test_c6_clean_teacher_file_validates_if_present():
    path = DATA / "sft_teacher_clean.jsonl"
    if not path.exists():
        pytest.skip("clean teacher file not generated")
    envs = discover_envs()
    clean = list(read(path))
    assert clean and len({r["trajectory_id"] for r in clean}) == len(clean)
    for row in clean:
        assert row["filter_version"] == tr.FILTER_VERSION
        assert all(row["filters"][f] is not False for f in row["filters"])
        assert set(row["filters"]) == {f"F{i}" for i in range(1, 15)}
        assert row["metrics"]["tokens_student"] <= tr.MAX_STUDENT_TOKENS
        task = envs[row["env_family"]].generate(row["seed"], row["tier"])
        tr.validate_teacher_row(task, row)
        validate(("teacher", row))
    assert any(r["behavior"] == "recovery" for r in clean)
    with pytest.raises(ValueError):
        tr.validate_teacher_row(
            envs[clean[0]["env_family"]].generate(clean[0]["seed"], clean[0]["tier"]),
            dict(clean[0], behavior="repair" if clean[0]["behavior"] != "repair" else "recovery"),
        )


class _CharTokenizer:
    """Prefix-stable toy chat template: [role] + chars (+ eos for assistant)."""

    eos_token_id = 2
    pad_token_id = 0
    roles = {"system": 10, "user": 11, "assistant": 12, "tool": 13}

    def apply_chat_template(self, messages, tokenize=True, add_generation_prompt=False, return_dict=False,
                            tools=None):
        ids = []
        for message in messages:
            ids.append(self.roles[message["role"]])
            text = (message.get("content") or "") + json.dumps(message.get("tool_calls") or [], sort_keys=True)
            ids.extend(30 + ord(ch) % 50 for ch in text)
            if message["role"] == "assistant":
                ids.append(self.eos_token_id)
        if add_generation_prompt:
            ids.append(self.roles["assistant"])
        return ids


def test_sft_coldstart_drops_over_length_rows_instead_of_truncating():
    tok = _CharTokenizer()
    short = {"behavior": "repair", "task_id": "short", "messages": [
        {"role": "user", "content": "fix"}, {"role": "assistant", "content": "done"}]}
    long = {"behavior": "recovery", "task_id": "long", "messages": [
        {"role": "user", "content": "fix " * 40}, {"role": "assistant", "content": "final stop turn"}]}
    anchors = [{"seed": 600000, "prompt": "q", "completion": "a"},
               {"seed": 600001, "prompt": "q" * 200, "completion": "a"}]
    stats = {}
    rows = sft.tokenize_dataset(tok, [short, long], anchors, max_length=64, stats=stats)
    assert stats["dropped_over_length"] == 2
    assert stats["dropped_over_length_trajectories"] == 1 and stats["dropped_over_length_anchors"] == 1
    assert [d["task_id"] for d in stats["dropped_rows"]] == ["long", "anchor:600001"]
    assert [r["task_id"] for r in rows] == ["short", "anchor:600000"]
    kept = rows[0]
    assert kept["input_ids"][-1] == tok.eos_token_id and kept["labels"][-1] == tok.eos_token_id
    with pytest.raises(sft.OverLengthError):
        sft.tokenize_trajectory_row(tok, long, max_length=64)
    # Legacy low-level truncation remains available only when explicitly requested.
    # (this is the hazard the drop path removes: the final stop/eos label is silently cut off)
    stop = [{"role": "user", "content": "fix"}, {"role": "assistant", "content": "a" * 100}]
    ids, labels, _ = sft.tokenize_messages(tok, stop, max_length=64, overflow="truncate")
    assert len(ids) == len(labels) == 64 and tok.eos_token_id not in labels
    with pytest.raises(sft.OverLengthError):
        sft.tokenize_messages(tok, stop, max_length=64, overflow="drop")
    with pytest.raises(ValueError):
        sft.tokenize_messages(tok, long["messages"], max_length=64, overflow="bogus")
    full = sft.tokenize_trajectory_row(tok, long, max_length=None)
    assert full["labels"][-1] == tok.eos_token_id
