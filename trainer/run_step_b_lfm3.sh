#!/usr/bin/env bash
# Base: run_step_b_lfm3.sh [RUN_TAG]
# C3: ADAPTER_DIR=/absolute/path/to/sft0 run_step_b_lfm3.sh [RUN_TAG] --lora-path sft0
set -euo pipefail

tag=$(date -u +%Y%m%dT%H%M%SZ)
if [[ $# -gt 0 && $1 != --* ]]; then tag=$1; shift; fi
adapter=""
if [[ $# -eq 2 && $1 == --lora-path && -n $2 ]]; then adapter=$2; shift 2; fi
[[ $# -eq 0 && "$tag" =~ ^[a-zA-Z0-9._-]+$ ]] || exit 64
OUT="$HOME/omarchy-rl-runs/cycle06/step_b_lfm3_$tag"
GYM="${OMARCHY_RL_ROOT:-$(pwd)}"
HFHUB="${HF_HUB_CACHE:-$HOME/.cache/huggingface/hub}"
SNAP=/hfhub/models--LiquidAI--LFM3-1.7B/snapshots/f382538cba9c99c6706a608e91c567c7b530b751
SGLANG_IMAGE=lmsysorg/sglang:nightly-dev-cu13-20261205-bba82113
TRAIN_IMAGE=omarchy-train:trl120
ENV_PYTHON="${ENV_PYTHON:-$(command -v python3)}"
ENGINE=http://127.0.0.1:30000
ENV_URL=http://127.0.0.1:8088
mount=() serve=() client=()
if [[ -n ${ADAPTER_DIR:-} || -n $adapter ]]; then
  adapter=${adapter:-sft0}
  [[ $adapter =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]*$ && $adapter != base && ${ADAPTER_DIR:-} == /* &&
     -s $ADAPTER_DIR/adapter_config.json && -s $ADAPTER_DIR/adapter_model.safetensors ]] ||
    { echo "Expected a LoRA name and absolute ADAPTER_DIR containing a PEFT adapter" >&2; exit 64; }
  mount=(-v "$ADAPTER_DIR:/adapter:ro")
  serve=(--lora-paths "$adapter=/adapter")
  client=(--lora-path "$adapter")
fi
file="calib_lfm3_${adapter:-base}.jsonl"
echo "[step_b] output $OUT/$file"
cd "${OMARCHY_GUARD_DIR:?set the directory containing overnight/guard}"
# shellcheck source=/dev/null
source overnight/guard
: "${prior:?missing guard container}" "${card:?missing guard device}"
idle || exit 75
exec 8>>"${OMARCHY_LOCK_DIR:?set the shared lock directory}/cycle.lock" 9>>"${OMARCHY_LOCK_DIR:?set the shared lock directory}/gpu0.lock"
flock -w 4800 8
flock -n 9
idle || exit 75
[[ $(docker inspect --format '{{.Name}}' "$prior") == "/${OMARCHY_PRIOR_NAME:?set the expected service container name}" ]] || exit 75
[[ -x $ENV_PYTHON && -s $GYM/trainer/calibrate_pass_at_k.py && -s $HFHUB/${SNAP#/hfhub/}/config.json ]]
docker image inspect "$SGLANG_IMAGE" "$TRAIN_IMAGE" omarchy-sandbox:4.6 >/dev/null
listeners=$(ss -H -ltn 'sport = :8088 or sport = :30000')
[[ -z $listeners ]] || { echo "Calibration port in use" >&2; exit 75; }
mkdir -p "$(dirname "$OUT")"
mkdir "$OUT" "$OUT/sglang-cache"
ENV_PID=""
restore() {
  local rc=$?
  trap - EXIT
  trap '' INT TERM HUP
  set +e
  echo "[step_b] restoring (rc=$rc)"
  if [[ -s $OUT/client.cid ]]; then
    docker stop -t 10 "$(cat "$OUT/client.cid")" >/dev/null 2>&1
  fi
  if [[ -n $ENV_PID ]]; then kill -TERM "$ENV_PID" 2>/dev/null; fi
  if [[ -s $OUT/server.cid ]]; then
    docker logs "$(cat "$OUT/server.cid")" > "$OUT/sglang_final.log" 2>&1
    docker stop -t 25 "$(cat "$OUT/server.cid")" >/dev/null
  fi
  docker start "$prior" >/dev/null || exit 78
  for _ in {1..120}; do
    if curl --max-time 6 -sf "${OMARCHY_PRIOR_HEALTH:-http://127.0.0.1:18199/health}" >/dev/null; then
      date -u > "$OUT/restored" || exit 79
      echo "[step_b] the prior service healthy"
      if [[ -n $ENV_PID ]]; then
        for _ in 1 2 3 4 5; do
          kill -0 "$ENV_PID" 2>/dev/null || break
          sleep 1
        done
        kill -KILL "$ENV_PID" 2>/dev/null || true
        wait "$ENV_PID" 2>/dev/null || true
      fi
      exit "$rc"
    fi
    sleep 2
  done
  echo "[step_b] ERROR restoring the prior service" >&2
  exit 79
}
trap restore EXIT
trap 'exit 130' INT TERM HUP
date -u > "$OUT/swapping"
docker stop --timeout 25 "$prior" >/dev/null
[[ $(nvidia-smi -i 0 --query-gpu=memory.free --format=csv,noheader,nounits) -ge 84000 ]]

# The stock ASGI app defaults to the 180s GitHub profile. Use the bench timeout
# and report only the verifier's first home/scratch verdict on healthy stops.
(
  cd "$GYM"
  exec "$ENV_PYTHON" -B - <<'PY'
from dataclasses import dataclass
import uvicorn
from core import server
from core.protocol import TurnResult
from core.sandbox_pool import ContainerSandbox, SandboxPool

@dataclass
class MeasuredTurn(TurnResult):
    unwanted_mutation: bool | None = None

class MeasuredBox(ContainerSandbox):
    mutation = None

    def diff_user_tree(self, before=None):
        diff = super().diff_user_tree(before)
        if self.mutation is None and diff:
            self.mutation = True
        return diff

    def scratch_changed(self):
        changed = super().scratch_changed()
        if self.mutation is None:
            self.mutation = changed
        return changed

class MeasuredPool(SandboxPool):
    def _start(self):
        return MeasuredBox(**self.options).start()

class MeasuredEnv(server.OmarchyRLEnv):
    def turn(self, *args, **kwargs):
        result = super().turn(*args, **kwargs)
        if result.done and self.task.expect_no_mutation:
            return MeasuredTurn(**vars(result), unwanted_mutation=self.runner.mutation)
        return result

server.OmarchyRLEnv = MeasuredEnv
pool = MeasuredPool(mode="local", max_size=48, warm_size=0)
app = server.create_app(pool=pool, split="train", profile="pi_eval_bash", max_turns=40, timeout=45)
uvicorn.run(app, host="127.0.0.1", port=8088, timeout_graceful_shutdown=60)
PY
) > "$OUT/env_server.log" 2>&1 &
ENV_PID=$!
for _ in {1..60}; do
  kill -0 "$ENV_PID"
  if curl -sf --max-time 4 "$ENV_URL/health" >/dev/null; then break; fi
  sleep 1
done
curl -sf --max-time 4 "$ENV_URL/health"

ADMIN_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(24))')
docker run -d --rm --init --pull=never --cidfile "$OUT/server.cid" \
  --name omarchy-rl-step-b-lfm3 --gpus "device=${card}" --network host --shm-size=8g \
  -e HF_HUB_OFFLINE=1 -v "$HFHUB:/hfhub:ro" -v "$OUT/sglang-cache:/root/.cache" "${mount[@]}" \
  "$SGLANG_IMAGE" python3 -m sglang.launch_server \
  --model-path "$SNAP" --served-model-name lfm3-1.7b-rl --trust-remote-code \
  --context-length 32768 --mem-fraction-static 0.70 --max-running-requests 64 \
  --chunked-prefill-size 8192 --tool-call-parser qwen3_coder \
  --enable-lora --max-lora-rank 8 --lora-target-modules q_proj v_proj \
  --max-loras-per-batch 2 --max-loaded-loras 4 "${serve[@]}" \
  --enable-fp32-lm-head --admin-api-key "$ADMIN_KEY" --random-seed 391 --host 127.0.0.1 --port 30000
for _ in {1..180}; do
  [[ $(docker inspect --format '{{.State.Running}}' "$(cat "$OUT/server.cid")") == true ]]
  if curl -sf --max-time 4 "$ENGINE/health" >/dev/null; then break; fi
  sleep 2
done
curl -sf --max-time 4 "$ENGINE/health" >/dev/null
if [[ -n $adapter ]]; then
  # Preloading a LoRA does not set SGLang's generation weight_version.
  curl -fsS --max-time 30 "$ENGINE/update_weight_version" \
    -H 'Content-Type: application/json' \
    -H "Authorization: Bearer $ADMIN_KEY" \
    -d "{\"new_version\":\"$adapter\",\"abort_all_requests\":false}" |
    "$ENV_PYTHON" -B -c 'import json,sys; r=json.load(sys.stdin); sys.exit(0 if r["success"] and r.get("new_version",sys.argv[1])==sys.argv[1] else 1)' "$adapter"
fi
kill -0 "$ENV_PID"
SEEDS_PER_FAMILY="${SEEDS_PER_FAMILY:-8}"
WORKERS="${WORKERS:-32}"
MAX_TURNS="${MAX_TURNS:-24}"
MAX_TOKENS="${MAX_TOKENS:-8192}"
STEP_B_TIMEOUT="${STEP_B_TIMEOUT:-3h}"
timeout -k 30s "$STEP_B_TIMEOUT" docker run --rm --init --pull=never --cidfile "$OUT/client.cid" \
  --network host -e HF_HUB_OFFLINE=1 -e PYTHONPATH=/workspace -w /workspace \
  -v "$HFHUB:/hfhub:ro" -v "$GYM:/workspace:ro" -v "$OUT:/out:rw" \
  "$TRAIN_IMAGE" python3 -B -m trainer.calibrate_pass_at_k \
  --model LFM3-1.7B --checkpoint "$SNAP" --engine-url "$ENGINE" --env-url "$ENV_URL" \
  --families all --seeds-per-family "$SEEDS_PER_FAMILY" --k 8 --tiers 1,2 --escalate 0.75 --workers "$WORKERS" \
  --max-turns "$MAX_TURNS" --max-tokens "$MAX_TOKENS" --context 32768 "${client[@]}" --out "/out/$file" \
  2>&1 | tee "$OUT/calibration.log"
test -s "$OUT/$file.summary.json"
echo "[step_b] complete $OUT/$file.summary.json"
