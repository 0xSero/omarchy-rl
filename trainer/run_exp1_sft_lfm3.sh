#!/usr/bin/env bash
# Step C1: Guarded GPU 0 cold-start SFT (sft0) for LFM3-1.7B.
# Uses exact SGLang-compatible q_proj/v_proj LoRA targets (rank 8, alpha 8) so sft0
# hot-loads directly into SGLang for Step C2/C3/C4 without target mismatch.
# Always restores the prior service on exit via trap restore EXIT.
set -euo pipefail

RUN_TAG="${1:-$(date -u +%Y%m%dT%H%M%SZ)}"
OUT="$HOME/omarchy-rl-runs/exp1/sft_lfm3_${RUN_TAG}"
GYM="${OMARCHY_RL_ROOT:-$(pwd)}"
HFHUB="${HF_HUB_CACHE:-$HOME/.cache/huggingface/hub}"
SNAP="/hfhub/models--LiquidAI--LFM3-1.7B/snapshots/f382538cba9c99c6706a608e91c567c7b530b751"
TRAIN_IMAGE="omarchy-train:trl120"

TRAJECTORIES="${TRAJECTORIES:-$GYM/datasets/sft_teacher_clean.jsonl}"
ANCHORS="${ANCHORS:-$GYM/datasets/general_anchors_text.jsonl}"
MIN_SFT_ROWS="${MIN_SFT_ROWS:-480}"
EPOCHS="${EPOCHS:-2}"
BATCH_SIZE="${BATCH_SIZE:-4}"
MICRO_BATCH_SIZE="${MICRO_BATCH_SIZE:-1}"
BATCH_PER_EPOCH="${BATCH_PER_EPOCH:-140}"
LR="${LR:-1e-4}"
RANK="${RANK:-8}"
ALPHA="${ALPHA:-8}"
MAX_LENGTH="${MAX_LENGTH:-16384}"
RENDER="${RENDER:-think_off}"
SEED="${SEED:-391}"
TARGET_REGEX="${TARGET_REGEX:-model\\.layers\\.\\d+\\.self_attn\\.[qv]_proj}"
SFT_TIMEOUT="${SFT_TIMEOUT:-2h}"

[[ "$RUN_TAG" =~ ^[a-zA-Z0-9._-]+$ ]] || { echo "[exp1_sft] invalid RUN_TAG" >&2; exit 64; }
[[ -s "$TRAJECTORIES" ]] || { echo "[exp1_sft] missing trajectories: $TRAJECTORIES" >&2; exit 64; }
[[ -s "$ANCHORS" ]] || { echo "[exp1_sft] missing anchors: $ANCHORS" >&2; exit 64; }

ROW_COUNT=$(wc -l < "$TRAJECTORIES" | tr -d '[:space:]')
if [[ "$ROW_COUNT" -lt "$MIN_SFT_ROWS" ]]; then
  echo "[exp1_sft] FAIL-CLOSED: $TRAJECTORIES has $ROW_COUNT rows (< MIN_SFT_ROWS=$MIN_SFT_ROWS)." >&2
  echo "[exp1_sft] Scale multi-teacher clean SFT first (or set MIN_SFT_ROWS explicitly for smoke tests)." >&2
  exit 65
fi

echo "[exp1_sft] run_tag=${RUN_TAG} rows=${ROW_COUNT} out=${OUT}"
cd "${OMARCHY_GUARD_DIR:?set the directory containing overnight/guard}"
# shellcheck source=/dev/null
source overnight/guard
: "${prior:?missing guard container}" "${card:?missing guard device}"
idle || { echo "[exp1_sft] guard idle failed ($?)" >&2; exit 75; }

exec 8>>"${OMARCHY_LOCK_DIR:?set the shared lock directory}/cycle.lock" 9>>"${OMARCHY_LOCK_DIR:?set the shared lock directory}/gpu0.lock"
flock -w 4800 8
flock -n 9
idle || { echo "[exp1_sft] guard idle failed after lock ($?)" >&2; exit 75; }
[[ $(docker inspect --format '{{.Name}}' "$prior") == "/${OMARCHY_PRIOR_NAME:?set the expected service container name}" ]] || exit 75

mkdir -p "$OUT/adapters"
chmod 777 "$OUT" "$OUT/adapters"
[[ ! -e "$OUT/swapping" ]]

restore() {
  local rc=$?
  trap - EXIT
  trap '' INT TERM HUP
  set +e
  echo "[exp1_sft] restore triggered (rc=${rc})"
  if [[ -s "$OUT/client.cid" ]]; then
    docker stop -t 15 "$(cat "$OUT/client.cid")" >/dev/null 2>&1 || true
    rm -f "$OUT/client.cid"
  fi
  echo "[exp1_sft] restarting prior container ${prior}..."
  docker start "$prior" >/dev/null || exit 78
  for _ in $(seq 1 120); do
    if curl --max-time 6 -sf "${OMARCHY_PRIOR_HEALTH:-http://127.0.0.1:18199/health}" >/dev/null; then
      date -u > "$OUT/restored"
      echo "[exp1_sft] the prior service restored healthy at $(cat "$OUT/restored")"
      exit "$rc"
    fi
    sleep 2
  done
  echo "[exp1_sft] ERROR: the prior service did not become healthy" >&2
  exit 79
}
trap restore EXIT
trap 'exit 130' INT TERM HUP

date -u > "$OUT/swapping"
echo "[exp1_sft] stopping prior container ${prior}..."
docker stop --timeout 25 "$prior" >/dev/null

FREE_MB=$(nvidia-smi -i 0 --query-gpu=memory.free --format=csv,noheader,nounits | tr -d '[:space:]')
echo "[exp1_sft] GPU 0 free VRAM: ${FREE_MB} MiB"
[[ "$FREE_MB" -ge 84000 ]]

# Resolve host paths relative to $GYM inside /workspace
TRAJ_REL="${TRAJECTORIES#"$GYM/"}"
ANCH_REL="${ANCHORS#"$GYM/"}"
[[ "$TRAJ_REL" != "$TRAJECTORIES" && "$ANCH_REL" != "$ANCHORS" ]] || {
  echo "[exp1_sft] trajectories and anchors must reside under $GYM" >&2
  exit 64
}

echo "[exp1_sft] launching cold-start SFT (rank=${RANK}, alpha=${ALPHA}, lr=${LR}, epochs=${EPOCHS})..."
timeout -k 30s "$SFT_TIMEOUT" docker run --rm --init \
  --cidfile "$OUT/client.cid" \
  --name "omarchy-rl-exp1-sft-${RUN_TAG}" \
  --pull=never \
  --gpus "device=${card}" \
  --network none \
  --shm-size=8g \
  -e HF_HUB_OFFLINE=1 \
  -e PYTHONDONTWRITEBYTECODE=1 \
  -e PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  -e PYTHONPATH=/workspace \
  -w /workspace \
  -v "${HFHUB}:/hfhub:ro" \
  -v "${GYM}:/workspace:ro" \
  -v "${OUT}:/out:rw" \
  "$TRAIN_IMAGE" \
  python3 -B -m trainer.sft_coldstart \
    --trajectories "/workspace/${TRAJ_REL}" \
    --anchors "/workspace/${ANCH_REL}" \
    --checkpoint "$SNAP" \
    --output /out/adapters/sft0 \
    --model-class Lfm3ForCausalLM \
    --target-modules-regex "$TARGET_REGEX" \
    --rank "$RANK" \
    --alpha "$ALPHA" \
    --lr "$LR" \
    --epochs "$EPOCHS" \
    --batch-size "$BATCH_SIZE" \
    --micro-batch-size "$MICRO_BATCH_SIZE" \
    --batch-per-epoch "$BATCH_PER_EPOCH" \
    --max-length "$MAX_LENGTH" \
    --render "$RENDER" \
    --mix-preset opus55 \
    --device cuda:0 \
    --seed "$SEED" \
  2>&1 | tee "$OUT/sft_train.log"

test -s "$OUT/adapters/sft0/adapter_config.json"
test -s "$OUT/adapters/sft0/adapter_model.safetensors"
test -s "$OUT/adapters/sft0/sft_training_stats.json"
echo "[exp1_sft] SUCCESS: $OUT/adapters/sft0"
cat "$OUT/adapters/sft0/sft_training_stats.json"
