#!/usr/bin/env bash
# Start from the repository root with the frozen Fast-RUA submodule.
set -euo pipefail
if [[ -n ${RUA_MODEL_ROOT:-} ]]; then
  source scripts/model_paths.sh
  MODEL_PATH=$MODELS_9B
  DRAFT_MODEL=$DRAFT_9B
fi
: "${MODEL_PATH:?Path to Fast-RUA-9B-SFT}"
: "${DRAFT_MODEL:?Path to z-lab/Qwen3.5-9B-DFlash}"
test -s "$MODEL_PATH/config.json"
test "$(git -C Fast-RUA rev-parse HEAD)" = 5fcb7f31287f9276d87aa2b83fcdd54bbccd96e1
git -C Fast-RUA diff --quiet HEAD -- serving harness
test "$(git hash-object "$DRAFT_MODEL/config.json")" = 1978b9d9484d7e336501619874b89717aa207593
printf '%s  %s\n' 0a42274b32554f48de1faa0d42824e9c2ceda649c30ae0a731cddf410dd698c7 "$DRAFT_MODEL/model.safetensors" | sha256sum -c -
export MODEL_PATH DRAFT_MODEL
export CUDA_VISIBLE_DEVICES="${CUDA_VISIBLE_DEVICES:-0}" TP_SIZE=1
export HOST=127.0.0.1 PORT="${PORT:-18080}" SERVED_NAME=fast-rua-9b-sft
export SPEC_METHOD=dflash NUM_SPECULATIVE_TOKENS=7 ENABLE_THINKING=false
export MAX_MODEL_LEN=65536 MAX_NUM_SEQS=2 GPU_MEM_UTIL=0.62
export TEMPERATURE=1.0 TOP_P=0.95 HF_HUB_OFFLINE=1
exec bash Fast-RUA/serving/serve_vllm.sh
