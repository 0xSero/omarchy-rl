#!/usr/bin/env bash
# Authorized swap windows only. Build the canary on CPU before stopping om80.
set -euo pipefail
set +x
umask 077
tag=${1:-$(date -u +%Y%m%dT%H%M%SZ)}
[[ "$tag" =~ ^[A-Za-z0-9_-]+$ ]]
OUT="$HOME/omarchy-rl-runs/cycle09/step_a5_inkling_$tag"
GYM="${OMARCHY_RL_ROOT:-$(pwd)}"
ROOT="$HOME/training/omarchy46"
BASE="$ROOT/models/inkling-2-mini"
TEMPLATE="$ROOT/serve-overrides/inkling_chat_template.jinja"
TRAIN=omarchy-train:trl120
SERVER=lmsysorg/sglang:nightly-dev-cu13-20261205-bba82113
cd "${OMARCHY_GUARD_DIR:?set the directory containing overnight/guard}"
# shellcheck source=/dev/null
source overnight/guard
: "${prior:?missing guard container}" "${card:?missing guard device}"
idle || exit 75
[[ -s "$TEMPLATE" && -s "$BASE/model-00001-of-00001.safetensors" ]]
mkdir -p "$(dirname "$OUT")"
mkdir "$OUT"
mkdir "$OUT/sglang-cache"
scratch=$(mktemp -d "${TMPDIR:-/tmp}"/inkling-a5.XXXXXXXX)
trap 'rm -rf -- "$scratch"' EXIT

client=(docker run --rm --init --pull=never --user "$(id -u):$(id -g)"
  -e HF_HUB_OFFLINE=1 -e HOME=/tmp -e PYTHONPATH=/workspace -e OMP_NUM_THREADS=4
  -w /workspace -v "$GYM:/workspace:ro" -v "$BASE:/model:ro"
  -v "$TEMPLATE:/inkling_chat_template.jinja:ro" -v "$OUT:/out:rw")
timeout -k 30s 30m "${client[@]}" --network none -v "$scratch:/scratch:rw" -i "$TRAIN" python3 -B - <<'PY'
import json
from pathlib import Path
import torch
from safetensors import safe_open
from safetensors.torch import save_file
from trainer.inkling_export import merge_export

torch.manual_seed(391)
adapter = Path("/scratch/adapter")
adapter.mkdir()
mapping, state = {}, {}
with safe_open("/model/model-00001-of-00001.safetensors", framework="pt") as f:
    for kind, proj in (("q", "wq_du"), ("v", "wv_dv")):
        name = f"model.language_model.layers.22.self_attn.{kind}_proj.linear"
        key = f"model.llm.layers.22.attn.{proj}.weight"
        mapping[name] = [key, "same"]
        rows, cols = f.get_slice(key).get_shape()
        state[f"base_model.model.{name}.lora_A.weight"] = torch.randn(8, cols) * 0.05
        state[f"base_model.model.{name}.lora_B.weight"] = torch.randn(rows, 8) * 0.05
(adapter / "adapter_config.json").write_text(json.dumps(dict(r=8, lora_alpha=8, target_modules=list(mapping))))
save_file(state, adapter / "adapter_model.safetensors")
report = merge_export("/model", adapter, "/scratch/canary", key_map=mapping)
if len(report["patched"]) != 2 or not all(v["max_abs_delta"] > 0 for v in report["patched"].values()):
    raise ValueError("ineffective canary")
Path("/out/export_manifest.json").write_text(json.dumps(report, indent=2))
PY

exec 8>>"${OMARCHY_LOCK_DIR:?set the shared lock directory}/cycle.lock" 9>>"${OMARCHY_LOCK_DIR:?set the shared lock directory}/gpu0.lock"
flock -w 4800 8
flock -n 9
idle || exit 75
[[ $(docker inspect -f '{{.Name}}' "$prior") == "/${OMARCHY_PRIOR_NAME:?set the expected service container name}" ]]
listeners=$(ss -H -ltn 'sport = :30000')
[[ -z "$listeners" ]]

restore() {
  local rc=$?
  trap - EXIT
  trap '' INT TERM HUP
  set +e
  for cid in "$OUT/a0.cid" "$OUT/a5.cid" "$OUT/server.cid"; do
    if [[ -s "$cid" ]]; then
      timeout 45s docker stop -t 25 "$(cat "$cid")" >/dev/null 2>&1
    fi
  done
  timeout 90s docker start "$prior" >/dev/null || exit 78
  for _ in {1..120}; do
    if curl --max-time 6 -sf "${OMARCHY_PRIOR_HEALTH:-http://127.0.0.1:18199/health}" >/dev/null &&
       [[ $(timeout 10s docker inspect -f '{{.State.Running}}' "$prior") == true ]]; then
      date -u > "$OUT/restored" || exit 79
      rm -rf -- "$scratch"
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
timeout 60s docker stop -t 25 "$prior" >/dev/null
[[ $(nvidia-smi -i 0 --query-gpu=memory.free --format=csv,noheader,nounits) -ge 84000 ]]

SGLANG_ADMIN_API_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
export SGLANG_ADMIN_API_KEY
timeout 90s docker run -d --rm --init --pull=never --cidfile "$OUT/server.cid" \
  --name omarchy-rl-inkling --gpus "device=$card" --network host --shm-size=8g \
  -e HF_HUB_OFFLINE=1 -v "$BASE:/model:ro" -v "$scratch/canary:/canary:ro" \
  -v "$TEMPLATE:/model/chat_template.jinja:ro" -v "$OUT/sglang-cache:/root/.cache" \
  "$SERVER" python3 -m sglang.launch_server --model-path /model --weight-version ink-base \
  --served-model-name inkling2-mini-rl --tool-call-parser inkling2 --context-length 65536 \
  --mem-fraction-static 0.60 --max-running-requests 24 --chunked-prefill-size 8192 \
  --admin-api-key "$SGLANG_ADMIN_API_KEY" --random-seed 391 --host 127.0.0.1 --port 30000 >/dev/null
for _ in {1..180}; do
  [[ $(timeout 10s docker inspect -f '{{.State.Running}}' "$(cat "$OUT/server.cid")") == true ]]
  curl --max-time 4 -sf http://127.0.0.1:30000/health >/dev/null && break
  sleep 2
done
curl --max-time 4 -sf http://127.0.0.1:30000/health >/dev/null
client+=(--network host -e SGLANG_ADMIN_API_KEY)
timeout -k 30s 15m "${client[@]}" --cidfile "$OUT/a0.cid" "$TRAIN" \
  python3 -B -m trainer.preflight_sglang_lora --model Inkling-2-Mini --checkpoint /model \
  --chat-template /inkling_chat_template.jinja --output /out/a0.json

# Score identical teacher-forced tokens across revisions. An HTTP 200 alone proves nothing.
timeout -k 30s 30m "${client[@]}" --cidfile "$OUT/a5.cid" -i "$TRAIN" python3 -B - <<'PY'
import asyncio
import json
from pathlib import Path

import httpx
from transformers import AutoTokenizer
from trainer.preflight_sglang_lora import RolloutClient, difference, generate, require, summary

async def canary(client, prompts, evidence):
    async def score(version):
        values = []
        for ids in prompts:
            values.extend(await generate(client, ids, 391, version, greedy=True, start=1))
        return values

    async def load(path, version):
        result = await client.post(client.engine + "/update_weights_from_disk",
                                   dict(model_path=path, weight_version=version, flush_cache=True))
        require(result["success"] is True, "weight update rejected")

    base = await score("ink-base")
    try:
        await load("/canary", "ink-canary")
        evidence["change"] = summary(difference(await score("ink-canary"), base))
    finally:
        await load("/model", "ink-restored")
        evidence["rollback"] = summary(difference(await score("ink-restored"), base))
    require(evidence["rollback"]["max_abs_logp_delta"] <= 0.05, "rollback drift")
    require(evidence["change"]["max_abs_logp_delta"] > 0.05, "no change beyond tolerance")
    evidence.update(passed=True, sync="update_weights_from_disk")

async def main():
    report = dict(passed=False, sync="relaunch")
    try:
        tokenizer = AutoTokenizer.from_pretrained("/model", local_files_only=True)
        prompts = [tokenizer.encode(f"Inspect file {i} and describe its permissions and contents.") for i in range(8)]
        async with httpx.AsyncClient(timeout=300, trust_env=False) as http:
            client = RolloutClient(http, tokenizer, "http://127.0.0.1:8088", "http://127.0.0.1:30000",
                                   workers=1, model="inkling2-mini-rl")
            await canary(client, prompts, report)
    finally:
        Path("/out/a5.json").write_text(json.dumps(report, indent=2, allow_nan=False))
        print(report, flush=True)

asyncio.run(main())
PY
