"""Estimate planar position from a visible yellow top face in a synthetic camera."""

import numpy as np


def measure(rgb, eye, R, fovy):
    # Backproject yellow-face pixels onto the known top plane of the upright cube.
    h, w = rgb.shape[:2]
    r, g, b = rgb.astype(float).transpose(2, 0, 1)
    v, u = np.nonzero((r > 130) & (g > 130) & (b < 90))
    if len(v) < 160 or max(np.ptp(u), np.ptp(v)) > 60:
        raise ValueError("unreliable yellow face")
    f = h / (2 * np.tan(np.deg2rad(fovy * 0.5)))
    rays = R @ np.vstack([u + 0.5 - w / 2, h / 2 - v - 0.5, np.full(len(u), -f)])
    pts = eye[:2, None] + rays[:2] * (0.057 - eye[2]) / rays[2]
    if not np.all((np.ptp(pts, 1) > 0.049) & (np.ptp(pts, 1) < 0.06)):
        raise ValueError("partial face")
    return (pts.max(1) + pts.min(1)) * 0.5


def locate(e, renderer):
    renderer.update_scene(e.d, "head")
    camera = e.d.cam("head")
    return measure(
        renderer.render(),
        camera.xpos,
        camera.xmat.reshape(3, 3),
        e.m.cam("head").fovy[0],
    )
