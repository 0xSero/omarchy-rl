#!/usr/bin/env bash
# Use an isolated two-card Ray allocation and a validated Megatron mapping.
# No cluster management, service changes, model conversion or implicit launch.
set -euo pipefail
PYTHONPATH="$(cd "$(dirname "$0")/../.." && pwd)${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONPATH
export OMARCHY_ENV_URL="${OMARCHY_ENV_URL:-http://127.0.0.1:8088}"
args=(
  --num-gpus-per-node 2 --actor-num-nodes 1 --actor-num-gpus-per-node 1
  --rollout-num-gpus 1 --rollout-num-gpus-per-engine 1
  --tensor-model-parallel-size 1 --pipeline-model-parallel-size 1
  --hf-checkpoint "${HF_CHECKPOINT:-/model}" --ref-load "${MEGATRON_REF:-/ref}"
  --save "${OUTPUT:-/checkpoints/omarchy}" --save-interval 1
  --prompt-data "${PROMPTS:-/data/train.jsonl}" --input-key prompt --metadata-key metadata
  --custom-generate-function-path trainer.slime_adapter.generate_episode
  --custom-rm-path trainer.slime_adapter.compute_reward
  --dynamic-sampling-filter-path trainer.slime_adapter.keep_mixed
  --rollout-sample-filter-path trainer.slime_adapter.require_restraint
  --num-rollout "${STEPS:-1}" --rollout-batch-size 4 --over-sampling-batch-size 8
  --n-samples-per-prompt 4 --global-batch-size 16 --micro-batch-size 1
  --rollout-max-response-len 4096 --rollout-max-context-len 16384
  --rollout-temperature 1 --rollout-top-p 1 --rollout-top-k -1
  --advantage-estimator grpo --disable-grpo-std-normalization --calculate-per-token-loss
  --eps-clip 0.20 --eps-clip-high 0.28 --use-rollout-logprobs
  --use-kl-loss --kl-loss-coef 0.02 --kl-loss-type low_var_kl
  --optimizer adam --lr 1e-6 --lr-decay-style constant --clip-grad 1 --bf16
  --sglang-server-concurrency 16 --sglang-mem-fraction-static 0.78
)
if [[ ${1:-} != --launch ]]; then
  printf '%q ' python3 "${SLIME_ROOT:-/slime}/train.py" "${args[@]}"
  printf '\n'
  exit 0
fi
shift
: "${SLIME_ROOT:?set Slime checkout}" "${MODEL_ARGS_FILE:?set reviewed Megatron MODEL_ARGS file}"
# shellcheck source=/dev/null
source "$MODEL_ARGS_FILE"
: "${MODEL_ARGS[0]:?missing model architecture flags}"
exec python3 "$SLIME_ROOT/train.py" "${MODEL_ARGS[@]}" "${args[@]}" "$@"
