#!/usr/bin/env bash
# Authorized GPU 0 windows only. INIT_ADAPTER points at the SFT runner's adapters/sft0.
set -euo pipefail
set +x
# shellcheck source=trainer/run_exp2_sft_inkling.sh
source "$(dirname "${BASH_SOURCE[0]}")/run_exp2_sft_inkling.sh"

OUT="$RUNS/rl_inkling_$TAG"
SERVER=lmsysorg/sglang:nightly-dev-cu13-20261205-bba82113
ENV_PYTHON="${ENV_PYTHON:-$(command -v python3)}"
INIT_ADAPTER=${INIT_ADAPTER:?set INIT_ADAPTER to the absolute path of adapters/sft0}
if [[ -z ${ANCHORS:-} ]]; then
  candidates=("$GYM"/datasets/train_anchors_inkling*.jsonl)
  [[ ${#candidates[@]} -eq 1 ]] || exit 64
  ANCHORS=${candidates[0]}
fi
STEPS=${STEPS:-32}
[[ $INIT_ADAPTER == /*/adapters/sft0 && -x $ENV_PYTHON && -s $ANCHORS ]] || exit 64
[[ $STEPS =~ ^[1-9][0-9]*$ ]] || exit 64
SFT=${INIT_ADAPTER%/adapters/sft0}
(cd "$SFT" && timeout 15m sha256sum -c sft0.sha256)
[[ -s $SFT/merged_sft0/export_manifest.json && -s $INIT_ADAPTER/adapter_model.safetensors ]]
prepare
mkdir "$OUT/rl" "$OUT/sglang-cache" "$OUT/overrides"
cp "$ANCHORS" "$OUT/anchors.jsonl"
cp "$GYM/trainer/configs/omarchy_rl_config.yaml" "$OUT/run_config.yaml"
[[ $(grep -c '[^[:space:]]' "$OUT/anchors.jsonl") -ge $((4 * STEPS)) ]] || exit 65

# bba82113's custom Inkling2 gate bypasses SGLang TopK capture. Bind overrides only
# in this server, recording both fused SM120 and ordinary routes in HF visit order.
# Check the pinned image on CPU before taking the swap window.
timeout 90s docker run --rm --pull=never --network none -e NVIDIA_VISIBLE_DEVICES=void --user "$(id -u):$(id -g)" \
  -v "$OUT/overrides:/overrides:rw" -i "$SERVER" python3 -B - <<'PY'
from importlib.util import find_spec
from pathlib import Path

def patch(root, dest):
    def edit(relative, replacements):
        src = root / relative
        code = src.read_text()
        for old, new in replacements:
            if code.count(old) != 1:
                raise RuntimeError(f"unexpected SGLang source in {relative}: {old}")
            code = code.replace(old, new)
        compile(code, str(src), "exec")
        (dest / src.name).write_text(code)

    edit("state_capturer/routed_experts.py", [
        ("num_layers = model_config.hf_text_config.num_hidden_layers",
         "num_layers = model_config.hf_text_config.num_layer_visits"),
    ])
    edit("models/inkling2.py", [
        ("        mlp = self.mlp(", """        core = self.config.loop_core_layers
        passes = self.config.loop_config["num_passes"]
        extra = passes - 1 if self.layer_id >= core.stop else pass_idx
        self.mlp.route_visit = self.layer_id + extra * len(core)
        mlp = self.mlp("""),
    ])
    edit("models/inkling_common/inkling2_moe.py", [
        ("class Inkling2MoE(nn.Module):", """class Inkling2MoE(nn.Module):
    def capture_routes(self, ids):
        from sglang.srt.state_capturer.routed_experts import get_global_experts_capturer
        get_global_experts_capturer().capture(self.route_visit, ids)
"""),
        ("            return self.experts._forward_sm120_lowm(",
         "            self.capture_routes(ids)\n            return self.experts._forward_sm120_lowm("),
        ("        weights, ids = self.gate(x)", "        weights, ids = self.gate(x)\n        self.capture_routes(ids)"),
    ])
    (dest / "root").write_text(str(root))

patch(Path(find_spec("sglang").origin).parent / "srt", Path("/overrides"))
PY
SRT=$(cat "$OUT/overrides/root")
[[ $SRT == /*/sglang/srt ]]
scratch=$(mktemp -d "${TMPDIR:-/tmp}"/inkling-rl.XXXXXXXX)
trap 'rm -rf -- "$scratch"' EXIT
# The previous export stays live until the replacement is acknowledged.
base_kb=$(du -skL "$BASE" | cut -f1)
free_kb=$(df -Pk "$scratch" | awk 'END {print $4}')
[[ $base_kb -gt 0 && $free_kb -gt $((2 * base_kb + 1048576)) ]]
begin_swap
(
  cd "$GYM"
  export OMARCHY_MODE=local OMARCHY_SPLIT=train OMARCHY_WARM_SIZE=0 OMARCHY_PROFILE=pi_eval_bash
  exec "$ENV_PYTHON" -B -m uvicorn core.server:app --host 127.0.0.1 --port 8088 --workers 1
) > "$OUT/env_server.log" 2>&1 &
ENV_PID=$!
for _ in {1..60}; do
  kill -0 "$ENV_PID"
  curl --max-time 4 -sf http://127.0.0.1:8088/health >/dev/null && break
  sleep 1
done
curl --max-time 4 -sf http://127.0.0.1:8088/health >/dev/null

ADMIN_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
timeout 90s docker run -d --rm --init --pull=never --cidfile "$OUT/server.cid" \
  --gpus "device=${card:?}" --network host --shm-size=8g -e HF_HUB_OFFLINE=1 \
  -v "$SFT/merged_sft0:/model:ro" -v "$scratch:/rl_exports:ro" \
  -v "$TEMPLATE:/model/chat_template.jinja:ro" -v "$OUT/sglang-cache:/root/.cache" \
  -v "$OUT/overrides/routed_experts.py:$SRT/state_capturer/routed_experts.py:ro" \
  -v "$OUT/overrides/inkling2.py:$SRT/models/inkling2.py:ro" \
  -v "$OUT/overrides/inkling2_moe.py:$SRT/models/inkling_common/inkling2_moe.py:ro" \
  "$SERVER" python3 -m sglang.launch_server --model-path /model --weight-version sft0 \
  --served-model-name inkling2-mini-rl --tool-call-parser inkling2 --enable-return-routed-experts \
  --context-length 16384 --mem-fraction-static 0.35 --max-running-requests 8 --chunked-prefill-size 8192 \
  --admin-api-key "$ADMIN_KEY" --random-seed 391 --host 127.0.0.1 --port 30000 >/dev/null
for _ in {1..180}; do
  [[ $(timeout 10s docker inspect -f '{{.State.Running}}' "$(cat "$OUT/server.cid")") == true ]]
  curl --max-time 4 -sf http://127.0.0.1:30000/health >/dev/null && break
  sleep 2
done
curl --max-time 4 -sf http://127.0.0.1:30000/health >/dev/null

export SGLANG_ADMIN_API_KEY="$ADMIN_KEY"
timeout -k 30s "${RL_TIMEOUT:-210m}" "${client[@]}" --cidfile "$OUT/client.cid" \
  --network host --gpus "device=$card" --shm-size=8g -e SGLANG_ADMIN_API_KEY \
  -v "$INIT_ADAPTER:/adapters/sft0:ro" -v "$scratch:/rl_exports:rw" \
  "$TRAIN" python3 -B -m trainer.native --config /out/run_config.yaml \
  --model Inkling-2-Mini --checkpoint /model --init-adapter /adapters/sft0 \
  --chat-template /inkling_chat_template.jinja --no-grad-ckpt --protocol-mode pi_bash \
  --anchors /out/anchors.jsonl --output /out/rl --device cuda:0 \
  --lr "${LR:-7.5e-7}" --start-seed "${START_SEED:-100000}" --steps "$STEPS" \
  2>&1 | tee "$OUT/rl_train.log"
