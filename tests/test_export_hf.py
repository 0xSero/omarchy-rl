"""Local HF staging exporter tests. CPU-only, no Docker or upload."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.firewall import PIN
from core.registry import discover_envs
from core.types import TaskInstance
from data_factory.build_general_anchors import anchors
from data_factory.build_rl_manifests import manifest
from data_factory.export_hf import export, sha256_file, verify_checksums


def copy_partial(data_dir):
    data_dir.mkdir(parents=True, exist_ok=True)
    registry = discover_envs()
    count = sum(len(g.supported_tiers) for g in registry.values())
    for split in ("train", "val"):
        row = next(manifest(registry, split, count))
        (data_dir / f"rl_prompts_{split}.jsonl").write_text(json.dumps(row) + "\n")
    (data_dir / "general_anchors_text.jsonl").write_text(json.dumps(next(anchors())) + "\n")


def test_dry_run_and_staging_export(tmp_path):
    data_dir = tmp_path / "source"
    out_dir = tmp_path / "hf_export"
    copy_partial(data_dir)
    dry = export(out_dir, data_dir, dry_run=True)
    assert dry["dry_run"] is True
    assert dry["row_counts"] == {
        "train_prompts.jsonl": 1,
        "val_prompts.jsonl": 1,
        "anchors_text.jsonl": 1,
    }
    assert not out_dir.exists()

    report = export(out_dir, data_dir)
    assert report["firewall"]["all_passed"] is True
    assert report["firewall"]["manifest_sha256"] == PIN
    assert report["firewall"]["checked_rows"] == 3
    expected = {
        "train_prompts.jsonl",
        "val_prompts.jsonl",
        "anchors_text.jsonl",
        "README.md",
        "audit_proof.json",
        "checksums.sha256",
    }
    assert {p.name for p in out_dir.iterdir()} == expected
    assert not (out_dir / "sft_clean.jsonl").exists()
    proof = json.loads((out_dir / "audit_proof.json").read_text())
    assert proof["schema"] == "omarchy.hf_export.audit.v1"
    assert proof["skipped"][0]["name"] == "sft_clean.jsonl"
    assert proof["discovered_families"] == len(discover_envs())
    assert set(proof["family_names"]) >= {"locale_availability_guard", "cpu_allowlist_migration"}
    for name in ("train_prompts.jsonl", "val_prompts.jsonl", "anchors_text.jsonl", "README.md"):
        assert proof["files"][name]["sha256"] == sha256_file(out_dir / name)
    card = (out_dir / "README.md").read_text()
    assert PIN in card and "openenv" in card.lower()
    assert "locale_availability_guard" in card and "cpu_allowlist_migration" in card
    assert proof["row_counts"]["anchors_text.jsonl"] == 1

    checked = verify_checksums(out_dir)
    assert set(checked) == {
        "train_prompts.jsonl",
        "val_prompts.jsonl",
        "anchors_text.jsonl",
        "README.md",
        "audit_proof.json",
    }
    with pytest.raises(ValueError, match="checksum mismatch"):
        with (out_dir / "train_prompts.jsonl").open("a") as stream:
            stream.write("{}\n")
        verify_checksums(out_dir)
    with pytest.raises(ValueError, match="malformed checksum"):
        (out_dir / "checksums.sha256").write_text("bad-line\n")
        verify_checksums(out_dir)


class BadGenerator:
    env_family = "dummy_bad"
    supported_tiers = (1,)
    description = "Synthetic generator that always emits an evaluation marker."

    def generate(self, seed, tier=1):
        prompt = "Check the omarchy-github-eval integration fixture."
        return TaskInstance(
            self.env_family,
            seed,
            tier,
            f"{self.env_family}:t{tier}:s{seed}",
            prompt,
            metadata={"split": "train"},
        )


def test_firewall_fail_closed_rejects_contaminated_row(tmp_path):
    data_dir = tmp_path / "source"
    out_dir = tmp_path / "hf_export"
    data_dir.mkdir()
    generator = BadGenerator()
    row = {
        "prompt": generator.generate(100000, 1).prompt,
        "label": "",
        "metadata": {"env_family": "dummy_bad", "tier": 1, "seed": 100000, "split": "train"},
        "expect_no_mutation": False,
    }
    (data_dir / "rl_prompts_train.jsonl").write_text(json.dumps(row) + "\n")
    with pytest.raises(ValueError, match="firewall rejected row.*evaluation_identifier"):
        export(out_dir, data_dir, registry={"dummy_bad": generator})
    assert not out_dir.exists()
    assert not list(tmp_path.glob(".hf_export.*"))
