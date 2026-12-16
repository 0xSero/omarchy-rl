# Omarchy gym data factory

Run from the gym root with Python 3.11+ and the trainer test dependencies. The collector uses the sandbox pool. Tokenization and audit require SSH to `OMARCHY_HOST` (default `localhost`) and tokenizer files on that host. Set `OMARCHY_LFM3_DIR`, `OMARCHY_INKLING2_DIR` and `OMARCHY_QWEN4_DIR` to override the defaults under `/models`. Neither operation loads model weights.

```bash
export PYTHONDONTWRITEBYTECODE=1
python3 -m data_factory.build_rl_manifests
python3 -m data_factory.build_general_anchors
python3 -m data_factory.tokenize_anchors
python3 -m data_factory.collect_verified_trajectories --trajectories-per-family 12 --workers 5
python3 -m data_factory.audit_datasets
python3 -m pytest -p no:cacheprovider -q tests/test_data_factory.py
```

Generated JSONL files are replaced individually after successful generation. Rerun the audit after any change. It rejects missing and unknown files, regenerated task mismatches, bad tool transcripts, failed receipts, seed reuse, stale token IDs and oversized examples. It checks recorded receipts against the generated fixtures. Recollect to rerun live verification.

## Training boundaries

* Slime reads prompt, label and metadata. The metadata is exactly a trainer.curriculum.Task. The validation server and firewall use val, while the trainer uses dev. Keep the top-level expect_no_mutation flag out of model input. The manifest builder targets 20% healthy draws in each family. The trainer reserves one healthy group per batch across the selected families.
* The expert uses procedural references to produce edits. Only public tool calls and observations enter messages. The alternate actions list contains one native JSON object per step. Pair actions with tool messages in order. Never feed execution receipts or the restraint flag to the policy. Recovery has four calls because verification and submission are separate tools.
* The trajectory SHA-256 covers the sorted JSON object excluding sha256, using Python json.dumps defaults. The separate task_sha256 covers the full generated task, including private fixture inputs. Dataset hashes cover file bytes.
* Native length histograms use the rollout instruction, original chat template, JSON actions with one EOS each, and observation cues between actions. These are expert sequence lengths, not model generation measurements.
* The tokenized files are alternate encodings of the same text examples. Each prompt is the exact generation prefix. The target ends at the first natural EOS in the full templated assistant span. The audit checks each encoding against the firewalled text.
