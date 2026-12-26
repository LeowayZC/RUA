"""MuJoCo only. The object has six free degrees of freedom. Never write its state after reset."""

import json
import sys
from pathlib import Path

import mujoco as mj
import numpy as np
from scene import LIMITS, scene
from scipy.interpolate import CubicSpline
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot

DOWN = Rot.from_euler("y", np.pi / 2).as_matrix()


def pose(d, s="r"):
    return d.site(s + "tip").xpos.copy(), d.body(s + "6").xmat.reshape(3, 3).copy()


class Trial:
    def __init__(self, folder, assets, x=0.335, y=-0.215):
        self.out = Path(folder)
        self.out.mkdir()
        m = self.m = mj.MjModel.from_xml_string(scene(assets, x, y))
        self.d = d = mj.MjData(m)
        self.probe = mj.MjData(m)
        self.log = []
        self.stages = []
        self.names = []
        for side, i in [("l", 0), ("r", 8)]:
            q = self.solve(
                [0.285, 0.28 - i * 0.07, 0.235], np.eye(3), [0, 1.0, 1.0, 0, 0, 0], side
            )
            d.ctrl[i : i + 8] = [*q, 0.041, 0.041]
        d.qpos[:16] = d.ctrl
        mj.mj_forward(m, d)
        self.ids = {m.geom(n).id: n for n in ("r7pad", "r8pad", "block", "table")}
        self.hold(0.25, "Ready")

    def solve(self, xyz, rot, q, s="r"):
        m = self.m
        d = self.probe
        off = 8 if s == "r" else 0

        def residual(v):
            d.qpos[off : off + 6] = v
            mj.mj_kinematics(m, d)
            R = d.body(s + "6").xmat.reshape(3, 3)
            return np.r_[
                d.body(s + "6").xpos + 0.155 * R[:, 0] - xyz,
                Rot.from_matrix(rot.T @ R).as_rotvec() * 0.16,
            ]

        r = least_squares(
            residual, q, bounds=np.array(LIMITS[:6]).T, gtol=1e-9, max_nfev=35
        )
        if np.linalg.norm(r.fun) > 0.0003:
            raise ValueError(
                f"IK residual {np.linalg.norm(r.fun):.5f} at {np.round(xyz, 4)}"
            )
        return r.x

    def tick(self, label):
        m, d = self.m, self.d
        if not self.names or self.names[-1] != label:
            self.stages.append([len(self.log), label])
            self.names.append(label)
        mj.mj_step(m, d)
        force = np.zeros(3)
        other = 0
        for k in range(d.ncon):
            c = d.contact[k]
            a, b = [self.ids.get(g, "other") for g in c.geom]
            if "block" in (a, b):
                who = b if a == "block" else a
                if who in ("r7pad", "r8pad", "table"):
                    f = np.zeros(6)
                    mj.mj_contactForce(m, d, k, f)
                    force[("r7pad", "r8pad", "table").index(who)] += f[0]
                else:
                    other += 1
            else:
                other += 1
        self.log.append((d.qpos.copy(), d.ctrl.copy(), force, other))

    def hold(self, duration, label):
        for _ in range(round(1000 * duration)):
            self.tick(label)
        mj.mj_forward(self.m, self.d)

    def move(self, goal, R, duration, label, grip=None):
        d = self.d
        xyz, a = pose(d)
        steps = round(duration * 1000)
        rot = Rot.from_matrix(a.T @ R).as_rotvec()
        ts = np.linspace(0, 1, max(4, int(duration / 0.035)))
        q = d.ctrl[8:14].copy()
        qs = []
        for t in ts:
            u = t * t * t * (10 - 15 * t + 6 * t * t)
            q = self.solve(
                xyz + u * (goal - xyz), a @ Rot.from_rotvec(u * rot).as_matrix(), q
            )
            qs.append(q)
        ctrl = CubicSpline(ts, qs)(np.arange(1, steps + 1) / steps)
        if (
            np.max(np.abs(np.diff(ctrl, axis=0))) > 0.008
            or (ctrl < np.array(LIMITS[:6])[:, 0]).any()
            or (ctrl > np.array(LIMITS[:6])[:, 1]).any()
        ):
            raise ValueError("Joint limit or speed")
        gap = d.ctrl[14]
        for i, v in enumerate(ctrl):
            d.ctrl[8:14] = v
            if grip is not None:
                d.ctrl[14:16] = gap + (grip - gap) * min(1, (i + 1) / min(steps, 250))
            self.tick(label)
            if (
                self.log[-1][3]
                or np.max(self.log[-1][2][:2]) > 24
                or np.max(d.qpos[14:16]) > 0.0441
            ):
                d.ctrl[8:14] = d.qpos[8:14]
                raise ValueError("Unplanned contact or jaw overload")
        self.hold(0.075, label)

    def record(self):
        q, u, f, other = map(np.asarray, zip(*self.log))
        np.savez_compressed(self.out / "trace.npz", q=q, u=u, f=f, other=other)
        (self.out / "phases.json").write_text(json.dumps(self.stages))
        from score import score

        result = score(q, f, other)
        (self.out / "result.json").write_text(json.dumps(result, indent=2))
        print(json.dumps(result))
        return result


def script(e, x, y):
    for label, a, b, z, t, grip in [
        ("Approach", x, y, 0.125, 1.45, None),
        ("Lower", x, y, 0.023, 0.83, None),
        ("Grip", x, y, 0.023, 0.38, 0.004),
        ("Lift", x, y, 0.093, 0.70, None),
        ("Transfer", x, y - 0.1, 0.093, 1.0, None),
        ("Set down", x, y - 0.1, 0.023, 0.78, None),
        ("Release", x, y - 0.1, 0.023, 0.37, 0.041),
        ("Retract", x, y - 0.1, 0.155, 0.90, None),
    ]:
        e.move(np.array([a, b, z]), DOWN, t, label, grip)
    e.hold(1.0, "Check stability")
    return e.record()


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit("Usage: trial.py NEW_DIRECTORY ASSETS X_M Y_M")
    x, y = map(float, sys.argv[3:5])
    e = Trial(sys.argv[1], sys.argv[2], x, y)
    script(e, x, y)
