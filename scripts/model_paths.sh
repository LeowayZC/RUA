# Source this file in Bash with RUA_MODEL_ROOT set to a mounted, verified store.
# Publish locations only. Do not start services or write to the model directory.
if [[ ${RUA_MODEL_ROOT:-} != /* || ! -s "$RUA_MODEL_ROOT/SHA256SUMS" ]]; then
  echo 'Expected an absolute RUA_MODEL_ROOT with a nonempty SHA256SUMS' >&2
  return 2
fi
export MODELS_9B="${RUA_MODEL_ROOT%/}/Fast-RUA-9B-SFT"
export DRAFT_9B="${RUA_MODEL_ROOT%/}/Qwen3.5-9B-DFlash"
export MODELS_27_SFT="${RUA_MODEL_ROOT%/}/Fast-RUA-27B-SFT"
export MODELS_27_REAL="${RUA_MODEL_ROOT%/}/Fast-RUA-27B-Real"
export MODELS_27_RL="${RUA_MODEL_ROOT%/}/Fast-RUA-27B-RL"
export DRAFT_27="${RUA_MODEL_ROOT%/}/Qwen3.8-27B-DFlash2"
export SAM3_CHECKPOINT_PATH="${RUA_MODEL_ROOT%/}/SAM3/sam3.pt"
export SPAR_CPT="${RUA_MODEL_ROOT%/}/SPAR-9B-CPT"
export SPAR_COSFT="${RUA_MODEL_ROOT%/}/SPAR-9B-CoSFT"
export SPAR_LIBERO="${RUA_MODEL_ROOT%/}/SPAR-9B-RL-LIBERO-Fast"
export SPAR_ROBODOJO="${RUA_MODEL_ROOT%/}/SPAR-9B-RL-RoboDojo"
export QWEN_9B_BASE="${RUA_MODEL_ROOT%/}/Qwen3.5-9B"
export QWEN_27B_BASE="${RUA_MODEL_ROOT%/}/Qwen3.8-27B"
