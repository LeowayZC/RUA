"""Construct a standalone MuJoCo scene from the geometry in a pinned X5A asset directory."""

import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

LIMITS = [
    (-3.1, 3.1),
    (-0.2, 3.1),
    (0, 3.1),
    (-1.75, 1.75),
    (-1.52, 1.52),
    (-3.1, 3.1),
    (0, 0.044),
    (0, 0.044),
]
G = np.array([[0, 0, -1], [1, 0, 0], [0, -1, 0.0]])


def fmt(a):
    return " ".join(f"{x:.8g}" for x in np.ravel(a))


def cam(name, eye, target, angle):
    z = np.subtract(eye, target)
    z /= np.linalg.norm(z)
    x = np.cross([0, 0, 1], z)
    x /= np.linalg.norm(x)
    return f'<camera name="{name}" pos="{fmt(eye)}" xyaxes="{fmt(x)} {fmt(np.cross(z, x))}" fovy="{angle}"/>'


def cube(x, y):
    c = f'<body name="cube" pos="{x} {y} .02852"><freejoint/><geom name="block" type="box" size=".0285 .0285 .0285" rgba=".025 .032 .045 1" mass=".080" friction=".85 .002 .0001"/>'
    for face, color in enumerate(
        (
            ".03 .27 .87",
            ".01 .70 .32",
            ".98 .29 .015",
            ".92 .03 .04",
            ".99 .76 .02",
            ".98 .98 .96",
        )
    ):
        a = face // 2
        for u in [-1, 0, 1]:
            for v in [-1, 0, 1]:
                pos = np.roll([(-1) ** face * 0.02852, 0.01855 * u, 0.01855 * v], a)
                size = np.roll([0.00004, 0.00835, 0.00835], a)
                c += f'<geom class="trim" type="box" pos="{fmt(pos)}" size="{fmt(size)}" rgba="{color} 1"/>'
    return c + "</body>"


def scene(folder, x=0.335, y=-0.215):
    folder = Path(folder)
    urdf = ET.parse(folder / "X5A.urdf")
    with np.load(folder / "robot_model.npz") as src:
        model = {k: src[k] for k in src.files}
    assets = ""
    body = ""
    controls = ""
    for i, name in enumerate(model["part_names"]):

        def portion(k, plural, i=i):
            st = model[k + "_start"][i]
            return model[plural][st : st + model[k + "_count"][i]]

        assets += f'<mesh name="{name}" vertex="{fmt(portion("vertex", "vertices"))}" face="{fmt(portion("face", "faces"))}"/>'
    for side, offset in [("l", 0.28), ("r", -0.28)]:
        body += f'<body name="{side}0" pos="0 {offset} 0"><geom type="mesh" mesh="base_link" rgba=".16 .20 .26 1" class="trim"/>'
        for i in range(1, 9):
            name = f"{side}{i}"
            joint = urdf.find(f'joint[@name="joint{i}"]')
            origin = joint.find("origin")
            mass = urdf.find(f'link[@name="link{i}"]/inertial/mass').get("value")
            slide = i >= 7
            rgba = ".84 .87 .89 1" if i in (2, 3, 5) else ".16 .19 .23 1"
            body += f"""<body name="{name}" gravcomp="1" pos="{origin.get("xyz")}" euler="{origin.get("rpy")}">
            <joint name="{name}" type="{"slide" if slide else "hinge"}" axis="{joint.find("axis").get("xyz")}"
             range="{fmt(LIMITS[i - 1])}" armature="{0.015 if slide else 0.05}" damping="{1 if slide else 2}"/>
            <geom name="{name}mesh" type="mesh" mesh="link{i}" mass="{mass}" rgba="{rgba}" contype="{0 if slide else 2}" conaffinity="{0 if slide else 1}"/>"""
            if i == 6:
                body += f"""<geom type="mesh" mesh="camera_base" mass=".04" contype="2" conaffinity="1" rgba=".12 .15 .18 1"/>
                <geom type="mesh" mesh="camera" mass=".065" contype="2" conaffinity="1" rgba=".30 .36 .42 1"/>
                <site name="{side}tip" pos=".155 0 0" size=".001" rgba="0 0 0 0"/>
                <camera name="{side}wrist" pos=".091 0 .053" xyaxes="0 -1 0 .43 0 .903" fovy="78"/>"""
            if slide:
                sign = 1 if i == 7 else -1
                body += f"""<geom name="{name}pad" type="box" size=".008 .0017 .0085" pos=".063 {-sign * 0.0232} -.0004"
                   rgba=".08 .09 .105 1" mass=".001" contype="2" conaffinity="1" friction="1.2 .004 .0001" condim="4"/>
                <geom name="{name}knuckle" type="capsule" fromto="0 0 0 .051 {-sign * 0.015} 0" size=".005" rgba="0 0 0 0"
                   mass=".001" contype="2" conaffinity="1"/></body>"""
            kp, kv, force = (1550, 18, 13) if slide else (4200, 53 if i > 3 else 87, 65)
            controls += f'<position joint="{name}" kp="{kp}" kv="{kv}" forcerange="-{force} {force}"/>'
        body += "</body>" * 7
    return f"""<mujoco>
    <compiler angle="radian" autolimits="true" balanceinertia="true"/>
    <option timestep=".001" integrator="implicitfast" cone="elliptic" impratio="30" iterations="60"/>
    <visual><global offwidth="1280" offheight="960"/><quality shadowsize="2048" offsamples="4"/>
    <map znear=".002" zfar="8" shadowscale="1.2"/><headlight ambient=".40 .40 .41" diffuse=".37 .37 .38" specular=".22 .22 .22"/></visual>
    <default><geom solref=".004 1" solimp=".95 .99 .0005" friction=".8 .002 .0001"/>
    <default class="trim"><geom mass="0" contype="0" conaffinity="0"/></default></default>
    <asset>{assets}<texture type="skybox" builtin="gradient" rgb1=".12 .18 .25" rgb2=".53 .62 .68" width="256" height="256"/>
    <texture name="tiles" type="2d" builtin="checker" rgb1=".20 .23 .28" rgb2=".19 .22 .27" width="512" height="512"/>
    <material name="floor" texture="tiles" texrepeat="5 5" texuniform="true"/></asset>
    <worldbody>
    <light pos="1.1 -.6 1.65" dir="-.52 .25 -1" type="directional" diffuse=".64 .63 .59" specular=".16 .16 .16"/>
    <light pos=".1 .55 1.5" dir=".2 -.5 -1" castshadow="false" diffuse=".27 .31 .35"/>
    <geom class="trim" type="plane" pos="0 0 -.72" size="3 3 .05" material="floor"/>
    <geom name="table" type="box" pos=".30 0 -.022" size=".49 .72 .022" rgba=".70 .59 .465 1" conaffinity="3"/>
    <geom class="trim" type="box" pos=".30 0 -.062" size=".48 .71 .018" rgba=".14 .20 .26 1"/>
    {cam("head", [-0.11, 0, 0.68], [0.355, 0, 0.015], 57)}
    {cam("overview", [1.08, -0.81, 0.59], [0.19, -0.085, 0.155], 37)}
    {cam("detail", [0.70, -0.014, 0.267], [0.335, -0.265, 0.079], 34)}
    {body}{cube(x, y)}
    </worldbody><equality>
    <joint joint1="l7" joint2="l8" solref=".003 1" solimp=".99 .999 .001"/>
    <joint joint1="r7" joint2="r8" solref=".003 1" solimp=".99 .999 .001"/>
    </equality><actuator>{controls}</actuator></mujoco>"""
