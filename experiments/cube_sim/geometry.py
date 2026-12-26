"""Constrain a proposed simulated gripper pose with a measured object location.

The caller supplies a validated right-side proposal after frame conversion.
This function only controls a Trial in the standalone MuJoCo scene.
"""

import numpy as np
from scipy.spatial.transform import Rotation as Rot
from trial import DOWN, pose


def apply_proposal(e, mode, xy, goal, R, grip):
    """Run an approach, carrying or retreat segment and return mode and label."""
    if mode not in ("seek", "carrying", "released"):
        raise ValueError("Unknown phase")
    x, y = xy
    goal = np.array(goal, dtype=float, copy=True)
    xyz, _ = pose(e.d)
    g = None
    if mode == "seek":
        label = "Approach"
        if goal[2] < 0.17:
            goal[:2] = [x, y]
            R = DOWN
            goal[2] = max(0.023, goal[2])
            if goal[2] < 0.112:
                label = "Lower"
        if grip < 0:
            if np.linalg.norm(xyz - [x, y, 0.023]) > 0.032:
                raise ValueError("Far grasp")
            if abs(xyz[2] - 0.023) > 0.002:
                e.move(np.array([x, y, 0.023]), DOWN, 0.28, "Align")
            goal = np.array([x, y, 0.023])
            R = DOWN
            g = 0.004
            mode = "carrying"
            label = "Grip"
    elif mode == "carrying":
        if not 0.045 < e.d.qpos[14:16].sum() < 0.069:
            raise ValueError("Unexpected finger gap")
        R = DOWN
        goal[0] = x
        goal[1] = np.clip(goal[1], y - 0.100, y) if xyz[2] > 0.060 else xyz[1]
        if xyz[1] <= y - 0.095:
            goal[1] = y - 0.1
        goal[2] = np.clip(goal[2], 0.023, 0.143)
        label = "Transfer"
        if goal[2] > xyz[2] + 0.015:
            label = "Lift"
        if goal[2] < xyz[2] - 0.015:
            label = "Set down"
        if grip > 0:
            if xyz[1] > y - 0.095 or xyz[2] > 0.065:
                raise ValueError("Early release")
            goal = np.array([x, y - 0.1, 0.023])
            if np.linalg.norm(xyz - goal) > 0.001:
                e.move(goal, DOWN, 0.37, "Set down")
            g = 0.041
            mode = "released"
            label = "Release"
    else:
        if grip < 0:
            raise ValueError("Regrasp")
        label = "Retract"
        goal[0] = x
        goal[1] = y - 0.1
        R = DOWN
        goal[2] = max(xyz[2], goal[2])
    startpos, rot = pose(e.d)
    dur = max(
        0.34 if g else 0.18,
        np.linalg.norm(goal - startpos) / 0.15,
        np.linalg.norm(Rot.from_matrix(rot.T @ R).as_rotvec()) / 1.12,
    )
    e.move(goal, R, dur, label, g)
    return mode, label
