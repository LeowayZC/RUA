"""Recreate each starting state with the original servo prelude, sleep and contacts."""

import hashlib

import mujoco as mj
import numpy as np

from scene import load

FIELDS = ("body_pos", "body_quat", "body_gravcomp", "jnt_axis")


def restore(out, t, l):
    m = load(t, l)
    for name in FIELDS:
        getattr(m, name)[:] = np.load(out / (name + ".npy"), allow_pickle=False)
    d = mj.MjData(m)
    mj.mj_resetDataKeyframe(m, d, 0)
    d.qpos[:] = np.load(out / "spawn.npy")
    u = np.load(out / "prelude.npy", allow_pickle=False)
    d.ctrl[:] = u[0]
    mj.mj_forward(m, d)
    for row in u:
        d.ctrl[:] = row
        mj.mj_step(m, d)
    return m, d


def freeze(a, out, off):
    digest = hashlib.sha256()
    for field in FIELDS + ("spawn", "prelude"):
        v = (
            a.spawn
            if field == "spawn"
            else np.array(a.ctrl[:off])
            if field == "prelude"
            else getattr(a.m, field)
        )
        np.save(out / (field + ".npy"), v)
        digest.update(v.tobytes())
    m, d = restore(out, a.t, a.l)
    if not np.array_equal(d.qpos, a.tr[off - 1]):
        raise RuntimeError("restored state mismatch")
    for i in range(off, off + 100):
        d.ctrl[:] = a.ctrl[i]
        mj.mj_step(m, d)
        if not np.array_equal(d.qpos, a.tr[i]):
            raise RuntimeError(f"replay mismatch {i - off}")
    return digest.hexdigest()
