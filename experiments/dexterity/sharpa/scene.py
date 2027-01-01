"""Offline R1 task scenes. All design distances in mm, all physics in SI."""

import os
import sys
import xml.etree.ElementTree as ET
from itertools import product
from pathlib import Path

import mujoco as mj
import numpy as np


def vec(a):
    return " ".join(map(str, a))


def mm(a):
    return vec(np.asarray(a) * 0.001)


def compile_scene(xml, task, level):
    if task not in range(1, 13) or level not in range(3):
        raise ValueError((task, level))
    root = ET.parse(xml).getroot()
    world = root.find("worldbody")
    for item in root.findall(".//*[@file]"):
        item.set("file", str((Path(xml).parent / item.get("file")).resolve()))
    cup = world.find("body[@name='steel']")
    for body in world.findall("body"):
        if body.get("name") != "arm_base_link":
            world.remove(body)
    root.find("keyframe/key").attrib.pop("qpos")

    def make(name, pos, free=False):
        b = ET.SubElement(world, "body", name=name, pos=mm(pos))
        if free:
            ET.SubElement(b, "freejoint")
        return b

    blue = ".12 .58 .86 1"
    red = ".92 .23 .08 1"
    grey = ".29 .33 .38 1"

    def geom(b, kind, size, pos=(0, 0, 0), color=blue, **kw):
        return ET.SubElement(
            b, "geom", type=kind, size=mm(size), pos=mm(pos), rgba=color, **kw
        )

    def block(b, x, y, z, chamfer, mass):
        # Convex cuboid with all 12 edges bevelled.
        vertices = []
        for sign in product([-1, 1], repeat=3):
            for axis in range(3):
                v = np.array([x, y, z], float) - chamfer
                v[axis] += chamfer
                vertices.extend(v * sign)
        ET.SubElement(root.find("asset"), "mesh", name="bevel", vertex=mm(vertices))
        ET.SubElement(b, "geom", type="mesh", mesh="bevel", mass=str(mass), rgba=red)

    t = task
    if t in (1, 11):
        cup.set("name", "object")
        cup.set("pos", mm([103.027, -56.609, 0.4]))
        world.append(cup)
    elif t == 5:
        for i in range(3):
            b = make("key" + str(i), [100 + (i - 1) * [30, 24, 20][level], -130, 100])
            ET.SubElement(
                b,
                "joint",
                type="slide",
                axis="0 0 -1",
                range="0 .006",
                stiffness="100",
                damping="2",
            )
            geom(
                b, "cylinder", [8, 4], color=[blue, red, ".1 .75 .3 1"][i], mass=".012"
            )
        geom(make("panel", [100, -130, 80]), "box", [48, 18, 7], color=grey)
    elif t == 6:
        b = make("slider", [100, -130, 100])
        ET.SubElement(
            b,
            "joint",
            type="slide",
            axis="1 0 0",
            range="0 .06",
            damping="1",
            frictionloss=".15",
        )
        geom(b, "box", [10, 10, 7.5], mass=".03")
        geom(make("rail", [130, -130, 88]), "box", [42, 13, 4], color=grey)
    else:
        b = make(
            "object",
            [100, -100, {2: 80.1, 3: [17.6, 12.6, 7.6][level], 4: 36.1}.get(t, 150)],
            True,
        )
        if t == 2:
            geom(b, "cylinder", [30, 80], mass=str([0.1, 0.2, 0.3][level]))
        if t == 3:
            block(b, *([[17.5, 12.5, 7.5][level]] * 3), 1, 0.015)
        if t == 4:
            geom(b, "cylinder", [[25, 20, 15][level], 6], mass=".02")
            geom(make("stand", [100, -100, 15]), "cylinder", [8, 15], color=grey)
        if t == 7:
            block(b, 17.5, 17.5, 17.5, 2, 0.025)
        if t == 8:
            geom(b, "cylinder", [7.5, 60], euler="0 1.57079632679 0", mass=".02")
        if t in (7, 8):
            geom(
                b,
                "box",
                [2, 2, 0.15],
                [10, 0, 17.5 if t == 7 else 7.5],
                color="1 .94 .16 1",
                mass="0",
                contype="0",
                conaffinity="0",
            )
        if t in (9, 10):
            if t == 9:
                geom(b, "cylinder", [10, 40], mass=".04")
            else:
                geom(b, "box", [12.5, 12.5, 35], mass=".045")
            depth = 35 if t == 9 else 30
            rad = [14, 12, 11][level] if t == 9 else 14.5
            n = 40 if t == 9 else 4
            fixture = make("socket", [100, -100, 0])
            # Tangent wall segments. The top millimetre widens by 1 mm.
            v = []
            for s in (-1, 1):
                for r, h in [
                    (rad, 0),
                    (rad, depth - 1),
                    (rad + 1, depth),
                    (rad + 9, depth),
                    (rad + 9, 0),
                ]:
                    v.extend([r, s * r * np.tan(np.pi / n), h])
            ET.SubElement(root.find("asset"), "mesh", name="rim", vertex=mm(v))
            for i in range(n):
                ET.SubElement(
                    fixture,
                    "geom",
                    type="mesh",
                    mesh="rim",
                    euler=vec([0, 0, i * 2 * np.pi / n]),
                    rgba=grey,
                )
        if t == 12:
            geom(b, "box", [20] * 3, mass=".05")
            geom(
                make("base", [100, -100, 20.1], True),
                "box",
                [20] * 3,
                mass=".05",
                color=red,
            )
    if t in (1, 6, 11):
        goal = make("goal", [200, -110, 0])
        geom(
            goal,
            "cylinder",
            [[20, 10, 5][level] if t == 11 else 5, 0.1],
            color="0 .84 .35 1",
            conaffinity="0",
            contype="0",
        )
    m = mj.MjModel.from_xml_string(ET.tostring(root, encoding="unicode"))
    assert (
        m.nu == 58 and m.neq == 0 and m.opt.timestep == 0.001 and m.opt.iterations == 80
    )
    assert np.array_equal(m.actuator_trnid[:, 0], np.arange(58))
    m.key_qpos[0] = m.qpos0
    m.key_qpos[0, :58] = m.key_ctrl[0]
    return m


def load(t, l):
    return mj.MjModel.from_binary_path(
        os.path.join(os.environ["CACHE"], f"r{t}-{l}.mjb")
    )


if __name__ == "__main__":
    t, l = map(int, sys.argv[1:])
    m = compile_scene(Path(os.environ["BASE"]) / "calibration/real_scene.xml", t, l)
    mj.mj_saveModel(m, os.path.join(os.environ["CACHE"], f"r{t}-{l}.mjb"), None)
    print(t, l, m.nq, m.ngeom, flush=True)
