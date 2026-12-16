#!/usr/bin/env bash
# Authorized GPU 0 windows only. RL sources the same guard and restoration code.
set -euo pipefail
set +x
umask 077

TAG=${1:-$(date -u +%Y%m%dT%H%M%SZ)}
[[ $TAG =~ ^[A-Za-z0-9._-]+$ ]] || exit 64
GYM="${OMARCHY_RL_ROOT:-$(pwd)}"
RUNS="$HOME/omarchy-rl-runs/exp2"
BASE="$HOME/training/omarchy46/models/inkling-2-mini"
TEMPLATE="$HOME/training/omarchy46/serve-overrides/inkling_chat_template.jinja"
TRAIN=omarchy-train:trl120
ENV_PID=
scratch=

prepare() {
  [[ -s "$TEMPLATE" && -s "$BASE/model-00001-of-00001.safetensors" ]]
  timeout 15s docker image inspect "$TRAIN" >/dev/null
  mkdir -p "$RUNS"
  mkdir "$OUT"
  client=(docker run --rm --init --pull=never --user "$(id -u):$(id -g)"
    -e HF_HUB_OFFLINE=1 -e HOME=/tmp -e PYTHONPATH=/workspace -e OMP_NUM_THREADS=4
    -w /workspace -v "$GYM:/workspace:ro" -v "$BASE:/model:ro"
    -v "$TEMPLATE:/inkling_chat_template.jinja:ro" -v "$OUT:/out:rw")
}

restore() {
  local rc=$? cid
  trap - EXIT
  trap '' INT TERM HUP
  set +e
  for cid in "$OUT/client.cid" "$OUT/server.cid"; do
    if [[ -s $cid ]]; then
      timeout 45s docker stop -t 25 "$(cat "$cid")" >/dev/null 2>&1
    fi
  done
  if [[ -n $ENV_PID ]]; then
    kill -TERM "$ENV_PID" 2>/dev/null
    for _ in {1..10}; do
      kill -0 "$ENV_PID" 2>/dev/null || break
      sleep 1
    done
    kill -KILL "$ENV_PID" 2>/dev/null
    wait "$ENV_PID" 2>/dev/null
  fi
  if [[ -n $scratch ]]; then
    rm -rf -- "$scratch" || rc=77
  fi
  timeout 90s docker start "${prior:?}" >/dev/null || exit 78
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

begin_swap() {
  cd "${OMARCHY_GUARD_DIR:?set the directory containing overnight/guard}"
  # shellcheck source=/dev/null
  source overnight/guard
  : "${prior:?missing guard container}" "${card:?missing guard device}"
  idle || exit 75
  exec 8>>"${OMARCHY_LOCK_DIR:?set the shared lock directory}/cycle.lock" 9>>"${OMARCHY_LOCK_DIR:?set the shared lock directory}/gpu0.lock"
  flock -w 4800 8
  flock -n 9
  idle || exit 75
  [[ $(timeout 10s docker inspect -f '{{.Name}}' "$prior") == "/${OMARCHY_PRIOR_NAME:?set the expected service container name}" ]] || exit 75
  if [[ -n $scratch ]]; then
    local listeners
    listeners=$(ss -H -ltn 'sport = :8088 or sport = :30000')
    [[ -z $listeners ]] || exit 75
  fi
  trap restore EXIT
  trap 'exit 130' INT TERM HUP
  date -u > "$OUT/swapping"
  timeout 60s docker stop -t 25 "$prior" >/dev/null
  [[ $(nvidia-smi -i 0 --query-gpu=memory.free --format=csv,noheader,nounits) -ge 84000 ]]
}

[[ ${BASH_SOURCE[0]} == "$0" ]] || return 0
OUT="$RUNS/sft_inkling_$TAG"
TRAJECTORIES=${TRAJECTORIES:-$GYM/datasets/sft_teacher_clean.jsonl}
ANCHORS=${ANCHORS:-$GYM/datasets/general_anchors_text.jsonl}
MIN_SFT_ROWS=${MIN_SFT_ROWS:-480}
[[ $MIN_SFT_ROWS =~ ^[1-9][0-9]*$ && $MIN_SFT_ROWS -ge 480 ]] || exit 64
[[ -s $TRAJECTORIES && -s $ANCHORS ]] || exit 64
prepare
# Freeze the input before counting. A growing teacher file must not change this run.
cp "$TRAJECTORIES" "$OUT/teacher.jsonl"
cp "$ANCHORS" "$OUT/anchors.jsonl"
python3 -B - "$OUT/teacher.jsonl" "$MIN_SFT_ROWS" <<'PY'
import json, sys

with open(sys.argv[1]) as f:
    rows = sum(1 for line in f if line.strip() and json.loads(line)["messages"])
if rows < int(sys.argv[2]):
    sys.exit(f"only {rows} clean trajectories, need {sys.argv[2]}")
print(f"Exp 2 SFT rows={rows}")
PY
(
  begin_swap
  timeout -k 30s "${SFT_TIMEOUT:-2h}" "${client[@]}" --cidfile "$OUT/client.cid" \
    --network none --gpus "device=$card" --shm-size=8g -i "$TRAIN" python3 -B - \
    --trajectories /out/teacher.jsonl --anchors /out/anchors.jsonl --checkpoint /model \
    --chat-template /inkling_chat_template.jinja --output /out/adapters/sft0 \
    --model-class Inkling2LoopForConditionalGeneration \
    --target-modules-regex 'model\.language_model\.layers\.2[0-3]\.self_attn\.[qv]_proj\.linear' \
    --rank 8 --alpha 8 --lr "${LR:-1e-4}" --epochs "${EPOCHS:-2}" --batch-size "${BATCH_SIZE:-1}" \
    --max-length 16384 --render think_off --mix-preset opus55 --device cuda:0 --seed 391 \
    2>&1 <<'PY' | tee "$OUT/sft_train.log"
import torch
from trainer import chat, sft_coldstart

# Inkling samples <|message_model|>. Keep that token supervised, as in Step A0.
torch.manual_seed(391)
sft_coldstart.render_template = lambda tokenizer, messages, tools=None, *, prompt=False: chat.render(
    tokenizer, messages, tools, prompt=prompt
)
sft_coldstart.main()
PY
)
# Merge on CPU after releasing the GPU and locks. Preserve packed expert bytes.
test -s "$OUT/adapters/sft0/sft_training_stats.json"
timeout -k 30s 30m "${client[@]}" --network none -e NVIDIA_VISIBLE_DEVICES=void "$TRAIN" python3 -B -m trainer.inkling_export \
  /model /out/adapters/sft0 /out/merged_sft0
test -s "$OUT/merged_sft0/export_manifest.json"
(cd "$OUT" && sha256sum adapters/sft0/adapter_{config.json,model.safetensors} \
  merged_sft0/{export_manifest.json,model-00001-of-00001.safetensors} > sft0.sha256)
echo "Exp 2 SFT complete. INIT_ADAPTER=$OUT/adapters/sft0"
