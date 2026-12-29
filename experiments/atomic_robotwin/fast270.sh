#!/usr/bin/env bash
# Install as fast.sh in the private run directory. The simulation daemon is external.
set -euo pipefail
: "${FAST:?Fast-RUA checkout}" "${SOCKET:?simulation socket}" "${SAM3_URL:?running SAM3 endpoint}"
export MODEL="$1" API_BASE="http://127.0.0.1:$2/v1" MODEL_PATH="" OPENAI_API_KEY=unused
export TASK="$4" SEED="$5" TASK_CONFIG=demo_clean MODE=single MAX_TURNS=40
export RUA_HARNESS_RESULT_DIR="$PWD/$3" OUT_DIR="$PWD/$3" EGL=0
export CUDA_VISIBLE_DEVICES="" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export NO_PROXY=localhost,127.0.0.1 no_proxy=localhost,127.0.0.1
cd "$FAST"
exec bash examples/eval/eval_robotwin.sh --sim-socket "$SOCKET"
