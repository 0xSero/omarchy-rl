#!/usr/bin/env bash
# Authorized swap windows only. [TAG] [--lora-path NAME] [--sampling-profile deployed|rl] [--max-tasks N]
# Set ADAPTER_DIR to the corresponding absolute PEFT directory for adapter runs.
set -euo pipefail
set +x
umask 077
tag=$(date -u +%Y%m%dT%H%M%SZ)
if [[ $# -gt 0 && $1 != --* ]]; then tag=$1; shift; fi
adapter=""
profile=deployed
limit=()
while (($#)); do
  case $1 in
    --lora-path) adapter=${2:?missing adapter name} ;;
    --max-tasks) [[ ${2:-} =~ ^[1-9][0-9]*$ ]] || exit 64; limit=("$1" "$2") ;;
    --sampling-profile) profile=${2:?missing profile} ;;
    *) exit 64 ;;
  esac
  shift 2
done
[[ "$tag" =~ ^[a-zA-Z0-9._-]+$ && $profile =~ ^(deployed|rl)$ ]] || exit 64
OUT="$HOME/omarchy-rl-runs/exp1/eval_dev_lfm3_$tag"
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
file="dev_lfm3_${adapter:-base}_$profile.jsonl"
[[ -s $GYM/datasets/rl_prompts_val.jsonl && -s $GYM/datasets/train_anchors_lfm3.jsonl ]]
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
[[ -x $ENV_PYTHON && -s $GYM/trainer/eval_dev_lfm3.py && -s $HFHUB/${SNAP#/hfhub/}/config.json ]]
docker image inspect "$SGLANG_IMAGE" "$TRAIN_IMAGE" omarchy-sandbox:4.6 >/dev/null
listeners=$(ss -H -ltn 'sport = :8088 or sport = :30000')
[[ -z $listeners ]] || { echo "Evaluation port in use" >&2; exit 75; }
mkdir -p "$(dirname "$OUT")"
mkdir "$OUT" "$OUT/sglang-cache"
ENV_PID=""
restore() {
  local rc=$?
  trap - EXIT
  trap '' INT TERM HUP
  set +e
  if [[ -s $OUT/client.cid ]]; then
    timeout 30s docker stop -t 10 "$(cat "$OUT/client.cid")" >/dev/null 2>&1
  fi
  if [[ -n $ENV_PID ]]; then kill -TERM "$ENV_PID" 2>/dev/null; fi
  if [[ -s $OUT/server.cid ]]; then
    timeout 10s docker logs "$(cat "$OUT/server.cid")" > "$OUT/sglang_final.log" 2>&1
    timeout 45s docker stop -t 25 "$(cat "$OUT/server.cid")" >/dev/null
  fi
  if [[ -n $ENV_PID ]]; then
    for _ in {1..15}; do
      kill -0 "$ENV_PID" 2>/dev/null || break
      sleep 1
    done
    kill -KILL "$ENV_PID" 2>/dev/null || true
    wait "$ENV_PID" 2>/dev/null || true
  fi
  timeout 90s docker start "$prior" >/dev/null || exit 78
  for _ in {1..120}; do
    if curl --max-time 6 -sf "${OMARCHY_PRIOR_HEALTH:-http://127.0.0.1:18199/health}" >/dev/null &&
       [[ $(timeout 10s docker inspect -f '{{.State.Running}}' "$prior") == true ]]; then
      date -u > "$OUT/restored" || exit 79
      echo "the prior service restored healthy. Evidence in $OUT"
      exit "$rc"
    fi
    sleep 2
  done
  echo "ERROR restoring the prior service" >&2
  exit 79
}
trap restore EXIT
trap 'exit 130' INT TERM HUP
date -u > "$OUT/swapping"
timeout 60s docker stop --timeout 25 "$prior" >/dev/null
[[ $(nvidia-smi -i 0 --query-gpu=memory.free --format=csv,noheader,nounits) -ge 84000 ]]

# The stock ASGI app defaults to the 180s GitHub profile. Use the bench timeout
# and report only the verifier's first home/scratch verdict on healthy stops.
(
  cd "$GYM"
  exec "$ENV_PYTHON" -B - <<'PY'
from dataclasses import dataclass
import hashlib
import re
import uvicorn
from core import protocol, server
from core.firewall import ContaminationFirewall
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
    def reset(self, *args, **kwargs):
        messages, info = super().reset(*args, **kwargs)
        # Keep the disposable cwd stable across paired runs.
        suffix = hashlib.blake2s(self.task.task_id.encode(), digest_size=4).hexdigest()
        messages[0]["content"] = info["system_prompt"] = re.sub(
            r"omarchy-pi-[0-9a-f]{8}", f"omarchy-pi-{suffix}", info["system_prompt"]
        )
        info["expect_no_mutation"] = self.task.expect_no_mutation
        return messages, info

    def turn(self, *args, **kwargs):
        result = super().turn(*args, **kwargs)
        if result.done and self.task.expect_no_mutation:
            # Aborts and turn limits bypass verify(). Snapshot these too.
            box = self.runner
            if box.mutation is None:
                box.stop_agent_processes()
                box.mutation = bool(box.diff_user_tree() or box.scratch_changed())
            return MeasuredTurn(**vars(result), unwanted_mutation=box.mutation)
        return result

# The trainer calls this split dev. The startup and per-episode firewalls
# both call the identical 10000..99999 namespace val.
def dev_firewall(split):
    if split != "dev":
        raise ValueError("dev only")
    return ContaminationFirewall("val")

server.ContaminationFirewall = protocol.ContaminationFirewall = dev_firewall
server.OmarchyRLEnv = MeasuredEnv
pool = MeasuredPool(mode="local", max_size=48, warm_size=0)
app = server.create_app(pool=pool, split="dev", profile="pi_eval_bash", max_turns=40, timeout=45)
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
timeout 90s docker run -d --rm --init --pull=never --cidfile "$OUT/server.cid" \
  --name omarchy-rl-dev-lfm3 --gpus "device=${card}" --network host --shm-size=8g \
  -e HF_HUB_OFFLINE=1 -v "$HFHUB:/hfhub:ro" -v "$OUT/sglang-cache:/root/.cache" "${mount[@]}" \
  "$SGLANG_IMAGE" python3 -m sglang.launch_server \
  --model-path "$SNAP" --served-model-name lfm3-1.7b-rl --trust-remote-code --weight-version "${adapter:-base}" \
  --context-length 32768 --mem-fraction-static 0.70 --max-running-requests 64 \
  --chunked-prefill-size 8192 --tool-call-parser qwen3_coder \
  --enable-lora --max-lora-rank 8 --lora-target-modules q_proj v_proj \
  --max-loras-per-batch 2 --max-loaded-loras 4 "${serve[@]}" \
  --enable-fp32-lm-head --admin-api-key "$ADMIN_KEY" --random-seed 391 --host 127.0.0.1 --port 30000
for _ in {1..180}; do
  [[ $(timeout 10s docker inspect --format '{{.State.Running}}' "$(cat "$OUT/server.cid")") == true ]]
  if curl -sf --max-time 4 "$ENGINE/health" >/dev/null; then break; fi
  sleep 2
done
curl -sf --max-time 4 "$ENGINE/health" >/dev/null
kill -0 "$ENV_PID"
timeout -k 30s "${EVAL_TIMEOUT:-3h}" docker run --rm --init --pull=never --cidfile "$OUT/client.cid" \
  --user "$(id -u):$(id -g)" --network host -e HOME=/tmp -e HF_HUB_OFFLINE=1 -e PYTHONPATH=/workspace \
  -w /workspace -v "$HFHUB:/hfhub:ro" -v "$GYM:/workspace:ro" -v "$OUT:/out:rw" \
  "$TRAIN_IMAGE" python3 -B -m trainer.eval_dev_lfm3 \
  --checkpoint "$SNAP" --engine-url "$ENGINE" --env-url "$ENV_URL" \
  --sampling-profile "$profile" "${limit[@]}" "${client[@]}" --out "/out/$file" \
  2>&1 | tee "$OUT/evaluation.log"
test -s "$OUT/$file"
test -s "$OUT/$file.summary.json"
