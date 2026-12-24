"""Refine a head proposal using two visible edges of an upright tapered cup."""
import cv2
import numpy as np


def _sides(xy, camera, matrix, profile):
    # profile = (height1, radius1, height2, radius2), in mm above the table.
    z0, r0, z1, r1 = profile
    slope = (r1 - r0) / (z1 - z0)
    z = np.linspace(z1 - 5, z0 + 4, 100)
    r = r0 + slope * (z - z0)
    vec = camera[:2] - xy
    angle = np.arctan2(vec[1], vec[0])
    radius = r0 + slope * (camera[2] - z0)
    if np.linalg.norm(vec) <= abs(radius):
        raise ValueError("camera lies inside extended cup silhouette")
    offset = np.arccos(radius / np.linalg.norm(vec))
    sides = []
    for a in (angle - offset, angle + offset):
        world = np.column_stack((xy + r[:, None] * [np.cos(a), np.sin(a)], z))
        q = (world - camera) @ matrix.T
        if q[:, 2].min() <= 0:
            raise ValueError("cup outline behind camera")
        sides.append(q[:, :2] / q[:, 2:])
    return np.array(sides)


def refine(rgb, camera, matrix, head_mm, profile):
    """Use wrist RGB only for local refinement. Require support on both sides."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    h, w = gray.shape
    origin = np.array(head_mm, float)
    x = origin.copy()
    info = {}
    for window in (6., 3., 2.):
        uv = _sides(x, camera, matrix, profile)
        tangent = uv[:, -1] - uv[:, 0]
        norm = tangent[:, ::-1] * [1., -1.]
        norm /= np.linalg.norm(norm, axis=1, keepdims=True)
        offsets = np.arange(-window - 1, window + 1.1, .25)
        jac, err = [], []
        counts = []
        for j, (points, n) in enumerate(zip(uv, norm)):
            sample = points[:, None] + n * offsets[:, None]
            inside = ((sample >= 1) & (sample < [w - 2, h - 2])).all(axis=(1, 2))
            lines = cv2.remap(gray, sample.astype('f'), None, cv2.INTER_LINEAR)
            strength = np.maximum(0., (2 * j - 1) * (lines[:, 6:] - lines[:, :-6]))
            best = strength.argmax(axis=1)
            peak = strength.max(axis=1)
            distance = offsets[3:-3]
            weights = strength**2 * (np.abs(distance - distance[best, None]) <= .8)
            shift = (weights @ distance) / np.maximum(weights.sum(axis=1), 1e-6)
            valid = inside & (peak >= 12) & (np.abs(shift) < window)
            if valid.sum() < 8:
                raise ValueError("wrist edge not visible")
            median = np.median(shift[valid])
            inlier = valid & (abs(shift - median) < 1.1)
            if inlier.sum() < 7:
                raise ValueError("inconsistent wrist edge")
            counts.append(int(inlier.sum()))
            deriv = [(_sides(x + step, camera, matrix, profile)[j] - points) @ n / .01
                     for step in .01 * np.eye(2)]
            jac.append(np.median(np.array(deriv)[:, inlier], axis=1))
            err.append(np.median(shift[inlier]))
        J = np.array(jac)
        if np.linalg.cond(J) > 12:
            raise ValueError("wrist geometry ill conditioned")
        # Isotropic prior on the head estimate, with stronger correction across the sightline.
        x += np.linalg.solve(J.T @ J + .65 * np.eye(2), J.T @ err + .65 * (origin - x))
        info = dict(samples=counts, residual_px=np.round(err, 4).tolist())
    if not np.isfinite(x).all() or np.linalg.norm(x - origin) > 3 or max(map(abs, err)) > 1.2:
        raise ValueError("wrist and head disagree")
    return x, info


def rim_support(rgb, camera, matrix, xy, height, radius):
    """Fraction of visible far rim samples with a nearby vertical intensity edge."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    direction = np.asarray(xy) - camera[:2]
    a = np.arctan2(direction[1], direction[0]) + np.linspace(-1.3, 1.3, 96)
    rim = np.column_stack((xy + radius * np.c_[np.cos(a), np.sin(a)], np.full(len(a), height)))
    lines = rim[:, None, :] + np.arange(-2., 2.1, .25)[None, :, None] * [0., 0., 1.]
    projected = (lines - camera) @ matrix.T
    if (projected[:, :, 2] <= 0).any():
        return 0.
    uv = projected[:, :, :2] / projected[:, :, 2:]
    valid = ((uv > 1) & (uv < np.array(gray.shape[::-1]) - 2)).all(axis=(1, 2))
    if valid.sum() < 48:
        return 0.
    patch = cv2.remap(gray, uv.astype('f'), None, cv2.INTER_LINEAR)
    return float((np.ptp(patch[valid], axis=1) >= 16).mean())


def combine(rgb, camera, matrix, head_mm, profile, rim):
    """Use only an accepted head estimate, calibrated wrist RGB and known geometry.

    camera is the optical center in world mm. matrix maps a world offset
    to homogeneous image coordinates. rim is (height, radius) in mm.
    """
    seed = np.asarray(head_mm, float)
    if seed.shape != (2,) or not np.isfinite(seed).all():
        raise ValueError("invalid head estimate")
    support = rim_support(rgb, camera, matrix, seed, *rim)
    try:
        xy, info = refine(rgb, camera, matrix, seed, profile)
        if max(map(abs, info["residual_px"])) > .4 or np.linalg.norm(xy - seed) > .8:
            raise ValueError("unstable wrist edges")
        return xy, "fused"
    except ValueError as exc:
        if support < .6:
            raise ValueError("uncertain wrist rim") from exc
        return seed.copy(), "rim_check"
