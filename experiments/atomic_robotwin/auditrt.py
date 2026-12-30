"""Read solver contacts and object state after each 4 ms integration step."""

import numpy as np
from math import dist
from scipy.spatial.transform import Rotation


def direction(q):
    return Rotation.from_quat(np.roll(q, -1)).as_matrix()


def sample(t, previous=None):
    obj = t.obj
    pos = obj.get_pose()
    p = pos.p.astype(float)
    names = (
        {obj.actor.per_scene_id}
        if t.skill != "Open"
        else {l.entity.per_scene_id for l in obj.actor.get_links()}
    )
    if t.skill == "Press":
        names = {t.cap.get_links()[1].entity.per_scene_id}
    side = t.side
    fingers = {
        a: {g[0].child_link.entity.name for g in getattr(t.robot, a + "_gripper")}
        for a in ("left", "right")
    }
    touches = set()
    normals = {}
    impact = 0.0
    gap = 99.0
    if t.skill == "Strike":
        head = np.asarray(t.hammer.get_functional_point(0)[:3])
    for c in t.scene.get_contacts():
        if not c.points:
            continue
        a, b = [x.entity for x in c.bodies]
        if b.per_scene_id in names:
            a, b = b, a
        if a.per_scene_id not in names:
            continue
        b = b.name
        hits = [pt for pt in c.points if np.linalg.norm(pt.impulse) > 1e-9]
        if not hits:
            continue
        touches.add(b)
        if t.skill in ("Push", "Pull") and b in (fingers["left"] | fingers["right"]):
            # Normalize to the same body ordering before testing opposed contacts.
            normals[b] = np.asarray(hits[0].normal) * (
                1 if c.bodies[0].entity.per_scene_id in names else -1
            )
        if t.skill == "Strike" and b == t.block.get_name():
            for pt in hits:
                gap = min(gap, dist(head, pt.position))
                if dist(head, pt.position) < 0.045 and abs(pt.normal[2]) > 0.65:
                    impact += abs(float(np.dot(pt.normal, pt.impulse)))
    row = dict(
        p=p.tolist(),
        phase=t.phase,
        touch=sorted(touches),
        giver=bool(fingers[side] & touches),
        hold=fingers[side] <= touches,
        other=fingers["right" if side == "left" else "left"] <= touches,
        contact=bool(touches & (fingers["left"] | fingers["right"])),
        table=any("table" in n.lower() for n in touches),
    )
    if t.skill == "Place":
        here = np.array(obj.get_functional_point(0)[:3])
        goal = np.array(t.coaster.get_functional_point(0)[:3])
        row.update(
            error=dist(here[:2], goal[:2]),
            dz=float(here[2] - goal[2]),
            tilt=float(
                np.degrees(np.arccos(np.clip(direction(pos.q)[2, 1], -1.0, 1.0)))
            ),
            supported=t.coaster.get_name() in touches,
            opened=float(getattr(t.robot, "get_" + side + "_gripper_val")()),
        )
    if t.skill == "Open":
        lo, hi = obj.get_qlimits()[0]
        row.update(opening=float((obj.get_qpos()[0] - lo) / (hi - lo)))
    if t.skill == "Press":
        row.update(travel=float(t.cap.get_qpos()[0] / 0.014))
    if t.skill == "Strike":
        row.update(
            head=head.tolist(),
            gap=gap,
            impact=impact,
            speed=(previous["head"][2] - head[2]) * 250 if previous else 0.0,
            hit=t.block.get_name() in touches,
        )
    if t.skill in ("Push", "Pull", "Rotate", "Shake"):
        rot = direction(pos.q)
        row.update(variant=t.variant)
        if t.skill in ("Push", "Pull"):
            row["pinch"] = any(
                pair <= normals.keys()
                and float(np.dot(*(normals[f] for f in pair))) < -0.5
                for pair in fingers.values()
            )
            row.update(goal=t.goal, error=dist(p[:2], t.goal), up=float(rot[2, 2]))
        if t.skill == "Rotate":
            row.update(
                yaw=float(np.degrees(np.arctan2(rot[1, 0], rot[0, 0]))),
                up=float(rot[2, 2]),
            )
    if t.skill in ("Scoop", "Scan", "Dip", "Pour", "Fill"):
        from tools_scene import instrument

        instrument(t, row)
    return row


class Monitor:
    def __init__(self, t, hook):
        self.scene = t.scene
        self.hook = hook
        t.scene = self

    def __getattr__(self, key):
        return getattr(self.scene, key)

    def step(self):
        self.scene.step()
        self.hook()
