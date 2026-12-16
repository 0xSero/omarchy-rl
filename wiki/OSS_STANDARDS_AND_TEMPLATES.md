# Shipping environments and recording difficulty

[Release plan](README.md) · [Scoring](REWARDS_AND_VERIFIERS.md) · [Approval ledger](APPROVAL_LEDGER.md)

## What published numbers count

| Published reference | Size and counting unit | What to borrow |
|---|---|---|
| [Terminal-Bench 2.0](https://arxiv.org/abs/2601.11868) | 89 curated terminal tasks | Budget for individual review and executable checks. |
| [OSWorld](https://os-world.github.io/) | 369 computer tasks, 361 if eight Drive tasks are omitted | Specify setup, scoring and any exclusions. |
| [SWE-bench Verified](https://openai.com/index/introducing-swe-bench-verified/) | 500 human-reviewed problems | Review solvability and test fairness independently of model scores. |
| [SWE-smith](https://arxiv.org/html/2504.21798v1) | ≈50,000 synthetic instances from 128 repositories | Amortize environment setup over many distinct faults. |
| [R2E-Gym V1](https://huggingface.co/datasets/R2E-Gym/R2E-Gym-V1) | ≈8,100 train rows in the dataset viewer | Count executable examples separately from source projects. |
| [Prime Intellect Verifiers / Environments Hub](https://docs.primeintellect.ai/verifiers/environments) | Variable by installed environment | Version the package, dataset and rubric together. |
| [OpenEnv](https://huggingface.co/docs/openenv/main/getting_started/environment-builder) | Variable by server and task set | Publish a runnable interface and a reproducible build. |

**Omarchy proposal.** Qualify 59 families from 64 reviews, reserve 40 unique train cases per tier (9,440 total), pair five dev cases per family (295) and freeze 80 independently authored evaluation tasks. The [sizing rationale](README.md#release-target) gives the arithmetic and expansion criteria. Repository, environment package, fixed benchmark task and rollout are different units.

## How environments ship

| Project | Distribution and execution boundary | Implication |
|---|---|---|
| [Harbor tasks](https://docs.harborframework.com/tasks/overview) and [Terminal-Bench 2.0](https://www.tbench.ai/news/announcement-2-0) | A directory per task with `task.toml`, `instruction.md`, typically `environment/Dockerfile`, optional oracle `solution/solve.sh` and `tests/test.sh`. The test writes `/logs/verifier/reward.txt` or labeled `reward.json` in that directory. | Export a fixed episode with a private replay test. The directory can refer to a shared base. |
| [OpenEnv API](https://huggingface.co/docs/openenv/main/reference/core) and [deployment](https://huggingface.co/docs/openenv/main/getting_started/environment-builder) | A Python environment and client SDK, typed Pydantic `Action`, `Observation` and `State`, `reset()`, `step()` and a `state` property, served via FastAPI HTTP/WebSocket. Package `openenv.yaml`, dependencies and `server/Dockerfile`, build an image or push to a Hugging Face Space. | The server owns episode lifecycle. Its container and the isolation boundary for each agent are separate design choices. |
| [Prime Intellect Verifiers](https://docs.primeintellect.ai/verifiers/environments) and [Hub tooling](https://github.com/PrimeIntellect-ai/prime) | Installable Python environment with `pyproject.toml`, README environment card and importable module exporting `load_environment()`. The module can be named after the package, e.g. `my_env.py`. A generic `env.py` needs to be importable through the package entry point. `MultiTurnEnv` manages interaction, `ToolEnv` adds tools, `SandboxEnv` supports sandbox execution and `Rubric` combines scores and monitors. | Use Prime Sandboxes where supported. A custom Docker or Modal integration needs its own lifecycle implementation. A package alone guarantees no isolation. |
| [SWE-bench harness](https://www.swebench.com/SWE-bench/guides/docker_setup/) | Base → dependency environment → instance image. Cache shared layers, then run instance-specific tests. | A separate image tag need not duplicate all bytes. |
| [SWE-smith generation, section 2](https://arxiv.org/html/2504.21798v1) | Build a tested repository image, then generate candidate changes as diffs. [Build artifacts](https://github.com/SWE-bench/SWE-smith-envs) are organized by repository. | Closest fit for many faults on one stable OS version. |
| [R2E-Gym runtime](https://github.com/R2E-Gym/R2E-Gym) | The project documents a Docker image for each executable gym instance and warns about disk consumption. | Budget for image pulls and storage. Do not assume one shared runtime plus a tiny diff for every gym. |

Harbor **0.18.0** was inspected locally. Its [backend enum](https://github.com/harbor-framework/harbor/blob/v0.18.0/src/harbor/models/environment_type.py) includes `docker`, `daytona`, `modal`, `e2b` and `singularity`. The [Singularity backend](https://github.com/harbor-framework/harbor/blob/v0.18.0/src/harbor/environments/singularity/README.md) covers Apptainer. Verify each provider's user, network and mount behavior separately. Support in the backend list still requires a parity test.

## Omarchy packaging

**Design decision.** Maintain one generator and one verifier. Serve interactive episodes through OpenEnv for training and materialize immutable Harbor tasks for external benchmarks. A third, independent artifact carries code, audited data and review records. Do not bake 9,440 full images.

1. **Runtime today.** [SandboxPool](../core/sandbox_pool.py#L76) starts disposable `omarchy-sandbox:4.6` Docker containers with `--network=none`, `--runtime=runc` and no new privileges. PID 1 and trusted supervision run as root. The agent and fixture installation run as `omarchy`. [Preparation](../core/sandbox_pool.py#L174) stores setup output under root-owned `/var/lib/gym-verify` mode `0700` and takes baseline snapshots. Release destroys the used sandbox. Pin the image digest alongside the human-readable tag for a release.
2. **Service today.** [FastAPI routes](../core/server.py#L109) use `POST /episodes/reset` and `POST /episodes/{id}/{step,turn,verify,close}`. Use `step` for legacy JSON and `turn` for the [Pi 1.7.0 bash-only profile](../core/protocol.py#L40), preserving tool-call order, tool results and finish reasons. The [optional OpenEnv adapter](../core/openenv_adapter.py) wraps `step`. It does not expose the Pi turn loop or establish OpenEnv WebSocket compatibility.
3. **Service to ship.** Keep the controller outside the untrusted guest. Wrap Pi turns as typed actions and observations, expose state and close through the OpenEnv server, and keep the existing HTTP bridge for native clients. Replay matching reset, bash, malformed call, stop, timeout and disconnect traces through both clients. Require identical observable results, termination, cleanup and reward. Never expose the Docker socket or verifier inputs to the policy.
4. **Harbor export to build.** Freeze one sanitized prompt and starter per public case. Layer its public fixture onto the pinned base. Before the first action capture the same baseline as native setup. Supply verifier inputs through a trusted, root-only overlay outside the build context. Stop agent processes before grading. Have `tests/test.sh` invoke the same checks, running untrusted project code unprivileged. Emit only the scalar verdict. Fail the trial on infrastructure errors. Compare native and exported controls before certifying a backend. Keep sealed cases and oracles out of public releases.
5. **Artifacts.** Publish a versioned Python wheel and card set with generator commit, image digest, protocol, verifier version, split hashes and audit record. [The exporter](../data_factory/export_hf.py#L369) writes JSONL, checksums and audit proof. Parquet would be a derived format requiring row-equivalence checks and new hashes. Treat `expect_no_mutation`, identities and seeds as controller data even when present in exports. Feed the model only the intended observations. A public dataset cannot serve as sealed evaluation.

**Measure before promising latency.** Treat 0.5–2 seconds as a tentative warm-reset objective only. Record cold pull/build, unpooled start, warm acquire, fixture setup, time to first usable observation and cleanup separately. Report p50/p95 under stated concurrency, failure rate, unique layer bytes and peak writable storage. A warm pool moves work out of the request path.

### Packaging layout

Target layout, with planned additions labeled. Each exported task has its own directory. Keep private evaluation material in a separate access-controlled store.

```text
omarchy-rl/
  pyproject.toml                       planned wheel
  core/                                protocol, pool, firewall, HTTP and adapter
  envs/<category>/<family>.py          generator and verification
  openenv.yaml                         planned OpenEnv manifest
  server/{Dockerfile,app.py}           planned controller service
  harbor/<case>/                       planned fixed-case export
    task.toml
    instruction.md
    environment/Dockerfile
    environment/fixture/
    solution/solve.sh                  optional trusted oracle
    tests/test.sh
  datasets/hf_export/
    train_prompts.jsonl
    val_prompts.jsonl
    anchors_text.jsonl
    sft_clean.jsonl                    optional
    README.md
    checksums.sha256
    audit_proof.json
  wiki/                                manifest, family cards and decisions
```

### Harbor task template

Copy into `task.toml`. This example uses the [installed task schema](https://github.com/harbor-framework/harbor/blob/v0.18.0/src/harbor/models/task/config.py#L790). The time budgets are suggested values. `metadata` is descriptive. Enforce the turn cap in the agent harness. Keep private labels out of the exported instruction.

```toml
schema_version = "1.3"

[task]
name = "omarchy/hypr-config-graph-001"
description = "Check and restore the effective Hyprland profile."

[metadata]
family = "hypr_config_graph"
category = "sysops"
difficulty_tier = "T4"
horizon_turns = 40

[agent]
user = "omarchy"
timeout_sec = 900.0

[verifier]
user = "root"
timeout_sec = 120.0

[environment]
network_mode = "no-network"
```

Render `instruction.md` from the exact [example prompt](TASK_CATALOG_EXISTING.md#hypr_config_graph) for that fixture. Do not send the card or TOML as the user message. The TOML cannot provision the overlay, capture the baseline or implement the verifier.

## Split contract

[TaskInstance](../core/types.py#L14) uses `family:t<tier>:s<seed>`. Record version and digest separately. [Firewall](../core/firewall.py#L104) accepts train seeds ≥100000 and val seeds 10000–99999. The [manifest builder](../data_factory/build_rl_manifests.py#L68) names val rows `dev`. Its round-up helper works in complete family × tier blocks. The proposed five-case panel needs an explicit roster.

1. Reserve disjoint implementation variants, topology and parameter combinations for dev before drawing seeds. Use separate provenance for frozen evaluation. Keep related revisions together.
2. For every generated instance, hash sorted editable paths, contents, modes and link targets. Also normalize cosmetic names and compare fault graphs and expected effects. Check intersections within and across splits. Review ambiguous near matches manually. Distinct seeds alone do not qualify.
3. Run the pinned firewall over complete instances including setup and references. Check target lineage separately. Store the split roster, exclusion digest and collision report with the release. Reject unresolved overlap. Never pass dev or sealed feedback to the live sampler.

## Difficulty

**Omarchy convention.** [Terminal-Bench](https://arxiv.org/abs/2601.11868) curates difficult real workflows, [SWE-bench Verified](https://openai.com/index/introducing-swe-bench-verified/) asks experts for time estimates, and [ScaleRL](https://arxiv.org/abs/2510.13786) studies measured validation performance against compute. The T/E labels and thresholds below are our synthesis. No shared upstream taxonomy is assumed.

### Axis A · structural prior

Estimate the shortest reasonable inspect → act → confirm path using normal tool calls. Count causal dependencies, even when a model batches shell commands. Turn estimates are planning guides, never reward conditions.

| Tier | Fault depth and indirection | Coupling and noise | Expected minimum tool turns |
|---|---|---|---:|
| T0 / Healthy | No defect, check effective state | Same surrounding files and decoys as the paired tier | 1–2 read-only |
| T1 | One local defect, direct lookup | One file, little noise | 2–3 |
| T2 | Two interacting facts or one override hop | Producer plus consumer, one plausible decoy | 4–5 |
| T3 | Multiple dependencies or ≥2 hops | Cross-file ordering, fallback or stale evidence | 6–8 |
| T4 | Compound failure with independent residual faults | Several stages, misleading defaults and preservation constraints | 9+ |

T0 is a **flag**, never an argument to the 1–4 generator. Keep the underlying tier and private health label. If turn counts and structure disagree, record the structural reason and measure actual turns separately.

### Axis B · measured band

Calibrate each family × tier × health stratum on fresh train-only seeds. Record model and adapter hashes, protocol, sampler, turn/token budgets, date, seed roster, attempts, k, excluded errors and uncertainty. Use complete groups with k = 8 for this example. Apply the reliability checks first, then use the rows below. Keep `pending` for missing or insufficient evidence.

| Band | Reproducible rule | Response |
|---|---|---|
| E4 · invalid | Failed oracle, leakage, unreliable grading or unusable run | Quarantine. A missing measurement alone stays pending. |
| E3 · hard | Target (e.g. 1.7B) pass@8 = 0 and stronger teacher pass@8 > 0 on matched cases | Simplify or demonstrate on train only. If both fail, inspect before labeling. |
| E0 · trivial | pass@1 > 0.80 | Retain a regression sample. |
| E1 · easy | 0.40 ≤ pass@1 ≤ 0.80 | Increase tier if consistently solved. |
| E2 · frontier candidate | 0 < pass@1 < 0.40, especially 0.05–0.40 | Prefer mixed groups. Recheck sparse successes below 0.05. |

**The observed pass@k decides sampling.** Target `0 < pass@k ≤ 0.75` even within E2. For example, one win in each of eight groups of eight gives pass@1 = 12.5% and pass@8 = 100%. This illustrative E2 cell should move up a tier. Never compare different k as equal. [Curriculum](../trainer/curriculum.py#L74) uses an eight-group rolling window by default, steps down on a failed group and up above 0.75 on a full window. Window length and attempts per group are independent. [Scoring](REWARDS_AND_VERIFIERS.md) explains incomplete groups and denominator differences.

## Task card template

Copy this internal card, replace example values and link the exact prompt, fault matrix and evidence. The ID, anchor and review recommendation come from [the catalog](TASK_CATALOG_EXISTING.md#hypr_config_graph). Version and budgets illustrate the proposed schema. `timeout_s` is total agent wall time, separate from the per-command limit.

```markdown
---
id: hypr_config_graph
version: "0.1.0"
category: sysops
omarchy_anchor: /usr/share/omarchy/config/hypr/hyprland.lua
difficulty_tier: [T1, T2, T3, T4]
empirical_band: pending
restraint_rate: 0.20
horizon_turns: 40
timeout_s: 900
split_policy: disjoint_implementations_v1
firewall_sha: "2dc1d1cfa1792ebdef6b788e8482355bb700602edf547eab674d3dbf9aa7b4a0"
review_status: keep
approval_status: pending
---

# Hyprland profile graph

**Objective** Restore the effective bindings, outputs and workspace rules.
**Prompt and scope** Link the rendered prompt and allowed paths for each fixture.
**State** List included modules, precedence, decoys and immutable files.
**Faults** Specify T1 through T4 and a matched healthy draw.
**Oracle** Check load count, effective behavior, parser acceptance and preservation.
**Negatives** Omit each repair, load fallback last, change a protected file.
**Evidence** Link versioned controls, split audit, calibration and decision.
```

Map `id` to manifest `id`, `difficulty_tier` to `tiers`, `review_status` to `review.recommendation` and `approval_status` to `approval`. Use `pending / approved / rejected / edit` for human decisions. Record empirical bands per calibration cell once measured. Re-pin `firewall_sha` from [the exclusion manifest](../core/eval_exclusion_manifest.json) after review. This proposed card schema extends the fields in [tasks_manifest.json](tasks_manifest.json) without modifying it.
