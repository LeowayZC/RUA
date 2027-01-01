"""R1 kinematics backend for the native X5 path solver in an isolated harness copy."""

from dataclasses import replace
import numpy as np
import mujoco as mj
from dex import tcp
from rua_harness.motion import driver, ik
from rua_harness.motion.chain import ArmChain, slide
from rua_harness.motion.rig import ROBODOJO
from rua_harness.state import Snapshot, ArmReading


def pose(p, r):
    result = np.eye(4)
    result[:3, :3] = r
    result[:3, 3] = p
    return result


class Chain(ArmChain):
    def __init__(self, a, name, rig):
        self.m = a.m
        self.k = mj.MjData(self.m)
        self.k.qpos[:58] = a.d.qpos[:58]
        self.j = 29 if name == "right" else 0
        self.w = self.m.body(name[0] + "_wrist").id
        super().__init__(name, np.eye(4), [], rig)
        self.low, self.high = self.m.jnt_range[self.j : self.j + 7].T

    def update(self, q):
        self.k.qpos[self.j : self.j + 7] = q
        mj.mj_kinematics(self.m, self.k)
        return pose(*tcp(self.k, self.name))

    def frames(self, q):
        tip = self.update(q)
        return [
            pose(self.k.xpos[i], self.k.xmat[i].reshape(3, 3))
            for i in self.m.jnt_bodyid[self.j : self.j + 7]
        ] + [tip]

    def jacobian(self, q, reach=None):
        tip = slide(self.update(q), reach or 0.0)
        mj.mj_comPos(self.m, self.k)
        J = np.empty((6, self.m.nv))
        mj.mj_jac(self.m, self.k, J[:3], J[3:], tip[:3, 3].copy(), self.w)
        return J[:, self.j : self.j + 7], tip


class Link:
    def __init__(self, a):
        self.a = a
        self.prev = a.aperture()
        self.last = a.d.ctrl[36:].copy()
        self.base = driver.Driver(self, self.snap())
        rig = replace(
            ROBODOJO,
            name="r1",
            grasp_reach=0.0,
            tip_reach=0.0,
            table_z=0.0,
            table_x=(-1.0, 1.0),
            table_y=(-1.0, 1.0),
            step_s=0.2,
            joint_ranges=tuple(map(tuple, a.m.jnt_range[29:36])),
        )
        self.base.rig = rig
        self.base.chains = {s: Chain(a, s, rig) for s in rig.arms}
        self.base.start_pose = {
            s: self.base.now.arms[s].flange.copy() for s in rig.arms
        }

    def snap(self):
        a = self.a
        return Snapshot(
            a.tick,
            {
                s: ArmReading(
                    a.d.qpos[j : j + 7].copy(),
                    pose(*tcp(a.d, s)),
                    a.aperture() if j else 1.0,
                )
                for s, j in [("left", 0), ("right", 29)]
            },
            {},
            "",
            step=a.tick,
        )

    def act(self, action):
        a = self.a
        u = a.d.ctrl.copy()
        u[29:36] = action["right_arm_joint_state"]
        opening = float(action["right_ee_joint_state"][0])
        if opening != self.prev:
            u[36:] = a.grip(opening)
            self.prev = opening
        a.trajectory(u, 200)
        return self.snap()

    def move(self, op, args, kw):
        if self.a.locked:
            raise ValueError("arm locked")
        if args and args[0] == "left":
            raise ValueError("left locked")
        self.base.now = self.snap()
        if not np.array_equal(self.last, self.a.d.ctrl[36:]):
            self.prev = self.a.aperture()
            self.base.grip_goal["right"] = self.prev
        if op == "home":
            args = ("right",)
        try:
            return getattr(self.base, op)(*args, **kw)
        finally:
            self.last = self.a.d.ctrl[36:].copy()
