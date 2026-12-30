"""RoboTwin demo_clean atomic reset; called from an isolated RoboTwin tree."""

import importlib
import random
from pathlib import Path

import numpy as np
import sapien
import yaml

TASKS = dict(
    Pick="pick_dual_bottles",
    Place="place_empty_cup",
    Open="open_microwave",
    Press="click_bell",
    Handover="handover_block",
    Strike="beat_block_hammer",
)


def button(t):
    # Add a spring-return cap above the original static bell, with 14 mm of travel.
    b = t.scene.create_articulation_builder()
    base = b.create_link_builder()
    base.set_name("post")
    cap = b.create_link_builder(base)
    cap.set_name("cap")
    q = [0.70710678, 0, 0.70710678, 0]
    cap.set_joint_properties(
        "prismatic", [[0, 0.014]], sapien.Pose(q=q), sapien.Pose(q=q)
    )
    cap.add_box_collision(half_size=[0.021, 0.021, 0.005], density=700)
    cap.add_box_visual(half_size=[0.021, 0.021, 0.005], material=[0.92, 0.18, 0.06])
    cap.add_box_visual(
        pose=sapien.Pose([0, 0, -0.022]),
        half_size=[0.006, 0.006, 0.020],
        material=[0.35, 0.36, 0.38],
    )
    obj = b.build(fix_root_link=True)
    p = t.bell.get_pose().p
    obj.set_root_pose(sapien.Pose([*p[:2], p[2] + 0.094]))
    joint = obj.get_active_joints()[0]
    joint.set_drive_property(360, 5)
    joint.set_drive_target(0.0)
    t.cap = obj


def make(skill, seed, variant=0, out="."):
    from easy_scene import PROFILES, scene

    from tools_score import PROFILES as TOOL_TASKS

    task = (
        TOOL_TASKS[skill]
        if skill in TOOL_TASKS
        else PROFILES[skill]
        if skill in PROFILES
        else TASKS[skill]
    )
    if variant not in range(3):
        raise ValueError(variant)
    cls = getattr(importlib.import_module("envs." + task), task)
    t = cls()
    random.seed(seed)
    cfg = yaml.safe_load(Path("env_cfg/task_config/demo_clean.yml").read_text())
    robot = Path("assets/embodiments/aloha-agilex")
    profile = yaml.safe_load((robot / "config.yml").read_text())
    cfg.update(
        task_name=task,
        task_config="demo_clean",
        left_robot_file=str(robot),
        right_robot_file=str(robot),
        left_embodiment_config=profile,
        right_embodiment_config=profile,
        dual_arm_embodied=True,
        collect_data=False,
        save_freq=None,
        eval_mode=True,
        eval_video_log=False,
        save_path=str(out),
    )
    cam, actors = t.load_camera, t.load_actors

    def camera(**kw):
        sapien.render.set_camera_shader_dir("default")
        cam(**kw)

    def layout():
        if skill in TOOL_TASKS:
            from tools_scene import layout as tools_layout

            return tools_layout(t, skill, variant)
        if skill in PROFILES:
            return scene(t, skill, variant, actors)
        actors()
        if skill == "Press":
            p = t.bell.get_pose()
            p.p = [
                (-0.17, 0.16, 0.23)[variant],
                np.random.uniform(-0.14, -0.045),
                p.p[2],
            ]
            t.bell.actor.set_pose(p)
            button(t)
        if skill == "Handover":
            p = t.box.get_pose()
            p.p = [
                (-0.18, 0.18, -0.22)[variant],
                np.random.uniform(0.012, 0.085),
                p.p[2],
            ]
            t.box.actor.set_pose(p)
        if skill == "Strike":
            p = t.block.get_pose()
            p.p = [
                (-0.16, 0.16, -0.12)[variant],
                np.random.uniform(0.01, 0.08) + (0.05 if variant == 2 else 0),
                p.p[2],
            ]
            t.block.actor.set_pose(p)
        if skill == "Place":
            p = t.coaster.get_pose()
            p.p = [
                (0.0, -0.065, 0.065)[variant],
                np.random.uniform(-0.15, -0.07),
                p.p[2],
            ]
            t.coaster.actor.set_pose(p)
        if skill == "Pick" and variant == 2:
            p = t.bottle1.get_pose()
            p.p = [p.p[0], np.random.uniform(-0.08, 0.0), p.p[2]]
            t.bottle1.actor.set_pose(p)
        if skill == "Open" and variant != 2:
            mw = t.microwave.actor
            p = mw.get_root_pose()
            p.p = [
                (-0.085, -0.045)[variant] + np.random.uniform(-0.009, 0.009),
                np.random.uniform(0.123, 0.146),
                p.p[2],
            ]
            mw.set_root_pose(p)

    t.load_camera, t.load_actors = camera, layout
    t.setup_demo(seed=seed, now_ep_num=0, **cfg)
    t.skill, t.variant, t.seed = skill, variant, seed
    t.phase = "Reset"
    if skill in PROFILES or skill in TOOL_TASKS:
        t.side = "left" if t.obj.get_pose().p[0] < 0 else "right"
        t.set_instruction(instruction=t.text)
        return t
    if skill == "Pick":
        t.obj = t.bottle1 if variant != 1 else t.bottle2
    else:
        attr = dict(
            Place="cup", Open=task[5:], Handover="box", Press="bell", Strike="hammer"
        )
        t.obj = getattr(t, attr[skill])
    t.side = (
        "left"
        if (t.block if skill == "Strike" else t.obj).get_pose().p[0] < 0
        else "right"
    )
    if skill == "Open":
        t.side = str(t.arm_tag) if hasattr(t, "arm_tag") else "left"
    other = "right" if t.side == "left" else "left"
    t.text = dict(
        Pick=f"Pick up the {t.side} bottle and hold it above the table.",
        Place="Place the held cup upright on the coaster and release it.",
        Open="Open the " + task[5:] + ".",
        Press="Press down the red button on the bell.",
        Handover=f"Pass the red block from the {t.side} gripper to the {other} gripper without setting it down.",
        Strike="Strike the red block with the head of the held hammer and lift the hammer back up.",
    )[skill]
    t.set_instruction(instruction=t.text)
    return t
