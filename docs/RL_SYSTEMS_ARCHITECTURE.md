# Omarchy 4.6.0-1 agent RL on two 96 GB SM120 cards

**Qualify LFM3 first.** Give a dedicated SGLang worker one card and a native Transformers + PEFT learner the other. Run the gym on CPU. Keep inference continuous across independent sandbox steps, but drain each batch before changing weights. This lets us isolate token parity, reward quality and adapter publication before accepting any stale data. All card assignments below are proposed for a future exclusive allocation. This build used no GPUs.

Start from the clean base and compare against it through the deployed pi harness. The historical training survey reports opposite regressions after tuning. Inkling stopped using bash and fell from 72/80 to 0. Qwen and LFM called more tools and fell from 73 to 56 and 22 to 4 respectively. A higher training reward cannot resolve this trade-off. Keep the original artifacts and score correct action **and** correct inaction separately.

## What was actually available

On 15 December 2026 both images were inspected on the configured Docker host with ephemeral read-only runc containers, no network, no host mounts, no capabilities, one CPU, 2 GiB and `NVIDIA_VISIBLE_DEVICES=void`. Both had no `/dev/nvidia*`. Image IDs below are local content IDs, abbreviated.

| Image | Observed packages and source | Consequence |
|---|---|---|
| `lmsysorg/sglang:nightly-dev-cu13-20261205-bba82113` · `489d5d2323ea` | SGLang 0.0.0.dev1+gbba821131, torch 2.14.1+cu130, Transformers 5.19.0, PEFT 0.18.1. Found `Inkling2LoopForConditionalGeneration` in `srt/models/inkling2.py` and `Lfm3ForCausalLM` in `srt/models/lfm3.py`. Found Qwen4 CLI recipes and `Qwen4ExpForConditionalGeneration`, no exact Qwen4Moe class in SRT. | Check checkpoint architecture and weight mapping. A recipe for B300 does not prove a 35B SM120 run. |
| `omarchy-train:trl120` · `1104e0e85a80` | TRL 1.20.0, torch 2.13.0+cu130, Transformers 5.26.0, PEFT 0.22.0, Accelerate 1.15.0, vLLM 0.31.1.dev0+g6e517b15.dsv41sm120. All three requested HF classes imported on CPU. TRL includes `experimental/async_grpo/openenv_harness.py`. The async trainer uses `AsyncVLLMClient`. | Use this image for native forward/backward. No verified serving or hot-load path follows from those imports. |

The package probes did not find Slime, Megatron Core, Ray, Harbor or openenv-core distributions in either image. Build a separate pinned Slime environment if needed. Avoid combining the images' torch installations. The shipped SGLang HTTP server implements `/generate`, `/load_lora_adapter`, `/unload_lora_adapter` and `/update_weights_from_distributed`. Its `srt/utils/weight_versions.py` includes per-span versions, which the client checks alongside the terminal version when supplied.

## Choosing the training stack

| Stack | What it supplies | Fit and remaining work |
|---|---|---|
| [Slime hooks](https://thudm.github.io/slime/get_started/customization.html) and [scheduling](https://thudm.github.io/slime/advanced/rollout-scheduling.html) | SGLang routing, async custom generation and reward, response masks, dynamic group filtering, partial and asynchronous scheduling. | Good if Megatron supports the exact architecture. [FSDP was removed](https://github.com/THUDM/slime/releases). Porting loop, conv, expert and weight mapping is a substantial cost. Disable partial episodes until the mutable sandbox can be checkpointed and resumed coherently. |
| [verl AgentLoop](https://verl.readthedocs.io/en/latest/start/agentic_rl.html) and [SGLang](https://verl.readthedocs.io/en/latest/workers/sglang_worker.html) | HybridEngine resource sharing, FSDP/Megatron, async SGLang or vLLM and response masks. | Best framework alternative for a colocated wake/sleep experiment. Wrap reset/step/close in an agent loop and check adapter updates, recurrent state and KV invalidation. Ray overhead matters on two devices. |
| [SkyRL](https://docs.skyrl.ai/docs/tutorials/fully_async) and [Harbor precedent](https://github.com/open-thoughts/OpenThoughts-Agent/blob/main/docs/RL_PIPELINE.md) | Generator interface, multi-turn environments and in-flight updates. Harbor can own terminal trials. | Strong choice to compare external agents. Keep this gym's private verifier, avoid nested containers and record the precise policy that produced each action. |
| [Prime-RL](https://github.com/PrimeIntellect-ai/prime-rl/blob/main/docs/algorithms.md) and [Verifiers](https://github.com/PrimeIntellect-ai/verifiers) | Separate orchestration, inference, training and reusable environment/rubric interfaces. Async off-policy correction and configurable advantage/loss recipes. | Useful for an environment hub. Wrap the HTTP session as per-rollout state. Validate installed GRPO/CISPO settings and backend support before expanding the service count. |
| [AReaL](https://arxiv.org/abs/2505.24298) | Decoupled workers, explicit staleness control and stale-aware policy updates. | Borrow its bounded queue after measuring stragglers. Reject mixed versions within a task. On two cards, first prove that overlap saves more time than updates and replay cost. |
| [TRL AsyncGRPO](https://huggingface.co/docs/trl/async_grpo_trainer) and [OpenEnv](https://huggingface.co/docs/trl/en/openenv) | Lightweight HF/PEFT trainer and a [tagged Harbor recipe](https://github.com/huggingface/trl/tree/v1.20.0/examples/async_grpo_harbor) for capture from an installed harness. | Best route for pi parity with a qualified vLLM model. FSDP2 is useful with multiple learner ranks. Capture from SGLang alone cannot implement vLLM weight sync. The native bridge below supplies a separate SGLang path. |

### Why four attempts took about 206 seconds

The supplied timing is a baseline, not a profile. The earlier sampler already batches four copies and caches the prefix state across decode steps. It prefills duplicate rows, drives each next-token forward in Python, casts logits to FP32, computes full-vocabulary softmax and multinomial, and calls `.tolist()` twice per token step. Those device-to-host reads synchronize execution. Finished rows continue through forward until the slowest row ends. Verification waits for the entire group and the same policy switches between sampling and training. The sample timer excludes the subsequent judge and learner. Measure prefill, decode, synchronization and tail waste separately before attributing a fraction of 206 s to any one cause.

**10–30× is a target.** The baseline is 0.0194 attempts/s. Require 0.194–0.583 attempts/s, or 20.6–6.87 seconds per four attempts in steady state. Compare at equal model revision, request tokens, output budget, natural stops, precision, temperature and verifier. Also report single-group latency. Throughput over many groups can improve while one group remains slow. For a group of T generated tokens, the target requires T/20.6 to T/6.87 aggregate decode tokens/s before overhead.

1. GPU 0 serves one BF16 replica at TP1. Use continuous batching, prefix reuse when supported by the model, and no speculative decoding during parity tests. Sweep 4, 8, 16 and 32 independent sessions subject to sandbox capacity. Different attempts share a task seed and have separate sandboxes and stochastic samples. Overlap CPU reset, tool waits and verification with other requests.
2. GPU 1 holds one HF policy with narrow LoRA and a frozen reference obtained by disabling that adapter. One rank gains no memory sharding from FSDP. Keep one unpadded trajectory in backward at a time. Gather logits only at causal predecessors of actions. Scale from 8K to 16K then 32K only after measuring peak allocated and reserved memory, backward and reload. The 503 GiB host can hold snapshots and CPU workers, but cannot substitute for measured device capacity.
3. At a batch barrier, finish or discard old requests, update once and save the adapter into a fresh shared path. Load by unique name via HTTP, require success, request that name on every subsequent turn and release the previous name. Confirm changed canary logits and a rollback to base before authorizing a multi-step campaign. A revision string is insufficient evidence of an applied adapter. For a future full-weight backend, initialize a separate NCCL update group, have the server prepare named shapes/dtypes via its distributed update endpoint, broadcast matching tensors in order, flush caches and verify a new version before reopening admission. Native code implements the LoRA path only.
4. If one device cannot fit, phase-separate rollout and two-rank FSDP2 training with verified release/wake, reload and cache flush. For future asynchronous learning, bound the ready queue to one batch and staleness to one approved revision, preserve per-token behavior logprobs and discard excessively stale groups. Current native learning stays at age zero and overlaps **episodes**, not optimizer steps.
5. Compare at least 30 timed groups per arm after warmup. Export p50/p95 reset, TTFT, decode, tool, verify, backward and reload times, action tokens/s, completion lengths, GPU peaks, rejected groups, timeouts, solved tasks/hour and accepted mixed groups/hour. Count all refill work. Tune engine concurrency first and pool size second. Stop increasing either when accepted groups/hour plateaus, errors rise or held-out behavior slips.

## Objective and retention recipe

Use `trainer/configs/omarchy_rl_config.yaml` for the native pilot. Each update requests four groups of four attempts. Use binary terminal reward, an eight-turn cap, 1,024 total action tokens, temperature 1 and unrestricted sampling. No credit for truncated or malformed calls. HTTP failures abort collection. The server verifies submit and protects integrity and preservation. Never copy setup files, verifier metadata, reference answers or private diagnostics into a prompt.

- **Split first.** Train seeds start at 100,000. Dev uses 10,000–99,999 with a separate server configured for `val`. Eval stays external. The server's exclusion firewall remains mandatory. Allocate disjoint seed ranges across processes and restarts. Anchor token rows require external provenance and deduplication against held-out content as well as a train seed. A numeric namespace alone cannot establish semantic isolation.
- **Curriculum.** Track rolling pass@4 as the fraction of eight completed groups with at least one full success, before filtering. Above 0.75 move up one tier, cap at four. On 0/4 drop one tier, floor at one. Replace dead floor tasks with fresh seeds. Reserve one true no-write task using the generator flag because the restraint family also contains repairs. Refill constant groups by category for at most eight rounds. Skip the update if no qualifying batch exists. Never estimate skill from accepted groups alone.
- **TITO.** Tokenize the initial public request once. Append the sampled IDs and behavior logprobs from SGLang, then only the newly encoded observation and next-action cue. Send the exact concatenated prefix back. For actions A A, observation O O O, action A the suffix mask is `1 1 0 0 0 1`. Zero logprob placeholders never enter the ratio or KL. Score token i from logits at i−1. This eliminates re-tokenization drift. Recurrent state, template, numerical kernels, stop tokens, sampling and weight synchronization can still disagree.
- **Dr.GRPO** uses [centered advantages](https://arxiv.org/abs/2503.20783) A = reward − group mean, without standard deviation scaling. Divide the sum by the fixed batch capacity 16 × 1,024. This removes inverse response-length weighting. Longer samples still supply more tokens.
- **DAPO** uses [dynamic sampling and clip-higher](https://arxiv.org/abs/2503.14476). Retain only mixed binary groups with 0 < mean < 1. Use r = exp(policy logprob − behavior logprob) and maximize min(r A, clip(r, 0.8, 1.28) A). Normalize by total selected batch tokens. The native Dr.GRPO arm also uses asymmetric bounds. These are local combinations, not reproductions of every paper setting.
- **CISPO** replaces the PPO surrogate with [detached clipped importance weighting](https://arxiv.org/abs/2506.13585). Maximize stopgrad(min(r, 1.28)) A log π over the same token denominator. This keeps gradients on clipped actions. Track ratio mean, maximum absolute log ratio and clip fraction. Abort before stepping if any action has absolute log ratio above 0.5 in the age-zero pilot. Calibrate this proposed bound on paired no-update runs.
- **Retention.** Add 0.02 × (exp(d) − 1 − d), d = reference logprob − policy logprob, on action positions. This sampled KL proxy is distinct from full-vocabulary retention measurement. Add 0.15 × mean completion cross-entropy on one fresh, verified general anchor per update. Cycle general chat, code/build and direct answers that require no tool. This is a loss coefficient, not a measured token fraction. Rank and alpha 8, AdamW LR 1e−6, weight decay zero, norm clip 1, dropout off. Compare fixed-budget arms changing one variable at a time.
- **Release.** Evaluate step zero, a zero-adapter reload and each candidate on the same dev panel through pi. Record paired outcomes, unwanted writes/calls, missed necessary calls, task preservation, builder checks, natural stops, tool counts, general accuracy and full-vocabulary KL(base‖candidate). Predeclare tolerance from repeated clean runs. Require no new integrity or unwanted-mutation failures, no loss beyond base variability, a repeated gain on fresh tasks and a second seed. Treat incomplete checks as unknown. Only then run sealed external evaluation once. Keep base if gates fail. No optimizer guarantees retention.

## Integration and launch

Run from the gym root with Python 3.11+, torch, httpx and PyYAML. Tests additionally use pytest and FastAPI with Pydantic 2. A separate local server process owns the Docker pool. Keep the environment and inference APIs private and inaccessible from the sandbox. Never point synchronization requests at a shared serving endpoint.

### Native pilot

Use the config key matching the checkpoint. The learner expands each anchored regular expression to full Linear module names and checks adapter count. Inspect the printed list before accepting a run.

| Config key | HF class and trainable targets | Initial limit and qualification |
|---|---|---|
| `LFM3-1.7B` | `Lfm3ForCausalLM`, attention Q/V only | 16 episodes. Preserve convolution blocks and compare prefills and cached post-tool turns. |
| `Inkling-2-Mini` | `Inkling2LoopForConditionalGeneration`, Q/V inner linear layers 20–23 | 8 episodes. Keep native logit softcap, freeze loop gates, router, experts and vision. Verify tokenizer, reasoning channels, natural terminators and LoRA module mapping. |
| `Qwen4-35B-A3B` | `Qwen4MoeForConditionalGeneration`, language attention Q/V only | 4 episodes. Freeze MTP, router and all experts. 35B BF16 parameters occupy about 65.2 GiB before activations and KV. Active 3B describes compute. Block until exact serving and memory feasibility are established. |

These are commands for a **future isolated allocation**. Run the first command on the CPU sandbox host. Run the next two in their respective images with only the assigned card visible to each, identical read-only checkpoint mounts, identical shared output paths and private loopback connectivity. The engine example targets LFM3. Check how that architecture maps Q/V to fused modules when enabling LoRA.

```bash
python3 -m uvicorn core.server:app --host 127.0.0.1 --port 8088 --workers 1

python3 -m sglang.launch_server --model-path /model --host 127.0.0.1 --port 30000 \
  --tp 1 --dtype bfloat16 --context-length 8192 --mem-fraction-static 0.78 \
  --enable-lora --max-lora-rank 8 --lora-target-modules qkv_proj

python3 -m trainer.native --model LFM3-1.7B --checkpoint /model --device cuda:0 \
  --anchors /data/train-anchors.jsonl --output /shared/lfm3-pilot-001 --steps 1
```

Supply one independently approved anchor per step in JSONL with `split="train"`, integer `seed`, `prompt_ids` and `completion_ids` from the exact tokenizer. The latter is a complete target assistant span including its terminator. Keep this data separate from eval. The first step samples the clean base and writes an adapter and metrics. For more than one step, only intermediate snapshots are registered for subsequent sampling. No automatic promotion, final deployment or optimizer resume occurs. Use a fresh output directory and explicit fresh `--start-seed` for another run. Native HTTP mode uses the gym's JSON tool protocol. An example action is `{"name":"bash","arguments":{"command":"pwd"}}`. On reset, only observation and schema enter the initial template. Later observations are plain JSON-escaped text cues. This is a controlled gym policy. Verify transfer separately with the actual pi template, reasoning mode, parser and tools. If that harness rewrites history, capture independent turn prefixes via OpenEnv.

### Slime path

The hook interfaces follow [Slime 8ec3d9ed](https://github.com/THUDM/slime/blob/8ec3d9edd9d19ac08e989770dad502f9e3d4db89/slime/rollout/sglang_rollout.py) and its [Sample contract](https://github.com/THUDM/slime/blob/8ec3d9edd9d19ac08e989770dad502f9e3d4db89/slime/utils/types.py). Install the gym root on every Ray worker's Python path. Forward `OMARCHY_ENV_URL` to workers. For dev only, provide a separate `OMARCHY_DEV_URL` pointing to an `OMARCHY_SPLIT=val` server and use metadata split `dev`.

1. Supply a train-only JSONL data source. A valid row is `{"prompt":"gym","label":"","metadata":{"env_family":"restraint_triage_gym","tier":1,"seed":100000,"split":"train"}}`. Generate task metadata from `Curriculum.batch(4)` via `dataclasses.asdict`. Include fresh replacements and enough true restraint rows. Do not copy prompts or private solution data from held-out tasks. Slime duplicates each row four times. Its default static data source does not feed outcomes back to the native tier scheduler.
2. The script selects `trainer.slime_adapter.generate_episode` for each attempt. It calls `POST /episodes/reset`, alternates router `/generate` and `POST /episodes/{id}/step`, and closes in a finally block. Terminal step already invokes private verification. `compute_reward` consumes the scalar captured there. It never trusts a model claim or tries to verify a closed episode. The prompt plus suffix goes in `sample.tokens`. Only the suffix contributes to `response_length`, `loss_mask` and `rollout_log_probs`.
3. Slime uses `keep_mixed` to reject constant groups and `require_restraint` to fail closed if the selected batch lacks a genuine no-write row. Use bounded job time because Slime's outer dynamic sampler can keep requesting groups. Partial replay is disabled and request cancellation closes old sessions. The provided Slime flags select token-level PPO with GRPO centering and KL. Use native for the explicit general-anchor loss, bounded refill and adaptive tier updates.
4. Print the resolved arguments safely with `bash trainer/configs/slime_omarchy_2x96gb.sh`. A launch additionally requires an existing isolated Ray allocation, a tested Megatron architecture script defining the Bash array `MODEL_ARGS`, converted reference weights, parity of HF ↔ Megatron ↔ SGLang logits, and a memory-qualified optimizer plan. Supply model-specific adapter or freezing flags to match the allowlist. Do not assume a full-parameter 35B optimizer fits. The script leaves physical placement to Ray.

```bash
SLIME_ROOT=/slime MODEL_ARGS_FILE=/qualified/architecture.sh HF_CHECKPOINT=/model \
  MEGATRON_REF=/ref PROMPTS=/data/train.jsonl OUTPUT=/shared/slime-pilot-001 \
  bash trainer/configs/slime_omarchy_2x96gb.sh --launch
```

### Validation boundary

```bash
CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 python3 -B -m pytest -p no:cacheprovider -q trainer/test_trainer.py
bash -n trainer/configs/slime_omarchy_2x96gb.sh
shellcheck trainer/configs/slime_omarchy_2x96gb.sh
```

The tests cover actual FastAPI reset, step, terminal verification, close and train/dev rejection with a sandbox double, mocked SGLang and Slime calls, concurrent sessions, cancellation/error cleanup, policy-version checks, mixed-group refill, true restraint, causal gradients and KL. In the trainer image, `python3 -B -c 'from trainer.test_trainer import check_lfm3; check_lfm3()'` additionally builds a tiny random three-layer LFM3, reloads it and performs a CPU PEFT update. Use a writable temporary directory for this check. These tests do not establish full-model fit, deployed pi equivalence, real SGLang sampling, Slime execution, GPU speed or retained capability.
