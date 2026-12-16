# Omarchy-RL design history

> This wiki records an earlier planning review. The [current training release](../README.md) includes 50 families. The proposal counts, audit findings and approval states below refer to that review. The evaluation suite is maintained separately.

**Aim for 59 qualified families, 9,440 distinct training instances, 295 paired development cases and 80 sealed evaluation tasks.** These are release targets. The [manifest](tasks_manifest.json) contains 34 existing families and 30 designs. All 64 await a human decision.

[Review and approve each family](APPROVAL_LEDGER.md) · [Existing cards](TASK_CATALOG_EXISTING.md) · [Proposed cards](TASK_CATALOG_PROPOSED.md) · [Repository anchors and audit](OMARCHY_REPO_GROUNDING.md) · [Packaging and task templates](OSS_STANDARDS_AND_TEMPLATES.md) · [Scoring and evidence](REWARDS_AND_VERIFIERS.md)

## Release target

A **family** is a generator with a behavioral contract, faults and verifier. A **seeded instance** fixes one starting state and objective at a tier. An **attempt** is one policy trajectory on it. Eight attempts on the same instance add one group to pass@8 and one instance to coverage. A **benchmark** is a separately frozen set of cases with fixed scoring and budgets.

| Use | Planning range | First release | Selection rule |
|---|---:|---:|---|
| Family library | 50–65 | 59 | 30 keep + 16 refined + 13 repaired revisions. Require approval and executable controls for each. |
| On-policy training | 5,000–25,000+ | 59 × 4 tiers × 40 = **9,440** | Per tier target 32 broken and 8 healthy, selected deterministically after deduplication. Re-sample policy attempts on current weights. |
| Paired dev | 150–300 | 59 × 5 = **295** | One repair per tier plus one healthy case per family, rotating its tier. Freeze the same cases for both arms. |
| Frozen transfer | 50–100 | **80** | Curate real maintenance problems with independent provenance, including healthy requests. Keep prompts, solutions and grades outside training and dev. |

**Why 59?** Start with 16 existing keepers, qualify the 30 proposals after implementation and fix 13 of the 17 revisions. Defer the four composed families until their starter implementations are split cleanly. Hold `restraint_triage_gym` until its shortcut is removed. All four corrected cascades would bring the total to 63. Keep fewer if controls fail. The [audit](OMARCHY_REPO_GROUNDING.md#findings-that-affect-training-decisions) explains why historical control counts cannot certify this release.

**Sampler update.** The [curriculum](../trainer/curriculum.py) now draws healthy instances across the selected families. The [rollout engine](../trainer/async_grpo_engine.py) preserves that choice during refills.

## What counts as enough

| Published reference | Size and counting unit | What to borrow |
|---|---|---|
| [Terminal-Bench 2.0](https://arxiv.org/abs/2601.11868) | 89 curated terminal tasks | Budget for individual review and executable checks. |
| [OSWorld](https://os-world.github.io/) | 369 computer tasks, 361 if eight Drive tasks are omitted | Specify setup, scoring and any exclusions. |
| [SWE-bench Verified](https://openai.com/index/introducing-swe-bench-verified/) | 500 human-reviewed problems | Review solvability and test fairness independently of model scores. |
| [SWE-smith](https://arxiv.org/html/2504.21798v1) | ≈50,000 synthetic instances from 128 repositories | Amortize environment setup over many distinct faults. |
| [R2E-Gym V1](https://huggingface.co/datasets/R2E-Gym/R2E-Gym-V1) | ≈8,100 train rows in the dataset viewer | Count executable examples separately from source projects. |
| [Prime Intellect Verifiers / Environments Hub](https://docs.primeintellect.ai/verifiers/environments) | Variable by installed environment | Version the package, dataset and rubric together. |
| [OpenEnv](https://huggingface.co/docs/openenv/main/getting_started/environment-builder) | Variable by server and task set | Publish a runnable interface and a reproducible build. |

The first three rows describe evaluation breadth. The next two describe training volume. The last two specify distribution mechanisms. None establishes a universal optimum for Omarchy. Even a curated suite needs maintenance, as the [Terminal-Bench 2.1 corrections](https://www.tbench.ai/news/terminal-bench-2-1) illustrate.

- **Prioritize distinct decisions.** At a fixed 9,440-instance budget, 200 families allow about 12 cases per tier versus 40 here. Spend that capacity on distinct precedence rules, fault combinations, hidden inputs, preservation and no-write cases. Admit another family when it tests a new decision and a distinct failure mode. Recolored fixtures and shuffled filenames add no coverage.
- **Count after splitting.** Partition implementation variants, dependency graphs and fault combinations before assigning seeds. Compare canonical editable states and expected behavior across splits, then review related solutions manually. Reject collisions even with different seeds. Count a shortfall if a generator cannot produce the quota. Never fill it with aliases. See the [split contract](OSS_STANDARDS_AND_TEMPLATES.md#split-contract).
- **Train where outcomes vary.** For GRPO, CISPO or DAPO, target rolling train-only `0 < pass@k ≤ 0.75` before filtering. Require both a success and a failure in each retained group. Report the fraction of groups retained. A constantly failed group gives no relative signal, and constantly solved groups waste sampling. Review zero-success cells with a stronger teacher. [Calibrate by model and tier](OSS_STANDARDS_AND_TEMPLATES.md#difficulty).
- **Expand on evidence.** Begin within 6,000–12,000 unique train cases. Grow toward 25,000+ only if deduplicated coverage, mixed groups per rollout budget and paired dev performance justify it. If natural stops collapse, investigate the rollout budget and protocol before generating more tasks.

## Evaluation cadence

A **10–20 minute** paired check is a throughput target. At one attempt per arm, 295 pairs require 590 attempts, roughly 30–59 completed attempts/minute, before overhead. The historical baseline reports 170 dev tasks plus anchor evaluation in 12m33s for one arm. It does not establish that speed for 295 pairs. Time the complete gate. Reuse an immutable baseline only when every run input matches. A smaller stratified screen can guide iteration but cannot replace the full paired gate.

Use dev for checkpoint decisions. Open the sealed set only for a preselected release candidate against its pinned baseline, once per declared comparison. Report paired gains, losses and uncertainty. Repeated tuning on its results would turn it into another dev set. Retire exposed cases before claiming fresh transfer.

## Shipping and scoring decision

Share one pinned `omarchy-sandbox:4.6` image across disposable episodes. Offer a typed OpenEnv service for training and export fixed cases as Harbor directories for external replay. Distribute versioned Python code, audited data and cards together. [Current components and missing adapters](OSS_STANDARDS_AND_TEMPLATES.md#omarchy-packaging) are listed separately.

Use **one binary terminal score** for training and evaluation. Require complete behavior and preservation, with verified no-write behavior and an accurate diagnosis on healthy cases. Keep subchecks private and use them for debugging. [Scoring rules](REWARDS_AND_VERIFIERS.md) distinguish current implementation from the proposed promotion requirements.
