#!/usr/bin/env bash
# Read-only information. No driver installation, downloads, model requests or benchmarks.
set -u
uname -sm
if command -v nproc >/dev/null; then nproc; fi
for f in /sys/fs/cgroup/cpu.max /sys/fs/cgroup/memory.max; do
  if [ -r "$f" ]; then printf '%s ' "$f"; cat "$f"; fi
done
df -h . /dev/shm 2>/dev/null || true
if command -v nvidia-smi >/dev/null; then
  nvidia-smi --query-gpu=index,name,memory.total,memory.free,driver_version --format=csv
fi
if command -v ppu-smi >/dev/null; then
  ppu-smi | head -20
else
  command -v nvidia-smi >/dev/null || echo "No nvidia-smi or ppu-smi on PATH"
fi
if command -v lspci >/dev/null; then lspci | grep -Ei 'VGA|3D controller|Display controller|accelerator'; fi
if command -v vulkaninfo >/dev/null; then
  vulkaninfo --summary 2>/dev/null | grep -E 'deviceName|driverName|driverInfo'
else
  echo 'vulkaninfo not found (Vulkan support still undetermined)'
fi
if [ -r /usr/local/PPU_SDK/release.yaml ]; then
  head -15 /usr/local/PPU_SDK/release.yaml
fi
if command -v nvcc >/dev/null; then nvcc --version | tail -2; fi
if command -v python3 >/dev/null; then
  python3 - <<'PY'
try:
    import torch
    print("torch", torch.__version__, "CUDA interface", torch.version.cuda, "devices", torch.cuda.device_count())
    for i in range(torch.cuda.device_count()):
        print(i, torch.cuda.get_device_name(i))
except Exception as e:
    print("PyTorch device check unavailable:", e)
PY
fi
if [ "${1:-}" = "--libero" ]; then
  root="$(cd "$(dirname "$0")/.." && pwd)"
  PYTHONPATH="$root/PyRUA-Lean/src:${PYTHONPATH:-}" PYTHONDONTWRITEBYTECODE=1 LIBGL_ALWAYS_SOFTWARE=1 python3 - <<'PY'
import os
import numpy as np
from pyrualean.hosts.libero_scene import configure_rendering
os.environ.pop("PYRUALEAN_LIBERO_EGL_DEVICE", None)
print(configure_rendering("cpu"))
import mujoco
from OpenGL import GL
model = mujoco.MjModel.from_xml_string('<mujoco><worldbody><geom type="sphere" size="0.1" rgba="1 0 0 1"/></worldbody></mujoco>')
data = mujoco.MjData(model)
mujoco.mj_forward(model, data)
with mujoco.Renderer(model, height=120, width=160) as renderer:
    renderer.update_scene(data)
    rgb = renderer.render()
    print("GL renderer:", GL.glGetString(GL.GL_RENDERER))
    renderer.enable_depth_rendering()
    depth = renderer.render()
    if np.ptp(rgb) == 0 or not np.isfinite(depth).all() or np.ptp(depth) <= 0:
        raise RuntimeError("Invalid RGB or depth buffer")
print("MuJoCo RGB + depth passed. For LIBERO try --mesa-index", os.environ["MUJOCO_EGL_DEVICE_ID"])
PY
fi
