"""Four atomic skills in the standard ALOHA clean scene. Names select step profiles."""

import numpy as np
import sapien
from envs.utils import ArmTag, create_box
from scipy.spatial.transform import Rotation
from fixed import move, settle

from easy_score import ANGLES, PROFILES as PROFILES

DISP = {
    "Push": ((0, 0.09), (0, 0.125), (0.05, 0.09)),
    "Pull": ((0, -0.10), (-0.045, -0.09), (0.045, -0.09)),
}
AXES = ("left and right", "forward and back", "up and down")


def scene(t, skill, v, original):
    if skill == "Shake":
        original()
        t.obj = t.bottle
        t.text = f"Shake the held bottle {AXES[v]} for two full cycles with at least 6 cm peak-to-peak travel. Keep holding it."
        return
    x = np.random.uniform(-0.19, -0.14)
    y = np.random.uniform(-0.055, -0.015) + (0.105 if skill == "Pull" else 0)
    t.obj = create_box(
        t,
        sapien.Pose(
            [x, y, 0.771],
            q=np.roll(
                Rotation.from_euler(
                    "z", -np.arctan2(*DISP["Push"][v]) if skill == "Push" else 0.0
                ).as_quat(),
                1,
            ),
        ),
        (0.023, 0.034, 0.030),
        color=(0.92, 0.06, 0.03),
        name="red_block",
    )
    t.obj.set_mass(0.075)
    if skill == "Rotate":
        ang = ANGLES[v]
        t.text = f"Rotate the held red block {abs(ang)} degrees {'clockwise' if ang < 0 else 'counterclockwise'} as viewed from above. Keep its center in place."
    else:
        dx, dy = DISP[skill][v]
        t.goal = [x + dx, y + dy]
        b = t.scene.create_actor_builder()
        b.add_box_visual(half_size=[0.035, 0.044, 0.0002], material=[0.02, 0.34, 0.94])
        b.set_initial_pose(sapien.Pose([*t.goal, 0.7402 + t.table_z_bias]))
        b.build_static(name="blue_goal")
        t.text = (
            "Push the red block along the table to the center of the blue rectangle without gripping or lifting it."
            if skill == "Push"
            else "Pull the gripped red block along the tabletop toward you to the center of the blue rectangle. Do not lift it."
        )


def preload(t):
    if t.skill == "Push":
        return
    a = ArmTag(t.side)
    move(
        t,
        "Grip",
        t.grasp_actor(
            t.obj,
            a,
            pre_grasp_dis=0.085,
            contact_point_id=None if t.skill == "Shake" else [0, 3],
        ),
    )
    if t.skill != "Pull":
        move(t, "Raise", t.move_by_displacement(a, z=0.11))
    settle(t)


def act(t):
    a = ArmTag(t.side)
    v = t.variant
    if t.skill == "Push":
        dx, dy = DISP[t.skill][v]
        pose = np.array(t.get_grasp_pose(t.obj, a, 0, 0))
        axis = np.array([dx, dy]) / np.hypot(dx, dy)
        pose[:2] -= 0.075 * axis
        move(t, "Close empty fingers", t.close_gripper(a))
        top = pose.copy()
        top[2] += 0.09
        move(t, "Approach", t.move_to_pose(a, top))
        move(t, "Lower", t.move_to_pose(a, pose))
        move(
            t,
            "Slide",
            t.move_by_displacement(a, x=dx + 0.014 * axis[0], y=dy + 0.014 * axis[1]),
        )
    if t.skill == "Pull":
        dx, dy = DISP[t.skill][v]
        for step in range(3):
            move(
                t,
                "Pull",
                t.move_by_displacement(
                    a, x=dx / 3, y=dy / 3, z=-0.003 if not step else 0
                ),
            )
    if t.skill == "Rotate":
        q = np.roll(t.robot.get_left_ee_pose()[3:], -1)
        goal = Rotation.from_euler("z", ANGLES[v], degrees=True) * Rotation.from_quat(q)
        move(t, "Turn", t.move_by_displacement(a, quat=np.roll(goal.as_quat(), 1)))
    if t.skill == "Shake":
        for sign in (1, -1, 1, -1):
            move(t, "Shake", t.move_by_displacement(a, **{"xyz"[v]: sign * 0.083}))
    settle(t, 200)
