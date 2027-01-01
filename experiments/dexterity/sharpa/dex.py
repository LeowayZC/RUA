"""Simulation-only Sharpa adapter. No judge state in the public action interface."""

import os
from pathlib import Path
import time
import numpy as np
import mujoco as mj
from scipy.spatial.transform import Rotation
from scipy.optimize import least_squares
from scene import load
from snapshot import restore
from judge import Recorder, DIGITS

FINGERS = dict(
    zip(DIGITS, [slice(0, 5), slice(5, 9), slice(9, 13), slice(13, 17), slice(17, 22)])
)
CAM = {"head": "head", "right_wrist": "right", "left_wrist": "left"}
TCP = np.array([0.092, 0.022, 0.138])


def pose(d, body):
    b = d.body(body)
    return b.xpos.copy(), b.xmat.reshape(3, 3).copy()


def tip(d, name):
    x, R = pose(d, "r_" + name + "_DP")
    return x + R @ np.array([0.024 if name == "thumb" else 0.020, 0.006, 0])


def xyz(d, name):
    x, R = pose(d, "r_wrist")
    return R.T @ (tip(d, name) - x) * 1000


def tcp(d, side="right"):
    x, R = pose(d, side[0] + "_wrist")
    return x + R @ TCP, R


def short(v):
    return np.round(v, 4).tolist()


def finite(a):
    a = np.asarray(a, float)
    if not np.isfinite(a).all():
        raise ValueError("nonfinite command")
    return a


def key(s):
    return str(s).lower().removeprefix("right_")


class Dex:
    def __init__(self, t=0, l=0, s=0, diag=0):
        self.t = t
        self.l = l
        self.s = s
        self.diag = diag
        if t:
            self.m, self.d = restore(
                Path(os.environ["DEX_OUT"]) / f"{t:02}-{l}-{s}", t, l
            )
        else:
            self.m = mj.MjModel.from_binary_path(os.environ["DEX_ARM"])
            self.d = mj.MjData(self.m)
            mj.mj_resetDataKeyframe(self.m, self.d, 0)
            # Three recorded starting poses for free-space tests, same across systems.
            self.d.ctrl[29] += [0.0, 0.035, -0.035][s]
            self.d.qpos[:58] = self.d.ctrl
            mj.mj_step(self.m, self.d, nstep=800)
        m, d = self.m, self.d
        self.start = d.qpos[:58].copy()
        self.u0 = d.ctrl.copy()
        self.k = mj.MjData(m)
        self.names = [m.joint(i).name[6:] for i in range(36, 58)]
        self.ids = {key(n): i for i, n in enumerate(self.names)}
        self.lim = np.degrees(m.jnt_range[36:58])
        self.open = m.key_ctrl[0, 36:].copy()
        self.curl = np.minimum(
            m.jnt_range[36:58, 1],
            np.array(
                [1.4, 0, 0.6, 0, 0.95]
                + [1.0, 0.0, 1.0, 0.75] * 3
                + [0.12, 1.0, 0.0, 1.0, 0.75]
            ),
        )
        self.locked = bool(diag) or t in (5, 6, 7, 8)
        self.rng = np.random.default_rng(301 + s)
        self.renderer = None
        self.clock = None
        self.tick = 0
        self.q = []
        self.controls = []
        self.traces = []
        self.calls = []
        self.obs = {}
        self.rec = Recorder(m, t)
        self.tipcodes = [
            next(
                (j for j, f in enumerate(DIGITS) if m.body(i).name == "r_" + f + "_DP"),
                -1,
            )
            for i in range(m.nbody)
        ]
        self.force = np.zeros(5)
        self.contact = np.zeros((5, 5), bool)
        self.touch = []
        self.pregrip = self.aperture()

    def close(self):
        if self.renderer is not None:
            self.renderer.close()
            self.renderer = None

    def aperture(self):
        h = self.curl - self.open
        return float(np.clip(1 - (self.d.qpos[36:58] - self.open) @ h / (h @ h), 0, 1))

    def grip(self, value):
        if isinstance(value, str):
            value = {"open": 1, "close": 0, "closed": 0}[value]
        val = float(finite(value))
        if not 0 <= val <= 1:
            raise ValueError("opening must be in [0,1]")
        if (
            self.t
            and abs(val - self.pregrip) < (0.01 if self.t >= 7 else 1e-5)
            and np.allclose(self.d.ctrl[36:], self.u0[36:], rtol=0, atol=1e-9)
        ):
            return self.u0[36:].copy()
        return self.open * val + self.curl * (1 - val)

    def sense(self):
        m, d = self.m, self.d
        f = np.zeros(5)
        pairs = np.zeros((5, 5), bool)
        vec = np.zeros(6)
        for k, c in enumerate(d.contact):
            i, j = (self.tipcodes[b] for b in m.geom_bodyid[c.geom])
            if max(i, j) < 0:
                continue
            mj.mj_contactForce(m, d, k, vec)
            if i >= 0:
                f[i] += vec[0]
            if j >= 0:
                f[j] += vec[0]
            if min(i, j) >= 0 and vec[0] > 0.01:
                pairs[i, j] = pairs[j, i] = True
        return f, pairs

    def step(self, u):
        d, m = self.d, self.m
        d.ctrl[:] = u
        mj.mj_step(m, d)
        self.tick += 1
        if self.t:
            self.rec.append(m, d)
        if self.tick % 5 == 0:
            f, pairs = self.sense()
            if self.tick % 100 in (0, 35, 65):
                self.touch.append((self.tick + 20, f, pairs))
            if self.touch and self.touch[0][0] <= self.tick:
                _, self.force, self.contact = self.touch.pop(0)
            self.traces.append(
                (self.tick, f, pairs[0].copy(), np.stack([tip(d, n) for n in DIGITS]))
            )
        if self.t or self.tick % 5 == 0:
            self.q.append(d.qpos.copy())
            self.controls.append(u.copy())

    def advance(self, n):
        for _ in range(n):
            self.step(self.d.ctrl)
        if any(w.number for w in self.d.warning):
            raise RuntimeError("simulation warning")

    def resume(self):
        self.clock = time.monotonic()

    def catch_up(self):
        # No artificial normalization. Account for the actual elapsed inference/tool time.
        if self.clock is None:
            return
        n = round((time.monotonic() - self.clock) * 1000)
        self.clock = None
        self.advance(n)

    def trajectory(self, u, ms):
        d, m = self.d, self.m
        if self.locked and not np.allclose(u[29:36], self.u0[29:36], atol=1e-8, rtol=0):
            raise ValueError("wrist locked")
        if not np.allclose(u[:29], self.u0[:29]):
            raise ValueError("left arm locked")
        if (
            not np.isfinite(u).all()
            or np.any(u[29:] < m.jnt_range[29:58, 0] - 1e-7)
            or np.any(u[29:] > m.jnt_range[29:58, 1] + 1e-7)
        ):
            raise ValueError("joint outside range")
        ms = int(ms)
        if not 1 <= ms <= 10000:
            raise ValueError("motion duration out of range")
        prev = d.ctrl.copy()
        arm = not np.array_equal(prev[29:36], u[29:36])
        delay = 85 if arm else 15
        profile = np.arange(1, ms + delay + 1)[:, None]
        z = np.clip((profile - np.r_[np.full(36, 85), np.full(22, 15)]) / ms, 0, 1)
        for a in prev + (u - prev) * z * z * (3 - 2 * z):
            self.step(a)
        if any(w.number for w in d.warning):
            raise RuntimeError("simulation warning")

    def state(self):
        return dict(
            joints_deg=dict(zip(self.names, short(np.degrees(self.d.qpos[36:58])))),
            vel_deg_s=short(np.degrees(self.d.qvel[36:58])),
            forces_N=dict(zip(DIGITS, short(self.force))),
            contacts=dict(zip(DIGITS, (self.force > 0.01).tolist())),
            opening=round(self.aperture(), 3),
        )

    def hand_fk(self):
        return {n: short(xyz(self.d, n)) for n in DIGITS}

    def finger_ik(self, finger, position_mm):
        sl = FINGERS[finger]
        x = finite(position_mm)
        if x.shape != (3,):
            raise ValueError("expected 3D target in wrist frame")
        a = self.k
        a.qpos[:58] = self.d.qpos[:58]
        q = a.qpos[36:58][sl].copy()

        def fun(v):
            a.qpos[36:58][sl] = v
            mj.mj_kinematics(self.m, a)
            return np.r_[xyz(a, finger) - x, (v - q) * 0.1]

        r = least_squares(
            fun,
            np.clip(q, *self.m.jnt_range[36:58][sl].T),
            bounds=self.m.jnt_range[36:58][sl].T,
        )
        if np.linalg.norm(r.fun[:3]) > 2:
            raise ValueError("finger target unreachable")
        return short(np.degrees(r.x))

    def wrist_ik(self, p, r):
        if self.locked:
            raise ValueError("wrist locked for this task")
        d = self.k
        d.qpos[:58] = self.d.qpos[:58]
        q = d.qpos[29:36].copy()

        def fun(v):
            d.qpos[29:36] = v
            mj.mj_kinematics(self.m, d)
            a, b = tcp(d)
            return np.r_[(a - p) * 1000, ((b - r) * 100).ravel(), (v - q) * 0.2]

        fit = least_squares(
            fun,
            np.clip(q, *self.m.jnt_range[29:36].T),
            bounds=self.m.jnt_range[29:36].T,
            max_nfev=50,
        )
        if np.linalg.norm(fit.fun[:12]) > 1.5:
            raise ValueError("TCP unreachable")
        return fit.x

    def command(self, op, *args, **kwargs):
        self.calls.append((self.tick, op, args, kwargs.copy()))
        if op == "get_hand_state":
            return self.state()
        if op == "get_contacts":
            return self.state()["contacts"]
        if op == "get_fingertip_forces":
            return self.state()["forces_N"]
        if op == "hand_fk":
            return self.hand_fk()
        if op == "finger_ik":
            return self.finger_ik(*args, **kwargs)
        if op == "wait":
            n = int(args[0] if args else kwargs["ms"])
            if not 1 <= n <= 40000:
                raise ValueError("invalid wait")
            self.advance(n)
            return self.state()
        ms = kwargs.pop("ms", 400)
        u = self.d.ctrl.copy()
        h = np.degrees(u[36:58])
        if op == "set_joint_positions":
            p = args[0] if args else kwargs["positions"]
            if isinstance(p, dict):
                for name, v in p.items():
                    h[self.ids[key(name)]] = float(v)
            elif np.shape(p) == (22,):
                h = finite(p)
            else:
                raise ValueError("expected joint map or vector of length 22")
        elif op in ("set_joint", "move_joint_delta"):
            name, v = args if args else (kwargs["joint"], kwargs["angle"])
            i = self.ids[key(name)]
            h[i] = float(v) + (h[i] if op == "move_joint_delta" else 0)
        elif op in ("set_finger", "flex_finger", "move_fingertip"):
            finger = args[0] if args else kwargs["finger"]
            sl = FINGERS[finger]
            v = (
                args[1]
                if len(args) > 1
                else kwargs[
                    {
                        "set_finger": "angles",
                        "flex_finger": "amount",
                        "move_fingertip": "position_mm",
                    }[op]
                ]
            )
            if op == "flex_finger":
                if not 0 <= float(v) <= 1:
                    raise ValueError("flex amount must be 0..1")
                v = np.degrees(self.open + float(v) * (self.curl - self.open))[sl]
            elif op == "move_fingertip":
                v = self.finger_ik(finger, v)
            if np.shape(v) != h[sl].shape:
                raise ValueError("wrong joint count")
            h[sl] = finite(v)
        elif op == "open_hand":
            h = np.degrees(self.open)
        else:
            raise ValueError("unknown hand command")
        if np.any(h < self.lim[:, 0] - 0.003) or np.any(h > self.lim[:, 1] + 0.003):
            raise ValueError("outside joint bounds")
        u[36:] = np.radians(np.clip(h, *self.lim.T))
        self.trajectory(u, ms)
        return self.state()

    def view(self, cam="head", depth=False):
        k = (self.tick, cam, depth)
        if k in self.obs:
            return self.obs[k]
        if len(self.obs) > 6:
            self.obs.clear()
        m, d = self.m, self.d
        if self.renderer is None:
            m.vis.quality.shadowsize = 1024
            m.vis.quality.offsamples = 2
            self.renderer = mj.Renderer(m, height=720, width=960)
        renderer = self.renderer
        renderer.update_scene(d, camera=CAM[cam])
        if depth:
            renderer.enable_depth_rendering()
        try:
            a = renderer.render().copy()
        finally:
            if depth:
                renderer.disable_depth_rendering()
        if depth:
            a += self.rng.normal(0, 0.001, a.shape).astype(np.float32)
            a[(self.rng.random(a.shape) < 0.01) | (a > 2.0)] = 0.0
        self.obs[k] = a
        return a
