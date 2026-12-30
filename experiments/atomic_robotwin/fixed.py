"""Physical preconditions and reference actions. No task state writes after reset."""

from envs.utils import ArmTag


def move(t, label, act):
    t.phase = label
    t.move(act)
    if not t.plan_success:
        raise RuntimeError("planner: " + label)


def settle(t, n=150):
    t.phase = "Hold"
    for _ in range(n):
        t.scene.step()


def prepare(t):
    from tools_score import PROFILES as TOOL_TASKS

    if t.skill in TOOL_TASKS:
        from tools_scene import preload

        return preload(t)
    from easy_scene import PROFILES, preload

    if t.skill in PROFILES:
        return preload(t)
    a = ArmTag(t.side)
    if t.skill == "Place":
        move(t, "Approach", t.close_gripper(a, pos=0.6))
        move(
            t,
            "Grip cup",
            t.grasp_actor(
                t.cup, a, pre_grasp_dis=0.1, contact_point_id=2 if a == "left" else 0
            ),
        )
        move(t, "Lift cup", t.move_by_displacement(a, z=0.08, move_axis="arm"))
    elif t.skill == "Handover":
        move(
            t,
            "Grip block",
            t.grasp_actor(
                t.box,
                a,
                pre_grasp_dis=0.07,
                grasp_dis=0.0,
                contact_point_id=[0, 1, 2, 3],
            ),
        )
        move(t, "Lift block", t.move_by_displacement(a, z=0.1))
    elif t.skill == "Strike":
        move(
            t,
            "Grip hammer",
            t.grasp_actor(t.hammer, arm_tag=a, pre_grasp_dis=0.12, grasp_dis=0.01),
        )
        move(t, "Raise hammer", t.move_by_displacement(a, z=0.07, move_axis="arm"))
    if t.skill in ("Place", "Handover", "Strike"):
        settle(t)


def perform(t):
    from tools_score import PROFILES as TOOL_TASKS

    if t.skill in TOOL_TASKS:
        from tools_scene import act

        return act(t)
    from easy_scene import PROFILES, act

    if t.skill in PROFILES:
        return act(t)
    a = ArmTag(t.side)
    if t.skill == "Pick":
        move(t, "Grasp bottle", t.grasp_actor(t.obj, arm_tag=a, pre_grasp_dis=0.08))
        move(t, "Lift bottle", t.move_by_displacement(a, z=0.1))
    if t.skill == "Place":
        move(
            t,
            "Place and release",
            t.place_actor(
                t.cup,
                a,
                target_pose=t.coaster.get_functional_point(0),
                functional_point_id=0,
                pre_dis=0.05,
            ),
        )
        move(t, "Withdraw", t.move_by_displacement(a, z=0.05, move_axis="arm"))
    if t.skill == "Handover":
        move(
            t,
            "Present block",
            t.place_actor(
                t.box,
                target_pose=t.block_middle_pose,
                arm_tag=a,
                functional_point_id=0,
                pre_dis=0.0,
                dis=0.0,
                is_open=False,
                constrain="free",
            ),
        )
        move(
            t,
            "Receive block",
            t.grasp_actor(
                t.box,
                arm_tag=a.opposite,
                pre_grasp_dis=0.07,
                grasp_dis=0.0,
                contact_point_id=[4, 5, 6, 7],
            ),
        )
        move(t, "Release giver", t.open_gripper(a))
        move(t, "Withdraw", t.move_by_displacement(a, z=0.1, move_axis="arm"))
    if t.skill == "Strike":
        move(
            t,
            "Strike",
            t.place_actor(
                t.hammer,
                target_pose=t.block.get_functional_point(1, "pose"),
                arm_tag=a,
                functional_point_id=0,
                pre_dis=0.06,
                dis=0.0,
                is_open=False,
            ),
        )
        move(t, "Rebound", t.move_by_displacement(a, z=0.08))
    if t.skill == "Press":
        move(
            t,
            "Align button",
            t.grasp_actor(
                t.bell, arm_tag=a, pre_grasp_dis=0.1, grasp_dis=0.1, contact_point_id=0
            ),
        )
        move(t, "Press", t.move_by_displacement(a, z=-0.045))
        move(t, "Release", t.move_by_displacement(a, z=0.06))
    if t.skill == "Open":
        t.phase = "Open hinge"
        t.play_once()
    settle(t, 200)
