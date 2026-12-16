#!/usr/bin/env bash
# Step C4: Guarded GPU 0 online multi-turn CISPO RL block for LFM3-1.7B starting from sft0.
# Colocates SGLang (--mem-fraction-static 0.30, FP32 lm_head, q_proj/v_proj LoRA, ephemeral
# --admin-api-key) + HF PEFT learner (trainer.native) + local env server (127.0.0.1:8088).
# Always restores the prior service on exit via trap restore EXIT.
set -euo pipefail

RUN_TAG="${1:-$(date -u +%Y%m%dT%H%M%SZ)}"
OUT="$HOME/omarchy-rl-runs/exp1/rl_lfm3_${RUN_TAG}"
GYM="${OMARCHY_RL_ROOT:-$(pwd)}"
HFHUB="${HF_HUB_CACHE:-$HOME/.cache/huggingface/hub}"
SNAP="/hfhub/models--LiquidAI--LFM3-1.7B/snapshots/f382538cba9c99c6706a608e91c567c7b530b751"
SGLANG_IMAGE="lmsysorg/sglang:nightly-dev-cu13-20261205-bba82113"
TRAIN_IMAGE="omarchy-train:trl120"
ENV_PYTHON="${ENV_PYTHON:-$(command -v python3)}"

INIT_ADAPTER="${INIT_ADAPTER:?Set INIT_ADAPTER to absolute path of sft0 PEFT adapter directory}"
CALIB_SUMMARY="${CALIB_SUMMARY:-}"
STEPS="${STEPS:-32}"
LR="${LR:-2e-6}"
START_SEED="${START_SEED:-100000}"
ANCHORS_REL="${ANCHORS_REL:-datasets/train_anchors_lfm3.jsonl}"
RL_TIMEOUT="${RL_TIMEOUT:-3h30m}"

[[ "$RUN_TAG" =~ ^[a-zA-Z0-9._-]+$ ]] || { echo "[exp1_rl] invalid RUN_TAG" >&2; exit 64; }
[[ "$INIT_ADAPTER" == /* && -s "$INIT_ADAPTER/adapter_config.json" && -s "$INIT_ADAPTER/adapter_model.safetensors" ]] || {
  echo "[exp1_rl] INIT_ADAPTER must be an absolute path containing a valid PEFT adapter" >&2
  exit 64
}
[[ -s "$GYM/$ANCHORS_REL" ]] || { echo "[exp1_rl] missing anchors: $GYM/$ANCHORS_REL" >&2; exit 64; }

echo "[exp1_rl] run_tag=${RUN_TAG} init_adapter=${INIT_ADAPTER} steps=${STEPS} lr=${LR} out=${OUT}"
cd "${OMARCHY_GUARD_DIR:?set the directory containing overnight/guard}"
# shellcheck source=/dev/null
source overnight/guard
: "${prior:?missing guard container}" "${card:?missing guard device}"
idle || { echo "[exp1_rl] guard idle failed ($?)" >&2; exit 75; }

exec 8>>"${OMARCHY_LOCK_DIR:?set the shared lock directory}/cycle.lock" 9>>"${OMARCHY_LOCK_DIR:?set the shared lock directory}/gpu0.lock"
flock -w 4800 8
flock -n 9
idle || { echo "[exp1_rl] guard idle failed after lock ($?)" >&2; exit 75; }
[[ $(docker inspect --format '{{.Name}}' "$prior") == "/${OMARCHY_PRIOR_NAME:?set the expected service container name}" ]] || exit 75

listeners=$(ss -H -ltn 'sport = :8088 or sport = :30000')
[[ -z "$listeners" ]] || { echo "[exp1_rl] port 8088 or 30000 already in use" >&2; exit 75; }

mkdir -p "$OUT/adapters" "$OUT/sglang-cache" "$OUT/rl"
cp -a "$INIT_ADAPTER" "$OUT/adapters/sft0"
chmod -R a+rX "$OUT/adapters/sft0"
chmod 777 "$OUT" "$OUT/adapters" "$OUT/sglang-cache" "$OUT/rl"
[[ ! -e "$OUT/swapping" ]]

# Build run config (optionally filtering families to Step C3 selected_families).
"$ENV_PYTHON" -B - "$GYM/trainer/configs/omarchy_rl_config.yaml" "$OUT/run_config.yaml" "$CALIB_SUMMARY" <<'PY'
import json, sys, yaml
from pathlib import Path

cfg = yaml.safe_load(Path(sys.argv[1]).read_text())
summary_path = sys.argv[3]
if summary_path:
    summary = json.loads(Path(summary_path).read_text())
    selected = list(summary.get("selected_families", []))
    if not selected:
        raise SystemExit("CALIB_SUMMARY contains empty selected_families; refusing blind RL launch")
    cfg["families"] = sorted(set(selected))
Path(sys.argv[2]).write_text(yaml.safe_dump(cfg, sort_keys=False))
print(f"[exp1_rl] config families ({len(cfg['families'])}): {cfg['families']}")
PY

ENV_PID=""
restore() {
  local rc=$?
  trap - EXIT
  trap '' INT TERM HUP
  set +e
  echo "[exp1_rl] restore triggered (rc=${rc})"
  if [[ -s "$OUT/client.cid" ]]; then
    docker stop -t 15 "$(cat "$OUT/client.cid")" >/dev/null 2>&1 || true
    rm -f "$OUT/client.cid"
  fi
  if [[ -s "$OUT/server.cid" ]]; then
    docker logs "$(cat "$OUT/server.cid")" > "$OUT/sglang_final.log" 2>&1 || true
    docker stop -t 25 "$(cat "$OUT/server.cid")" >/dev/null 2>&1 || true
    rm -f "$OUT/server.cid"
  fi
  if [[ -n "$ENV_PID" ]]; then
    kill -TERM "$ENV_PID" 2>/dev/null || true
    for _ in 1 2 3 4 5; do
      kill -0 "$ENV_PID" 2>/dev/null || break
      sleep 1
    done
    kill -KILL "$ENV_PID" 2>/dev/null || true
    wait "$ENV_PID" 2>/dev/null || true
  fi
  echo "[exp1_rl] restarting prior container ${prior}..."
  docker start "$prior" >/dev/null || exit 78
  for _ in $(seq 1 120); do
    if curl --max-time 6 -sf "${OMARCHY_PRIOR_HEALTH:-http://127.0.0.1:18199/health}" >/dev/null; then
      date -u > "$OUT/restored"
      echo "[exp1_rl] the prior service restored healthy at $(cat "$OUT/restored")"
      exit "$rc"
    fi
    sleep 2
  done
  echo "[exp1_rl] ERROR: the prior service did not become healthy" >&2
  exit 79
}
trap restore EXIT
trap 'exit 130' INT TERM HUP

date -u > "$OUT/swapping"
echo "[exp1_rl] stopping prior container ${prior}..."
docker stop --timeout 25 "$prior" >/dev/null

FREE_MB=$(nvidia-smi -i 0 --query-gpu=memory.free --format=csv,noheader,nounits | tr -d '[:space:]')
echo "[exp1_rl] GPU 0 free VRAM: ${FREE_MB} MiB"
[[ "$FREE_MB" -ge 84000 ]]

echo "[exp1_rl] starting local Omarchy RL env server on 127.0.0.1:8088..."
(
  cd "$GYM"
  OMARCHY_MODE=local \
  OMARCHY_SPLIT=train \
  OMARCHY_WARM_SIZE=0 \
  OMARCHY_PROFILE=pi_eval_bash \
  PYTHONDONTWRITEBYTECODE=1 \
  exec "$ENV_PYTHON" -m uvicorn core.server:app --host 127.0.0.1 --port 8088 --workers 1
) > "$OUT/env_server.log" 2>&1 &
ENV_PID=$!

for _ in $(seq 1 60); do
  if curl --max-time 4 -sf http://127.0.0.1:8088/health >/dev/null; then
    echo "[exp1_rl] env server healthy: $(curl -sf http://127.0.0.1:8088/health)"
    break
  fi
  sleep 1
done
curl -sf http://127.0.0.1:8088/health >/dev/null

ADMIN_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(24))')
echo "[exp1_rl] starting SGLang LFM3-1.7B server on GPU 0 (port 30000)..."
docker run -d --rm --init \
  --name omarchy-rl-exp1-lfm3 \
  --cidfile "$OUT/server.cid" \
  --pull=never \
  --gpus "device=${card}" \
  --network host \
  --shm-size=8g \
  -e HF_HUB_OFFLINE=1 \
  -v "${HFHUB}:/hfhub:ro" \
  -v "${OUT}/adapters:/adapters:ro" \
  -v "${OUT}/rl:/rl_adapters:ro" \
  -v "${OUT}/sglang-cache:/root/.cache" \
  "$SGLANG_IMAGE" \
  python3 -m sglang.launch_server \
    --model-path "$SNAP" \
    --served-model-name lfm3-1.7b-rl \
    --trust-remote-code \
    --context-length 32768 \
    --mem-fraction-static 0.30 \
    --max-running-requests 32 \
    --chunked-prefill-size 8192 \
    --tool-call-parser qwen3_coder \
    --enable-lora \
    --max-lora-rank 8 \
    --lora-target-modules q_proj v_proj \
    --max-loras-per-batch 2 \
    --max-loaded-loras 4 \
    --enable-fp32-lm-head \
    --admin-api-key "$ADMIN_KEY" \
    --random-seed 391 \
    --host 127.0.0.1 \
    --port 30000 >/dev/null

for i in $(seq 1 180); do
  if curl --max-time 4 -sf http://127.0.0.1:30000/health >/dev/null; then
    echo "[exp1_rl] SGLang healthy after $((i * 2))s"
    break
  fi
  docker ps -q --filter name=^omarchy-rl-exp1-lfm3$ | grep -q . || {
    echo "[exp1_rl] SGLang exited prematurely" >&2
    exit 1
  }
  sleep 2
done
curl -sf http://127.0.0.1:30000/health >/dev/null

# Mount shared paths identically (/adapters and /rl_adapters) in both SGLang and learner
# so trainer.native's out.resolve() path is directly readable by SGLang /load_lora_adapter.
echo "[exp1_rl] launching trainer.native CISPO RL (${STEPS} steps, lr=${LR})..."
timeout -k 30s "$RL_TIMEOUT" docker run --rm --init \
  --cidfile "$OUT/client.cid" \
  --name "omarchy-rl-exp1-learner-${RUN_TAG}" \
  --pull=never \
  --gpus "device=${card}" \
  --network host \
  --shm-size=8g \
  -e HF_HUB_OFFLINE=1 \
  -e PYTHONDONTWRITEBYTECODE=1 \
  -e PYTHONPATH=/workspace \
  -e SGLANG_ADMIN_API_KEY="$ADMIN_KEY" \
  -w /workspace \
  -v "${HFHUB}:/hfhub:ro" \
  -v "${GYM}:/workspace:ro" \
  -v "${OUT}/adapters:/adapters:ro" \
  -v "${OUT}/rl:/rl_adapters:rw" \
  -v "${OUT}:/out:rw" \
  "$TRAIN_IMAGE" \
  python3 -B -m trainer.native \
    --config /out/run_config.yaml \
    --model LFM3-1.7B \
    --checkpoint "$SNAP" \
    --init-adapter /adapters/sft0 \
    --anchors "/workspace/${ANCHORS_REL}" \
    --output /rl_adapters \
    --engine-url http://127.0.0.1:30000 \
    --env-url http://127.0.0.1:8088 \
    --protocol-mode pi_bash \
    --lr "$LR" \
    --start-seed "$START_SEED" \
    --steps "$STEPS" \
    --device cuda:0 \
  2>&1 | tee "$OUT/rl_train.log"

echo "[exp1_rl] COMPLETE: checkpoints under $OUT/rl"
