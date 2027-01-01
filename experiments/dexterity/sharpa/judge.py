"""Private evaluator. Never expose samples or derived flags to a policy."""

import mujoco as mj
import numpy as np
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation

DIGITS = ("thumb", "index", "middle", "ring", "pinky")


def category(name):
    if name.startswith("r_"):
        for i, f in enumerate(DIGITS):
            if name.startswith("r_" + f + "_"):
                return i if name.endswith("_DP") else 5 + i
        return 10
    if name.startswith("l_") or name.endswith("_L"):
        return 11
    if name == "base":
        return 12
    if name == "world":
        return 13
    if name == "socket":
        return 14
    return 15


class Recorder:
    def __init__(self, m, t):
        labels = [m.body(i).name for i in m.geom_bodyid]
        targets = {5: ("key1",), 6: ("slider",)}.get(t, ("object",))
        self.codes = [
            -1 if n in targets else -2 if n == "rail" else category(n) for n in labels
        ]
        self.w = m.body("r_wrist").id
        self.samples = []

    def append(self, m, d):
        # Distal, proximal, palm, left, base, table, socket, other, rail, normal sums.
        x = np.zeros(17 + 15 + 12)
        force = np.zeros(6)
        for i, c in enumerate(d.contact):
            a, b = self.codes[c.geom1], self.codes[c.geom2]
            if a >= 0 and b >= 0:
                continue
            if a > b:
                a, b = b, a
                sign = -1
            else:
                sign = 1
            if b < 0:
                continue
            mj.mj_contactForce(m, d, i, force)
            if a == -2:
                if b < 11:
                    x[16] += force[0]
                continue
            x[b] += force[0]
            if b < 5:
                x[17 + 3 * b : 20 + 3 * b] += sign * c.frame[:3] * force[0]
        x[-12:-9] = d.xpos[self.w] * 1000
        x[-9:] = d.xmat[self.w]
        self.samples.append(x)


def consecutive(a, n):
    s = np.r_[0, np.cumsum(a)]
    y = np.zeros(len(a), bool)
    if len(a) >= n:
        y[n - 1 :] = s[n:] - s[:-n] == n
    return y


def norm(x):
    return np.linalg.norm(x, axis=-1)


def rot(q):
    return Rotation.from_quat(q, scalar_first=True).as_matrix()


def rel(r, x):
    return np.einsum("nji,nj->ni", r, x)


def overlap(q):
    # Orthogonal footprint intersection, including relative yaw and tilt.
    def footprint(start):
        pts = np.array(
            [[x, y, z] for x in (-20, 20) for y in (-20, 20) for z in (-20, 20)]
        )
        v = pts @ rot(q[start + 3 : start + 7]).T + q[start : start + 3] * 1000
        return v[ConvexHull(v[:, :2]).vertices, :2]

    a = footprint(58)
    b = footprint(65)
    area = ConvexHull(a).volume
    for p, e in zip(b, np.roll(b, -1, axis=0) - b):
        out = []
        h = (a[:, 1] - p[1]) * e[0] - (a[:, 0] - p[0]) * e[1]
        for j, z in enumerate(a):
            if (h[j] >= 0) != (h[j - 1] >= 0):
                out.append(a[j - 1] + (z - a[j - 1]) * (h[j - 1] / (h[j - 1] - h[j])))
            if h[j] >= 0:
                out.append(z)
        if len(out) < 3:
            return 0.0
        a = np.array(out)
    return float(
        abs(a[:, 0] @ np.roll(a[:, 1], -1) - a[:, 1] @ np.roll(a[:, 0], -1))
        * 0.5
        / area
    )


def evaluate(t, l, q, u, x, goal=None):
    if not (len(q) == len(u) == len(x) and len(q) > 0 and 1 <= t <= 12 and 0 <= l < 3):
        raise ValueError("incomplete trajectory")
    if not all(np.isfinite(a).all() for a in (q, u, x)):
        raise ValueError("invalid physics")
    w = x[:, -12:-9]
    r = x[:, -9:].reshape(-1, 3, 3)
    force = x[:, :5] + x[:, 5:10]
    fingers = force > 0.015
    hand = x[:, :11].sum(1) > 0.005
    conditions = {"left": np.maximum.accumulate(x[:, 11]) < 0.01}
    if 5 <= t <= 8:
        conditions["locked"] = (
            np.maximum.accumulate(norm(u[:, 29:36] - u[0, 29:36])) < 1e-7
        )
    metrics = {}
    if t in (5, 6):
        f = t - 4
        value = q[:, 58 + (t == 5)] * 1000
        pressed = x[:, f] > 0.01
        other = x[:, :11].sum(1) - force[:, f]
        conditions.update(correct=np.maximum.accumulate(other) < 0.015, free=~hand)
        if t == 5:
            conditions.update(
                press=np.maximum.accumulate(consecutive(pressed & (value >= 4), 200)),
                adjacent=np.maximum.accumulate(q[:, [58, 60]].max(1)) < 0.004,
                released=value <= 2,
            )
        else:
            conditions.update(
                push=np.maximum.accumulate(pressed),
                rail=np.maximum.accumulate(x[:, 16]) < 0.01,
                target=abs(value - 25) <= [6, 4, 2][l],
            )
        metrics.update(peak=value.max(), end=value[-1])
    else:
        p = q[:, 58:61] * 1000
        h = rot(q[:, 61:65])
        tilt = np.rad2deg(np.arccos(np.clip(h[:, 2, 2], -1, 1)))
        dp = p - p[0]
        local = rel(r, p - w)
        clear = x[:, 12:16].sum(1) < 0.005
        held = fingers[:, 0] & fingers[:, 1:].any(1)
        metrics.update(x=p[-1, 0], y=p[-1, 1], z=p[-1, 2], tilt=tilt[-1])
        if t <= 4:
            lift = dp[:, 2] >= (30 if t == 2 else 20)
            conditions.update(lift=lift, clear=clear)
            if t <= 2:
                conditions["wrap"] = held & (fingers[:, 1:].sum(1) >= 2)
                if t == 1:
                    good = lift & clear & conditions["wrap"]
                    reset = np.maximum.accumulate(np.where(~good, np.arange(len(q)), 0))
                    dist = norm((p - p[reset])[:, :2])
                    conditions.update(
                        target=norm((p - goal)[:, :2]) <= 10,
                        travel=dist >= [50, 75, 100][l] - 10,
                    )
                    metrics["travel"] = dist[-1]
                else:
                    # Project local displacement onto gravity at the start of the hold.
                    j = np.maximum(np.arange(len(q)) - 2999, 0)
                    slip = np.abs(np.einsum("ni,ni->n", local - local[j], r[j, 2]))
                    metrics["slip"] = slip[-1]
            else:
                n = t - 1
                normals = x[:, 17:32].reshape(-1, 5, 3)
                a = normals[:, 0]
                b = normals[:, 1:n].sum(1)
                conditions.update(
                    distal=(x[:, :n] > 0.015).all(1),
                    others=x[:, n:11].sum(1) < 0.01,
                    opposition=(a * b).sum(1) <= -0.5 * norm(a) * norm(b),
                )
        if t in (7, 8):
            B = r.transpose(0, 2, 1) @ h
            v = Rotation.from_matrix(B @ B[0].T).as_rotvec(degrees=True)
            conditions.update(
                held=held,
                unassisted=np.minimum.accumulate(clear),
                retained=~np.maximum.accumulate(consecutive(~hand, 20)),
            )
            if t == 7:
                turn = v[:, 0]
                conditions.update(
                    turn=abs(turn - [15, 30, 45][l]) <= 5,
                    drift=norm(local - local[0]) <= 8,
                )
                metrics.update(turn=turn[-1], drift=norm(local[-1] - local[0]))
            else:
                shift = (local - local[0]) @ B[0, :, 0]
                conditions.update(
                    slide=abs(shift - [10, 20, 30][l]) <= 3, angle=norm(v) <= 30
                )
                metrics.update(slide=shift[-1], angle=norm(v[-1]))
        if t in (9, 10):
            half = 40 if t == 9 else 35
            tip = p - h[:, :, 2] * half
            depth = (35 if t == 9 else 30) - tip[:, 2]
            # Both bottom and mouth must fall inside the bore. Reject passing beside it.
            mid = tip + h[:, :, 2] * (depth / np.maximum(h[:, 2, 2], 0.01))[:, None]
            conditions.update(
                depth=depth >= (20 if t == 9 else 15), upright=h[:, 2, 2] > 0
            )
            if t == 9:
                conditions.update(
                    axis=tilt <= 5,
                    inside=np.maximum(
                        norm((tip - goal)[:, :2]), norm((mid - goal)[:, :2])
                    )
                    <= [4, 2, 1][l] + 0.15,
                )
            else:
                yaw = np.rad2deg(np.arctan2(h[:, 1, 0], h[:, 0, 0])) - [10, 20, 35][l]
                err = abs((yaw + 45) % 90 - 45)
                margin = 14.5 - 12.5 * (
                    np.cos(np.deg2rad(err)) + np.sin(np.deg2rad(err))
                )
                conditions.update(
                    yaw=err <= 4,
                    inside=np.maximum(
                        abs((tip - goal)[:, :2]), abs((mid - goal)[:, :2])
                    ).max(1)
                    <= margin + 0.15,
                )
                metrics["yaw_error"] = err[-1]
            metrics.update(depth=depth[-1])
        if t in (11, 12):
            support = x[:, 13 if t == 11 else 12] > 0.01
            # A sleeping pair can lose the reported force after seating.
            seated = (
                (abs(p[:, 2]) < 0.2)
                if t == 11
                else (abs(p[:, 2] - q[:, 67] * 1000 - 40) < 0.2)
            )
            last = np.maximum.accumulate(np.where(support, np.arange(len(q)), -1))
            support |= seated & (last >= 0) & (norm(p - p[last]) < 0.15)
            touched = np.maximum.accumulate(np.where(hand, np.arange(len(q)), 0))
            away = norm(w - w[touched])
            conditions.update(free=~hand, supported=support, away=away >= 50)
            metrics["withdraw"] = away[-1]
            if t == 11:
                dist = norm((p - goal)[:, :2])
                conditions.update(
                    tilt=tilt <= 10,
                    target=dist <= [20, 10, 5][l],
                    landed=np.maximum.accumulate(support & hand),
                )
                metrics["radius"] = dist[-1]
            else:
                motion = norm(q[:, 65:68] - q[0, 65:68]) * 1000
                ratios = np.zeros(len(q))
                for i in np.where(support & ~hand & (away >= 50))[0]:
                    ratios[i] = overlap(q[i])
                conditions.update(
                    base=np.maximum.accumulate(motion) <= 3,
                    stack=ratios >= [0.60, 0.75, 0.90][l],
                    no_table=x[:, 13] < 0.005,
                )
                metrics.update(ratio=ratios[-1], base_shift=motion.max())
    if t not in (5, 6):
        # Short-window motion, without imposing an absolute tilt on grasp tests.
        k = np.maximum(np.arange(len(q)) - 100, 0)
        travel = norm(p - p[k])
        angle = Rotation.from_matrix(h @ h[k].transpose(0, 2, 1)).magnitude()
        conditions["steady"] = (travel <= 2) & (angle <= 0.02)
    ok = np.logical_and.reduce(list(conditions.values()))
    valid = consecutive(ok, 3000)
    if t == 2:
        for end in np.flatnonzero(valid):
            a = end - 2999
            if np.ptp(local[a : end + 1] @ r[a, 2]) > 5:
                valid[end] = False
    return {
        "success": bool(valid.any()),
        "first_ms": int(valid.argmax() + 1) if valid.any() else None,
        "failures": {
            k: int((~v[-3000:]).sum())
            for k, v in conditions.items()
            if not v[-3000:].all()
        },
        "measures": {k: round(float(v), 4) for k, v in metrics.items()},
    }
