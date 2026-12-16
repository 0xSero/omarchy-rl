#!/usr/bin/env bash
# Live Step A (A0-A4) GPU 0 SGLang TITO + LFM3-1.7B LoRA canary inside guarded swap window.
# Always restores the prior service on exit via trap restore EXIT.
set -euo pipefail

RUN_TAG="${1:-$(date -u +%Y%m%dT%H%M%SZ)}"
OUT="$HOME/omarchy-rl-runs/cycle05/step_a_lfm3_${RUN_TAG}"
GYM="${OMARCHY_RL_ROOT:-$(pwd)}"
HFHUB="${HF_HUB_CACHE:-$HOME/.cache/huggingface/hub}"
SNAP="/hfhub/models--LiquidAI--LFM3-1.7B/snapshots/f382538cba9c99c6706a608e91c567c7b530b751"
SGLANG_IMAGE="lmsysorg/sglang:nightly-dev-cu13-20261205-bba82113"
TRAIN_IMAGE="omarchy-train:trl120"
ENV_PYTHON="${ENV_PYTHON:-$(command -v python3)}"

echo "[step_a] run_tag=${RUN_TAG} out=${OUT}"
cd "${OMARCHY_GUARD_DIR:?set the directory containing overnight/guard}"
# shellcheck source=/dev/null
source overnight/guard
idle || { echo "[step_a] guard idle failed ($?)" >&2; exit 75; }

exec 8>>"${OMARCHY_LOCK_DIR:?set the shared lock directory}/cycle.lock" 9>>"${OMARCHY_LOCK_DIR:?set the shared lock directory}/gpu0.lock"
flock -w 4800 8
flock -n 9
[[ $(docker inspect --format '{{.Name}}' "$prior") == "/${OMARCHY_PRIOR_NAME:?set the expected service container name}" ]] || exit 75

mkdir -p "$OUT/adapters" "$OUT/sglang-cache"
chmod 777 "$OUT/adapters" "$OUT/sglang-cache" "$OUT"
[[ ! -e "$OUT/swapping" ]]

ENV_PID=""
restore() {
  local rc=$?
  trap - EXIT INT TERM
  set +e
  echo "[step_a] restore triggered (rc=${rc})"
  if [[ -n "$ENV_PID" ]]; then
    kill -TERM "$ENV_PID" 2>/dev/null || true
    for _ in 1 2 3 4 5; do
      kill -0 "$ENV_PID" 2>/dev/null || break
      sleep 1
    done
    kill -KILL "$ENV_PID" 2>/dev/null || true
    wait "$ENV_PID" 2>/dev/null || true
  fi
  if [[ -s "$OUT/server.cid" ]]; then
    docker logs "$(cat "$OUT/server.cid")" > "$OUT/sglang_final.log" 2>&1 || true
    docker stop -t 25 "$(cat "$OUT/server.cid")" >/dev/null 2>&1 || true
    rm -f "$OUT/server.cid"
  fi
  echo "[step_a] restarting prior container ${prior}..."
  docker start "$prior" >/dev/null || exit 78
  for _ in $(seq 1 120); do
    if curl --max-time 6 -sf "${OMARCHY_PRIOR_HEALTH:-http://127.0.0.1:18199/health}" >/dev/null; then
      date -u > "$OUT/restored"
      echo "[step_a] the prior service restored healthy at $(cat "$OUT/restored")"
      exit "$rc"
    fi
    sleep 2
  done
  echo "[step_a] ERROR: the prior service did not become healthy" >&2
  exit 79
}
trap restore EXIT
trap 'exit 130' INT TERM

date -u > "$OUT/swapping"
echo "[step_a] stopping prior container ${prior}..."
docker stop --timeout 25 "$prior" >/dev/null

FREE_MB=$(nvidia-smi -i 0 --query-gpu=memory.free --format=csv,noheader,nounits | tr -d '[:space:]')
echo "[step_a] GPU 0 free VRAM: ${FREE_MB} MiB"
[[ "$FREE_MB" -ge 84000 ]]

echo "[step_a] starting local Omarchy RL env server on 127.0.0.1:8088..."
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
    echo "[step_a] env server healthy: $(curl -sf http://127.0.0.1:8088/health)"
    break
  fi
  sleep 1
done
curl -sf http://127.0.0.1:8088/health >/dev/null

echo "[step_a] starting SGLang LFM3-1.7B server on GPU 0 (port 30000)..."
ADMIN_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(24))')
docker run -d --rm --init \
  --name omarchy-rl-lfm3 \
  --cidfile "$OUT/server.cid" \
  --pull=never \
  --gpus "device=${card}" \
  --network host \
  --shm-size=8g \
  -e HF_HUB_OFFLINE=1 \
  -v "${HFHUB}:/hfhub:ro" \
  -v "${OUT}/adapters:/adapters:ro" \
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
    echo "[step_a] SGLang healthy after ${i}s"
    break
  fi
  if ! docker ps -q --filter name=^omarchy-rl-lfm3$ | grep -q .; then
    echo "[step_a] SGLang container exited prematurely!" >&2
    exit 1
  fi
  sleep 2
done
curl -sf http://127.0.0.1:30000/health >/dev/null
docker logs omarchy-rl-lfm3 > "$OUT/sglang_startup.log" 2>&1 || true

echo "[step_a] running trainer.preflight_sglang_lora (A0-A4) on GPU 0..."
timeout 45m docker run --rm --init \
  --name omarchy-rl-step-a-client \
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
  -v "${OUT}:/out:rw" \
  "$TRAIN_IMAGE" \
  python3 -B -m trainer.preflight_sglang_lora \
    --model LFM3-1.7B \
    --checkpoint "$SNAP" \
    --adapters /out/adapters \
    --server-adapters /adapters \
    --engine-url http://127.0.0.1:30000 \
    --env-url http://127.0.0.1:8088 \
    --output /out/step_a_lfm3_evidence.json \
  2>&1 | tee "$OUT/preflight_client.log"

docker logs omarchy-rl-lfm3 > "$OUT/sglang_final.log" 2>&1 || true
echo "[step_a] SUCCESS! Evidence written to ${OUT}/step_a_lfm3_evidence.json"
cat "$OUT/step_a_lfm3_evidence.json"
