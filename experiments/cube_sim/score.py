"""Offline checks for the 1 kHz two-arm MuJoCo trace. All lengths in m unless labeled."""

import numpy as np


def score(q, f, other):
    """Layout: 2 x (6 joints,2 fingers), free cube xyz+wxyz. Forces in N."""
    q, f, other = (np.asarray(a, dtype=float) for a in (q, f, other))
    n = len(q)
    if n < 1250 or q.shape != (n, 23) or f.shape != (n, 3) or other.shape != (n,):
        raise ValueError(
            "Expected 250 ms reset and at least one second of observations"
        )
    if not all(np.isfinite(a).all() for a in (q, f, other)) or np.any(f < 0):
        raise ValueError("Nonfinite observation or negative normal force")
    if np.max(abs(np.linalg.norm(q[:, 19:], axis=1) - 1)) > 1e-5:
        raise ValueError("Invalid object orientation")
    start = q[249, 16:19]
    delta = (q[:, 16:19] - start) * 1000
    right = -delta[:, 1]
    both = np.min(f[:, :2], axis=1) > 0.05
    in_air = both & (f[:, 2] < 0.01) & (delta[:, 2] >= 30)
    # Require a single uninterrupted carry, not two isolated grabs.
    edges = np.flatnonzero(np.diff(np.r_[False, in_air, False])).reshape(-1, 2)
    travel = max((right[b - 1] - right[a] for a, b in edges), default=0.0)
    xy_error = np.linalg.norm(delta[-1, :2] + [0.0, 100.0])
    tail = slice(-1000, None)
    drift = np.linalg.norm(delta[tail] - delta[-1], axis=1).max()
    tilt = np.degrees(
        np.arccos(np.clip(1 - 2 * np.sum(q[tail, 20:22] ** 2, axis=1), -1, 1))
    ).max()
    left = np.abs(q[:, :8] - q[0, :8]).max()
    settled = bool(
        (f[tail, 2] > 0.2).all()
        and (f[tail, :2] < 0.01).all()
        and (q[tail, 14:16].sum(1) > 0.070).all()
        and drift < 1.0
        and np.abs(delta[tail, 2]).max() < 1.0
        and tilt < 5.0
    )
    passed = bool(
        travel >= 80
        and xy_error <= 10
        and settled
        and left < 1e-6
        and not other.any()
        and f[:, :2].max() <= 24
    )
    return {
        "passed": passed,
        "right_mm": float(right[-1]),
        "forward_mm": float(delta[-1, 0]),
        "landing_error_mm": float(xy_error),
        "peak_lift_mm": float(delta[:, 2].max()),
        "airborne_carry_mm": float(travel),
        "bilateral_ms": int(both.sum()),
        "final_stable": settled,
        "drift_mm": float(drift),
        "tilt_deg": float(tilt),
        "max_left_change": float(left),
        "max_pad_N": float(f[:, :2].max()),
        "ticks": n,
    }
