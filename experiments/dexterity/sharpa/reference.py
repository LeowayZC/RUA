"""Privileged fixed controller used only to validate the physical fixtures."""

import json
import sys

from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot
from scipy.special import softmax

from scene import Path, load, mj, np, os

A0 = np.array([-1.5, -1.4, 1.2, -1.4, 0, -0.36, 0.14])
W = np.array([[0, -1, 0], [0, 0, 1], [-1, 0, 0.0]])


def rx(x):
    return Rot.from_euler("x", x).as_matrix()


def rz(x):
    return Rot.from_euler("z", x).as_matrix()


def mat(d, b):
    return d.body(b).xmat.reshape(3, 3).copy()


def pos(d, b):
    return d.body(b).xpos.copy() * 1000


def quat(r):
    return Rot.from_matrix(r).as_quat(scalar_first=True)


NAMES = ["thumb", "index", "middle", "ring", "pinky"]


def tip(i):
    return "r_" + NAMES[i] + "_DP"


def vertices(m, d, f):
    v = []
    for part in ["DP", "elastomer"]:
        g = m.geom("r_right_" + NAMES[f] + "_" + part)
        a = m.mesh(g.dataid[0])
        v.append(
            m.mesh_vert[a.vertadr[0] : a.vertadr[0] + a.vertnum[0]]
            @ Rot.from_quat(g.quat, scalar_first=True).as_matrix().T
            + g.pos
        )
    from scipy.spatial import ConvexHull

    v = np.vstack(v) * 1000
    return v[ConvexHull(v).vertices]


class Trial:
    def __init__(self, t, l=0, seed=0, verbose=False):
        self.t = t
        self.l = l
        self.seed = seed
        self.verbose = verbose
        self.m = m = load(t, l)
        self.d = d = mj.MjData(m)
        mj.mj_resetDataKeyframe(m, d, 0)
        self.k = mj.MjData(m)
        self.mesh = [vertices(m, d, i) for i in range(3)]
        self.home = d.ctrl.copy()
        self.c = (
            np.array([110.0, -100.0, 0.0])
            + np.array([[0, 0, 0], [9, 7, 0], [-10, 4, 0], [5, -9, 0], [-7, -8, 0]])[
                seed
            ]
        )
        from judge import Recorder

        self.rec = Recorder(m, t)
        self.tr = []
        self.stage = []
        self.ctrl = []
        self.offset = 0

    def ik(self, p, r, q=A0):
        m, d = self.m, self.k

        def err(a):
            d.qpos[29:36] = a
            mj.mj_kinematics(m, d)
            return np.r_[
                pos(d, "r_wrist") - p,
                ((mat(d, "r_wrist") - r) * 100).flatten(),
                (a - q) * 0.25,
            ]

        s = least_squares(err, q, bounds=m.jnt_range[29:36].T, max_nfev=45)
        if np.linalg.norm(s.fun[:12]) > 0.25:
            raise ValueError(("arm IK", p, s.fun[:12]))
        return s.x

    def digits(self, q, targets):
        m, d = self.m, self.k
        d.qpos[:58] = q
        jac = np.zeros((3, m.nv))
        out = q.copy()
        for i, (p, n, force) in enumerate(targets):
            j = [slice(36, 41), slice(41, 45), slice(45, 49)][i]
            x = q[j].copy()

            def err(a, j=j, i=i, n=n, p=p, x=x):
                d.qpos[j] = a
                mj.mj_kinematics(m, d)
                r = mat(d, tip(i))
                v = self.mesh[i] @ r.T
                depth = v @ n
                # Smooth support point of the actual fingertip hull.
                point = pos(d, tip(i)) + softmax(depth * 2.5) @ v
                return np.r_[
                    point - p, (r[:, 0 if i == 0 else 1] - n) * 2.5, (a - x) * 1.0
                ]

            s = least_squares(err, x, bounds=m.jnt_range[j].T, max_nfev=80)
            d.qpos[j] = s.x
            mj.mj_kinematics(m, d)
            mj.mj_comPos(m, d)
            mj.mj_jac(m, d, jac, None, p * 0.001, m.body(tip(i)).id)
            out[j] = s.x + (jac[:, j].T @ force) / m.actuator_gainprm[j, 0]
            if self.verbose:
                print("fit", i, s.x.round(3), s.fun[:3].round(2), out[j].round(3))
        return d.qpos[:58].copy(), np.clip(out, *m.jnt_range[:58].T)

    def refresh(self):
        q = self.d.qpos.copy()
        mj.mj_resetDataKeyframe(self.m, self.d, 0)
        self.d.qpos[:] = q
        mj.mj_forward(self.m, self.d)

    def contacts(self):
        m, d = self.m, self.d
        loads = {}
        for i, c in enumerate(d.contact):
            a, b = [m.body(m.geom_bodyid[g]).name for g in c.geom]
            if "object" not in (a, b) and not any(
                s.startswith(("slider", "key")) for s in (a, b)
            ):
                continue
            f = np.zeros(6)
            mj.mj_contactForce(m, d, i, f)
            if f[0] > 0.001:
                key = b if a in ("object", "slider", "key0", "key1", "key2") else a
                loads[key] = loads.get(key, 0) + round(float(f[0]), 3)
        return {k: round(v, 3) for k, v in loads.items()}

    def status(self, s):
        d = self.d
        info = d.qpos[58:] * 1e3
        if self.t not in (5, 6):
            info = np.r_[
                info[:3],
                Rot.from_matrix(mat(d, "object")).as_euler("xyz", degrees=True),
            ]
        print(s, round(d.time * 1000), info.round(2), self.contacts(), flush=True)

    def run(self, ctrl, label):
        m, d = self.m, self.d
        if not self.tr:
            self.spawn = d.qpos.copy()
        self.stage.append((label, len(self.tr)))
        for a in ctrl:
            d.ctrl[:] = a
            mj.mj_step(m, d)
            self.rec.append(m, d)
            self.tr.append(d.qpos.copy())
            self.ctrl.append(a.copy())
        if any(w.number for w in d.warning):
            raise RuntimeError("unstable")
        if self.verbose:
            self.status(label)

    def move(self, u, n, label):
        a = np.linspace(0, 1, n)[:, None]
        self.run(self.d.ctrl + (u - self.d.ctrl) * a * a * (3 - 2 * a), label)

    def hold(self, n, label):
        self.move(self.d.ctrl.copy(), n, label)

    def shift(self, dp, n, label, yaw=0.0, pivot=None):
        d = self.d
        u = d.ctrl.copy()
        self.k.qpos[:58] = u
        mj.mj_kinematics(self.m, self.k)
        p = pos(self.k, "r_wrist")
        r = mat(self.k, "r_wrist")
        center = p if pivot is None else pivot
        k = 1 + int(n / 60)
        nodes = np.linspace(0, n - 1, k).astype(int)
        a = nodes / (n - 1)
        ctrl = np.tile(u, (n, 1))
        for i, s in enumerate(a * a * (3 - 2 * a)):
            h = rz(yaw * s)
            u[29:36] = self.ik(
                center + h @ (p - center) + s * np.array(dp), h @ r, u[29:36]
            )
            ctrl[nodes[i]] = u
        for i in range(29, 36):
            ctrl[:, i] = np.interp(np.arange(n), nodes, ctrl[nodes, i])
        self.run(ctrl, label)

    def cup(self, extra=0.06):
        t, l, m, d = self.t, self.l, self.m, self.d
        # The historical script supplies only actuator targets. No qpos replay.
        path = (
            Path(os.environ["PREV"])
            / "main"
            / ["d08", "d04", "d05", "d06", "d07"][self.seed]
        )
        with np.load(path / "trace.npz") as z:
            u = z["ctrl"]
            d.qpos[58:60] = z["q0"][58:60]
        ev = {
            e["name"]: e for e in json.loads((path / "run.json").read_text())["events"]
        }
        self.center = d.qpos[58:61] * 1000
        self.goal = self.center + [[50, 75, 100][l] if t == 1 else 30, 0, 0]
        if t != 2:
            m.body("goal").pos[:2] = self.goal[:2] * 0.001
        self.refresh()
        self.hold(1200, "initial")
        i = ev["lift"]["start"]
        self.run(u[:i], "close")
        if t == 2:
            v = d.ctrl.copy()
            v[[37, 38, 40, 45, 47, 49, 51]] += extra * np.array(
                [0.5, 1, 0.5, 0.6, 1, 0.5, 1]
            )
            self.move(v, 350, "secure")
            self.shift([0, 0, 42], 850, "lift")
        else:
            self.run(u[i : ev["transfer"]["start"]], "lift")
            if t == 11:
                self.hold(3300, "preheld")
                self.offset = len(self.tr)
                self.goal = self.center + [30, 0, 0]
                self.shift([30, 0, 0], 850, "translate")
                self.shift([0, 0, -40], 1300, "place")
                self.hold(300, "land")
                a, b = ev["release"]["start"], ev["release"]["end"]
                rel = u[a:b].copy()
                rel[:, 29:36] = d.ctrl[29:36]
                self.run(rel, "release")
                self.shift([0, 0, 110], 1400, "withdraw")
            else:
                self.shift([[51, 76, 101][l], 0, 0], 1200, "translate")
        self.hold(3300, "finish")

    def panel(self, angle=0.0):
        t, l, m, d = self.t, self.l, self.m, self.d
        q = self.home.copy()
        p = self.c + [23, -185, 195]
        q[29:36] = self.ik(p, W)
        q[36:41] = [0.72, -0.15, 0.12, 0, 0.52]
        for j in [41, 45, 49, 54]:
            q[j : j + 4] = [0.45, 0, 1.45, 1.0]
        i = 1 if t == 5 else 2
        j = 41 if t == 5 else 45
        q[j : j + 4] = [0.48, 0, 0.16, 0.12] if t == 5 else [1.12, 0, 0.48, 0.12]
        d.qpos[:58] = q
        d.ctrl[:] = q
        mj.mj_kinematics(m, d)
        v = self.mesh[i] @ mat(d, tip(i)).T + pos(d, tip(i))
        end = q.copy()
        if t == 5:
            self.center = v[v[:, 2].argmin()] + np.array(
                [3 if self.seed % 2 == 0 else -3, -11, -19]
            )
            for a in range(3):
                m.body("key" + str(a)).pos[:] = (
                    self.center + [(a - 1) * [30, 24, 20][l], 0, 0]
                ) * 0.001
            m.body("panel").pos[:] = (self.center - [0, 0, 19]) * 0.001
            m.body_gravcomp[m.jnt_bodyid[58:61]] = 1
            end[j] += 0.32 + angle
            end[j + 1] = -0.034 if self.seed % 2 == 0 else 0.034
        else:
            self.center = v[v[:, 1].argmin()] + [0, -15, -5]
            m.body("slider").pos[:] = self.center * 0.001
            m.jnt_axis[58] = [0, -1, 0]
            m.body("rail").pos[:] = (self.center + [0, -30, -12.5]) * 0.001
            m.body("rail").quat[:] = quat(rz(np.pi / 2))
            m.body("goal").pos[:] = (self.center + [14, -25, -7.7]) * 0.001
            end[j] += 0.331 + angle
        self.refresh()
        d.ctrl[:] = q
        self.hold(700, "initial")
        self.move(end, 800, "press")
        self.hold(400, "stay")
        self.move(q, 800, "release")
        self.hold(3200, "finish")

    def solve(self, *params):
        if self.t in (1, 2, 11):
            self.cup(*params)
        elif self.t in (5, 6):
            self.panel(*params)
        else:
            self.pinch(*params)

    def pinch(self, h=92, z=138, tilt=-0.21, F=1.0, delta=0):
        t, l, m, d = self.t, self.l, self.m, self.d
        y = (
            [17.5, 12.5, 7.5][l]
            if t == 3
            else [25, 20, 15][l]
            if t == 4
            else {7: 17.5, 8: 7.5, 9: 10, 10: 12.5, 12: 20}[t]
        )
        halfheight = {3: y, 4: 6, 7: 17.5, 8: 7.5, 9: 40, 10: 35, 12: 20}[t]
        bottom = {
            3: 0,
            4: 30,
            7: 150 - halfheight,
            8: 150 - halfheight,
            9: 65,
            10: 60,
            12: 80,
        }[t]
        c = self.c.copy()
        c[2] = bottom + halfheight
        d.qpos[58:61] = c / 1000
        self.center = c
        if t == 4:
            m.body("stand").pos[:2] = c[:2] * 0.001
        if t in (9, 10, 12):
            self.goal = c.copy() + [15 if t == 9 else 10 if t == 10 else 20, 0, 0]
            if t == 12:
                d.qpos[65:67] = self.goal[:2] * 0.001
            else:
                m.body("socket").pos[:2] = self.goal[:2] * 0.001
                if t == 10:
                    m.body("socket").quat[:] = quat(rz(np.deg2rad([10, 20, 35][l])))
        self.refresh()
        g = c + [0, 0, delta + {9: 22, 10: 18, 12: 4}.get(t, 0)]
        r = rx(tilt) @ W
        p = g - r @ np.array([h, 22, z])
        q = self.home.copy()
        q[29:36] = self.ik(p, r)
        q[36:49] = [
            1.62,
            -0.19,
            -0.24,
            0.28,
            1.3,
            0.84,
            0.08,
            0.66,
            0.4,
            0.8,
            -0.08,
            0.68,
            0.44,
        ]
        q[49:] = [0.1, 0, 0.7, 0.58, 0.06, 0.1, 0, 0.7, 0.5]
        is2 = t == 3
        if is2:
            q[45:49] = [0.12, 0.16, 0.8, 0.4]

        def targets(gap, force):
            rows = []
            for i in range(2 if is2 else 3):
                a = 0 if is2 or i == 0 else (-1 if i == 1 else 1)
                x = a * min(9, y * 0.54 if t in (4, 9) else 9)
                b = np.sqrt(y * y - x * x) if t in (4, 9) else y
                n = np.array(
                    [-x / y if t in (4, 9) else 0.0, 1.0 if i == 0 else -b / y, 0.0]
                )
                target = g + np.array([x, -y if i == 0 else b, 0]) - gap * n
                rows.append(
                    (
                        target,
                        n,
                        force
                        * (n * (1 if i == 0 or is2 else 0.5 * y / b) + [0, 0, 0.1]),
                    )
                )
            return rows

        init, cmd = self.digits(q, targets(0, F))
        self.grip = init
        if t in (3, 4):
            _pre, op = self.digits(init, targets(6, 0))
            mj.mj_forward(m, d)
            self.hold(700, "initial")
            up = op.copy()
            up[29:36] = self.ik(p + [0, 0, 110], r)
            self.move(up, 1400, "approach")
            self.shift([0, 0, -110], 1100, "descend")
            self.move(init, 450, "close")
            self.move(cmd, 220, "grip")
            self.shift([0, 0, 35], 750, "lift")
        else:
            d.qpos[:58] = init
            d.ctrl[:] = cmd
            mj.mj_forward(m, d)
            if self.verbose:
                self.status("spawn")
            self.hold(400, "settle")
            self.hold(3000, "preheld")
            self.offset = len(self.tr)
            if t in (9, 10, 12):
                a = 0 if t != 10 else np.deg2rad([10, 20, 35][l])
                self.shift(self.goal - pos(d, "object"), 1000, "align", a, c)
                dz = {9: 55, 10: 50, 12: 40}[t]
                self.shift([0, 0, -dz], 1100, "lower")
                if t == 12:
                    self.move(init_with_arm(init, d.ctrl), 300, "unload")
                    op = self.digits(init, targets(8, 0))[1]
                    self.move(init_with_arm(op, d.ctrl), 650, "release")
                    self.shift([0, 0, 80], 1000, "withdraw")
            if t in (7, 8):
                for s in np.linspace(0.1, 1, 10):
                    a = (
                        Rot.from_rotvec(
                            r[:, 0] * np.deg2rad([15, 30, 45][l]) * s
                        ).as_matrix()
                        if t == 7
                        else np.eye(3)
                    )
                    shift = np.array([[10, 20, 30][l] * s if t == 8 else 0, 0, 0])
                    out = [
                        (a @ (b - g) + g + shift, a @ n, a @ f)
                        for b, n, f in targets(0, F)
                    ]
                    init, ctrl = self.digits(init, out)
                    self.move(ctrl, 130, "adjust")
        self.hold(3200, "finish")


def init_with_arm(q, u):
    a = q.copy()
    a[29:36] = u[29:36]
    return a


if __name__ == "__main__":
    a = Trial(int(sys.argv[1]), int(sys.argv[2]), verbose=True)
    a.solve(*map(float, sys.argv[3:]))
