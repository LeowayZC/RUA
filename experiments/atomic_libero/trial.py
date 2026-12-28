import numpy as np
from scipy.spatial.transform import Rotation as R

SCENES = [
    "libero_object/pick_up_the_orange_juice_and_place_it_in_the_basket",
    "libero_object/pick_up_the_milk_and_place_it_in_the_basket",
    "libero_object/pick_up_the_ketchup_and_place_it_in_the_basket",
    "libero_90/KITCHEN_SCENE1_open_the_top_drawer_of_the_cabinet",
    "libero_90/KITCHEN_SCENE1_open_the_bottom_drawer_of_the_cabinet",
    "libero_90/KITCHEN_SCENE7_open_the_microwave",
    "libero_90/KITCHEN_SCENE5_close_the_top_drawer_of_the_cabinet",
    "libero_90/KITCHEN_SCENE4_close_the_bottom_drawer_of_the_cabinet",
    "libero_90/KITCHEN_SCENE6_close_the_microwave",
]
DOWN = np.array([[0.0, 1, 0], [1.0, 0, 0], [0, 0, -1.0]])


def rot(axis, rad):
    return R.from_euler(axis, rad).as_matrix()


class Trial:
    """Ground-truth waypoint controller for simulation QA only. Never provide this object to a policy."""

    def __init__(self, env, i, record=None, verbose=False):
        self.env = env
        self.i = i
        self.m = env.env.sim.model._model
        self.d = env.env.sim.data._data
        self.ee = env.env.robots[0].eef_site_id
        self.verbose = verbose
        self.record = record
        self.rows = []
        if i < 3:
            self.obj = ["orange_juice", "milk", "ketchup"][i] + "_1"
            self.target = self.m.body(self.obj + "_main").id
            self.floor = self.m.geom("basket_1_g1").id
            self.boxes = [
                k
                for k in range(self.m.ngeom)
                if self.m.geom_bodyid[k] == self.target
                and (self.m.geom_contype[k] or self.m.geom_conaffinity[k])
            ]
            self.start = self.bottom()
        else:
            micro = i in (5, 8)
            self.obj = (
                "microwave_1"
                if micro
                else ("wooden" if i in (3, 4) else "white") + "_cabinet_1"
            )
            self.level = "bottom" if i in (4, 7) else "top"
            self.j = self.m.joint(
                self.obj + ("_microjoint" if micro else "_" + self.level + "_level")
            ).id
            self.target = self.m.jnt_bodyid[self.j]
            self.handle = self.m.geom(
                self.obj + ("_g14" if micro else "_g40" if i in (4, 7) else "_g18")
            ).id
        self.initial = self.observe()

    def bottom(self):
        # Project each collision geom's local bounding box onto world Z.
        def lowest(k):
            bounds = self.m.geom_aabb[k]
            z = self.d.geom_xmat[k].reshape(3, 3)[2]
            return self.d.geom_xpos[k, 2] + z @ bounds[:3] - np.abs(z) @ bounds[3:]

        return min(map(lowest, self.boxes))

    def xyz(self):
        return self.d.xpos[self.target].copy()

    def tcp(self):
        return self.d.site_xpos[self.ee].copy()

    def mat(self):
        return self.d.site_xmat[self.ee].reshape(3, 3).copy()

    def observe(self):
        m, d = self.m, self.d
        contacts = set()
        for c in d.contact:
            a, b = c.geom
            if m.geom_bodyid[b] == self.target:
                a, b = b, a
            if m.geom_bodyid[a] == self.target:
                contacts.add(int(b))
        names = [m.geom(k).name for k in contacts]
        fingers = [any("finger" + str(k) in s for s in names) for k in (1, 2)]
        r = {
            "tcp": self.tcp().tolist(),
            "width": float(d.qpos[7] - d.qpos[8]),
            "contact": any("gripper0" in s for s in names),
            "held": all(fingers),
            "xyz": self.xyz().tolist(),
        }
        if self.i < 3:
            r.update(
                clearance=float(self.bottom() - self.start),
                floor=self.floor in contacts,
                supported=any(
                    m.body(m.geom_bodyid[k]).name in ("table", "floor")
                    for k in contacts
                ),
                delta=(self.xyz() - d.geom_xpos[self.floor]).tolist(),
            )
        else:

            def opening(j):
                return float(np.clip(d.joint(j).qpos[0] / m.jnt_range[j, 0], 0, 1))

            r.update(
                opening=opening(self.j),
                others=[
                    opening(j)
                    for j in range(m.njnt)
                    if j != self.j and m.joint(j).name.endswith("_level")
                ],
            )
        return r

    def move(self, phase, p, n, grip=-1, ori=DOWN, settle=4):
        p = np.array(p)
        a = self.tcp()
        start = self.mat()
        diff = R.from_matrix(ori @ start.T).as_rotvec()
        for k in range(1, n + settle + 1):
            f = min(k / n, 1)
            goal = a + (p - a) * f
            om = R.from_matrix(
                R.from_rotvec(f * diff).as_matrix() @ start @ self.mat().T
            ).as_rotvec()
            action = np.clip(np.r_[23 * (goal - self.tcp()), 2.1 * om, grip], -1, 1)
            self.env.step(action)
            row = self.observe()
            row.update(phase=phase, action=action.tolist())
            self.rows.append(row)
            if self.record:
                self.record(self, row)
        if self.verbose:
            print(
                phase,
                len(self.rows),
                self.tcp(),
                np.round(p - self.tcp(), 3),
                round(row["width"], 3),
                row["contact"],
                row["held"],
                np.round(row["xyz"], 3),
                round(row.get("opening", 0), 3),
                row.get("floor"),
            )

    def pick(self):
        p = self.xyz()
        p[2] = [0.079, 0.079, 0.049][self.i]
        self.move("approach", p + [0, 0, 0.15], 22)
        self.move("lower", p, 19)
        self.move("grasp", p, 10, 1)
        self.move("lift", p + [0, 0, 0.2], 26, 1, settle=14)

    def place(self):
        b = self.d.geom_xpos[self.floor].copy()
        b[:2] += self.tcp()[:2] - self.xyz()[:2]
        b[2] = self.tcp()[2] - self.observe()["clearance"] + 0.033
        self.move("carry", b + [0, 0, 0.17], 44, 1)
        self.move("lower", b, 21, 1)
        self.move("release", b, 9, -1)
        self.move("withdraw", b + [0, 0, 0.16], 21, -1, settle=13)

    def door(self):
        h = self.d.geom_xpos[self.handle].copy()
        if self.i == 4:
            # Tilt around the tool axis so that the palm clears the upper handles.
            # Part-close for four ticks before reaching into the narrow gap.
            yaw, pitch, x, twist = 0.35, 1.08, -0.01, 1.0
            ori = rot("z", yaw) @ rot("x", -pitch) @ DOWN @ rot("z", twist)
            h[0] += x
            self.move("detour", h + [-0.12, 0.09, 0.16], 32, -1, ori)
            self.move("narrow", self.tcp(), 4, 1, ori, 0)
            self.move("align", h + [-0.045, 0.045, 0.026], 26, 0, ori)
            self.move("reach", h + [0, -0.004, 0.001], 20, 0, ori, settle=10)
            self.move("grip", h + [0, -0.004, 0.001], 10, 1, ori)
            self.move("pull", h + [0, 0.145, 0.004], 32, 1, ori, settle=12)
        elif self.i == 3:
            ori = rot("x", -1.45) @ DOWN
            self.move("align", h + [0, 0.145, 0.04], 31, -1, ori)
            self.move("reach", h, 24, -1, ori)
            self.move("grip", h, 10, 1, ori)
            self.move("pull", h + [0, 0.165, 0], 33, 1, ori, settle=12)
        elif self.i == 7:
            h[0] += 0.085
            ori = rot("z", 0.45) @ rot("x", 1.21) @ DOWN
            self.move("align", h + [0, -0.07, 0.18], 37, 1, ori)
            self.move("reach", h + [0, -0.034, 0.016], 26, 1, ori)
            self.move("press", h + [0, 0.174, 0.01], 40, 1, ori, settle=14)
        elif self.i == 6:
            ori = rot("x", 1.33) @ DOWN
            self.move("align", h + [0, -0.09, 0.055], 33, 1, ori)
            self.move("reach", h + [0, -0.035, 0], 14, 1, ori)
            self.move("push", h + [0, 0.15, 0], 29, 1, ori, settle=14)
        elif self.i == 5:
            center = self.d.xanchor[self.j].copy()
            # Pull on the handle, then release and push the inside of the door.
            pitch, r, ang = -1.4, 0.214, 0.45
            ori = rot("x", pitch) @ rot("z", np.pi / 2) @ DOWN
            self.move("align", h + [0, 0.1, 0.04], 32, -1, ori)
            self.move("reach", h, 18, -1, ori)
            self.move("grip", h, 8, 1, ori)
            for a in np.linspace(-0.1, -ang, 5):
                z = rot("z", a)
                self.move("pull", center + z @ (h - center), 6, 1, z @ ori, settle=0)
            self.move("release", self.tcp(), 9, -1, z @ ori)
            self.move("withdraw", self.tcp() + [-0.04, 0.10, 0.1], 17, -1, z @ ori)
            self.move("above", center + [-r, 0.056, 0.232], 24, 1)
            self.move("insert", center + [-r, 0.056, 0.063], 18, 1)
            for a in np.linspace(-0.36, -1.81, 12):
                self.move(
                    "swing",
                    center + rot("z", a) @ np.array([-r, -0.01, 0.052]),
                    5,
                    1,
                    settle=0,
                )
            self.move("hold", self.tcp(), 10, 1)
        else:
            center = self.d.xanchor[self.j].copy()
            ori = DOWN
            angle = -self.d.joint(self.j).qpos[0]
            offset = rot("z", 1.39 - angle)
            self.move("align", h + offset @ [-0.067, 0.03, 0.16], 22, 1, ori)
            self.move("lower", h + offset @ [-0.067, 0.03, 0.02], 18, 1, ori)
            for a in np.linspace(0.1, angle + 0.03, 18):
                z = rot("z", a)
                self.move(
                    "close",
                    center + z @ (h - center + offset @ [-0.015, 0.03, 0.02]),
                    5,
                    1,
                    ori,
                    settle=0,
                )
            self.move("hold", self.tcp(), 10, 1, ori)
