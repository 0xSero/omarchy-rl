import subprocess
from pathlib import Path

from core.registry import discover_envs
from envs.security_net.nftables_firewall_policy import probe

TASK = discover_envs()["nftables_firewall_policy"].generate(172000, 3)


def _run_probe(tmp_path, files, monkeypatch, nft_run=None):
    root = TASK.metadata["root"]
    for path, text in files.items():
        assert path.startswith(root + "/"), path
        target = tmp_path / path[len(root) + 1 :]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text.replace(root, str(tmp_path)))
    monkeypatch.chdir(tmp_path)
    checks = {}
    run = nft_run or (lambda *a, **kw: subprocess.CompletedProcess(a, 0, "", ""))
    probe(TASK.metadata["params"], checks, run, tmp_path)
    return checks


def _repair(files):
    root = TASK.metadata["root"]
    ports, flow = root + "/conf.d/ports.nft", root + "/conf.d/flow.nft"
    files[ports] = files[ports].replace("type inet_service :", "type inet_service")
    group, rate = TASK.metadata["params"]["group"], TASK.metadata["params"]["rate"]
    files[flow] = (
        files[flow]
        .replace(
            "type filter hook input priority filter; policy accept;",
            "type filter hook input priority filter; policy drop;",
        )
        .replace(
            f"    tcp dport @{group} drop\n    tcp dport @{group} limit rate {rate}/second accept\n",
            f"    tcp dport @{group} limit rate {rate}/second accept\n    tcp dport @{group} drop\n",
        )
    )
    return flow, files[flow]


def test_flow_edit_and_comment_handling(tmp_path, monkeypatch):
    root, files = TASK.metadata["root"], dict(TASK.setup_files)
    flow_key, flow = _repair(files)
    assert "# Desk reservation " in flow
    files[root + "/main.nft"] = "# header comment\n" + files[root + "/main.nft"] + "\n# trailing\n"
    files[flow_key] = files[flow_key].replace(
        "    ct state established,related accept\n",
        "    ct state established,related accept # keep this comment\n",
    )
    checks = _run_probe(tmp_path, files, monkeypatch)
    assert checks["nft_parse"] is True and checks["topology"] is True and checks["priority"] is True
    assert all(checks.values())


def test_oracle_controls_and_malformed(tmp_path, monkeypatch):
    oracle = {**TASK.setup_files, **TASK.reference_files}
    checks = _run_probe(tmp_path / "oracle", oracle, monkeypatch)
    assert checks["nft_parse"] is True and all(checks.values())
    assert (
        _run_probe(tmp_path / "starter", dict(TASK.setup_files), monkeypatch)["nft_parse"] is False
    )
    wrong = dict(oracle)
    flow_key = TASK.metadata["root"] + "/conf.d/flow.nft"
    wrong[flow_key] = wrong[flow_key].replace("policy drop", "policy accept")
    bad = _run_probe(tmp_path / "wrong", wrong, monkeypatch)
    assert bad["fail_closed"] is False and bad["nft_parse"] is False
    ports = TASK.metadata["root"] + "/conf.d/ports.nft"
    malformed = {
        **oracle,
        ports: oracle[ports].replace("type inet_service;", "type inet_service :;"),
    }
    broken = _run_probe(tmp_path / "malformed", malformed, monkeypatch)
    assert broken["service_set"] is False and broken["nft_parse"] is False
    syntax = _run_probe(
        tmp_path / "syntax",
        oracle,
        monkeypatch,
        nft_run=lambda *a, **kw: subprocess.CompletedProcess(a, 1, "", "Error: syntax error"),
    )
    assert syntax["nft_parse"] is False
