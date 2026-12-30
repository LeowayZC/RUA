"""Physics-only tool preloads. The action policy sees the native observations only."""

import numpy as np
import sapien
from scipy.spatial.transform import Rotation as R
from envs.utils import ArmTag
from envs.utils.actor_utils import Actor
from fixed import move, settle

RED = [0.89, 0.055, 0.03]
BLUE = [0.015, 0.25, 0.83]
GRAY = [0.25, 0.29, 0.34]
YELLOW = [0.99, 0.68, 0.01]
C = np.array([0, 0.110, -0.030])
RAD = 0.008
FLOOR = 0.74


def box(b, p, h, color, collision=True):
    pose = sapien.Pose(p)
    b.add_box_visual(pose=pose, half_size=h, material=color)
    if collision:
        b.add_box_collision(pose=pose, half_size=h, density=160)


def tray(b, c, w, l, h, color, open_front=False, base=0.004, spout=False):
    x, y, z = c
    box(b, [x, y, z + base / 2], [w + 0.003, l + 0.003, base / 2], color)
    for d in (-1, 1):
        height = 0.0052 if spout and d == 1 else h
        box(
            b,
            [x + d * (w + 0.0015), y, z + height / 2],
            [0.0015, l + 0.003, height / 2],
            color,
        )
        if d < 0 or not open_front:
            box(b, [x, y + d * (l + 0.0015), z + h / 2], [w, 0.0015, h / 2], color)


def bead(t, p):
    n = len(t.balls)
    b = t.scene.create_actor_builder()
    b.add_sphere_collision(radius=RAD, density=240, material=t.material)
    b.add_sphere_visual(radius=RAD, material=YELLOW)
    b.set_initial_pose(sapien.Pose(p))
    t.balls.append(b.build(name=f"bead{n}"))


def plate(t, v):
    import cv2

    cv2.setNumThreads(1)
    t.code = "RU" + str(np.random.randint(1000, 9999))
    qr = cv2.QRCodeEncoder_create().encode(t.code)
    t.reader = cv2.QRCodeDetector()
    b = t.scene.create_actor_builder()
    box(b, [0, 0, -0.003], [0.044, 0.044, 0.003], [1, 1, 1])
    cell = 0.074 / len(qr)
    for y, row in enumerate(qr):
        for x in np.flatnonzero(row == 0):
            box(
                b,
                [(float(x) - len(qr) // 2) * cell, (len(qr) // 2 - y) * cell, 0.0001],
                [cell * 0.505, cell * 0.505, 0.0001],
                [0.001] * 3,
                False,
            )
    b.set_initial_pose(
        sapien.Pose(
            t.center,
            np.roll(R.from_euler("z", (0, 45, -30)[v], degrees=True).as_quat(), 1),
        )
    )
    b.build_static(name="qr_card")
    t.sensor = t.scene.add_camera(
        "optical_reader", 320, 320, np.deg2rad(56), 0.005, 1.0
    )
    t.nscan = 0


def layout(t, s, v):
    x = np.random.uniform(-0.183, -0.145)
    y = np.random.uniform(-0.145, -0.12)
    t.balls = []
    t.material = sapien.physx.PhysxMaterial(0.35, 0.32, 0.01)
    b = t.scene.create_actor_builder()
    box(b, [0, 0, 0], [0.023, 0.03, 0.030], RED)
    if s != "Dip":
        box(b, [0, 0.055, 0.002], [0.009, 0.033, 0.006], RED)
    if s in ("Fill", "Pour", "Scoop"):
        tray(
            b,
            C,
            0.038,
            0.033,
            0.032 if s == "Scoop" else 0.047,
            RED,
            s == "Scoop",
            0.0012 if s == "Scoop" else 0.004,
            s == "Pour",
        )
    elif s == "Dip":
        box(b, [0, 0.033, 0.032], [0.008, 0.006, 0.031], RED)
        box(b, [0, 0.071, 0.060], [0.007, 0.045, 0.005], RED)
        box(b, [0, 0.11, 0.015], [0.005, 0.005, 0.045], YELLOW)
    else:
        box(b, [0, 0.11, 0], [0.026, 0.03, 0.019], RED)
        box(b, [0, 0.11, -0.021], [0.021, 0.024, 0.003], [0.01] * 3)
    b.set_initial_pose(sapien.Pose([x, y, FLOOR + 0.031]))
    cp = [[[0, 0, i, 0], [i, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]] for i in (1, -1)]
    t.obj = Actor(
        b.build(name="red_tool"),
        dict(scale=[1, 1, 1], contact_points_pose=cp),
        mass=0.048,
    )
    gx = x + (0.116, 0.142, 0.13)[v]
    gy = y + 0.11 + (0.01, 0.015, 0.066)[v]
    t.center = np.array([gx, gy, FLOOR])
    f = t.scene.create_actor_builder()
    if s == "Dip":
        t.depth = (0.02, 0.04, 0.03)[v]
        t.center[2] += 0.072
        tray(f, [gx, gy, FLOOR], 0.048, 0.048, 0.079, GRAY)
        box(
            f,
            [gx, gy, t.center[2] - 0.0005],
            [0.047, 0.047, 0.0005],
            [0.02, 0.75, 0.89],
            False,
        )
        t.text = f"Dip the yellow tip of the held red probe at least {int(1000 * t.depth)} mm below the blue surface inside the cup and hold still for half a second."
    if s == "Scan":
        t.center[2] += 0.006
        plate(t, v)
        t.text = "Scan the QR code on the white card. Aim the black underside of the held red reader down at the code from 10 to 16 cm and hold still."
        return
    if s == "Pour":
        t.center = np.array(
            [x + (0.131, 0.123, 0.127)[v], y + 0.110 + (0.0, 0, 0.045)[v], FLOOR]
        )
        t.width = (0.075, 0.058, 0.065)[v]
        tray(f, t.center, t.width, 0.072, 0.063, BLUE)
        for d, e in ((-1, 1), (1, 1), (-1, -1), (1, -1), (0, 0)):
            bead(t, [x + 0.018 * d, y + 0.11 + 0.016 * e, FLOOR + 0.016])
        t.text = "Tilt the held red cup to pour the five yellow balls into the blue bin. Keep holding the cup and avoid spills."
    if s == "Fill":
        t.dose = (5, 8, 5)[v]
        t.center[2] = 0.974
        box(f, [gx, gy + 0.072, 0.856], [0.012, 0.012, 0.116], GRAY)
        box(f, [gx, gy + 0.035, 1.008], [0.022, 0.058, 0.019], BLUE)
        for a in (-1, 1):
            box(f, [gx + a * 0.015, gy, 0.981], [0.003, 0.018, 0.009], YELLOW)
            box(f, [gx, gy + a * 0.015, 0.981], [0.012, 0.003, 0.009], YELLOW)
        t.timer = 0
        t.text = f"Fill the held red cup with {t.dose} balls by moving it under the yellow nozzle of the blue dispenser. Hold it upright and catch the full automatic dose."
    if s == "Scoop":
        t.center = np.array([x + (0.0, 0.018, -0.018)[v], y + 0.217, FLOOR])
        gx, gy, _ = t.center
        box(f, [gx, gy + 0.011, FLOOR + 0.073], [0.031, 0.003, 0.064], BLUE)
        for d in (-1, 0, 1):
            bead(t, [gx + d * 0.021, gy, FLOOR + 0.0083])
        t.text = "Slide the held red scoop under the yellow balls at the blue backstop, then lift at least two balls 3 cm above the table and hold them."
    f.build_static(name="fixture")


def preload(t):
    a = ArmTag(t.side)
    move(
        t, "Grip", t.grasp_actor(t.obj, a, pre_grasp_dis=0.085, contact_point_id=[0, 1])
    )
    if t.skill != "Scoop":
        move(t, "Raise", t.move_by_displacement(a, z=0.135))
    settle(t)


def center(t):
    pose = t.obj.get_pose()
    rot = pose.to_transformation_matrix()[:3, :3]
    return pose.p + rot @ C, rot


def approach(t, p):
    a = ArmTag(t.side)
    d = p - center(t)[0]
    move(t, "Align tool", t.move_by_displacement(a, x=d[0], y=d[1], z=d[2]))


def act(t):
    a = ArmTag(t.side)
    g = t.center
    if t.skill == "Dip":
        approach(t, g + [0, 0, 0.048])
        approach(t, g - [0, 0, t.depth + 0.008])
    if t.skill == "Scan":
        approach(t, g + [0, 0, 0.118])
    if t.skill == "Fill":
        approach(t, g - [0, 0, 0.131])
        settle(t, 620)
    if t.skill == "Scoop":
        p = center(t)[0]
        approach(t, [g[0], p[1] + 0.047, 0.739])
        approach(t, [g[0], g[1] - 0.014, 0.740])
        settle(t, 90)
        move(t, "Lift", t.move_by_displacement(a, y=-0.027, z=0.060))
    if t.skill == "Pour":
        approach(t, g + [-0.060, 0, 0.115])
        q = R.from_quat(np.roll(t.robot.get_left_ee_pose()[3:], -1))
        pivot = center(t)[0]
        ee = np.asarray(t.robot.get_left_ee_pose()[:3])
        for ang in [12, 27]:
            target = R.from_euler("y", ang, degrees=True) * q
            pos = pivot + R.from_euler("y", ang, degrees=True).apply(ee - pivot)
            move(t, "Tip", t.move_to_pose(a, np.r_[pos, np.roll(target.as_quat(), 1)]))
            settle(t, 40)
    settle(t, 230)


def read_code(t, c, rot, row):
    import cv2

    eye = c + rot[:, 2] * 0.005
    delta = t.center - eye
    distance = float(-delta @ rot[:, 2])
    radial = float(np.linalg.norm(delta + distance * rot[:, 2]))
    aligned = 0.1 <= distance <= 0.16 and radial <= 0.021 and rot[2, 2] >= 0.93
    t.nscan = t.nscan + 1 if aligned else 0
    decoded = None
    if aligned and t.nscan % 10 == 1:
        frame = rot @ np.array([[0, -1, 0], [0, 0, 1], [-1, 0, 0]])
        t.sensor.set_pose(sapien.Pose(eye, np.roll(R.from_matrix(frame).as_quat(), 1)))
        t.scene.update_render()
        t.sensor.take_picture()
        img = (
            (t.sensor.get_picture("Color")[:, :, :3] * 255).clip(0, 255).astype("uint8")
        )
        decoded = t.reader.detectAndDecode(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY))[0]
    row.update(
        target=t.code,
        decoded=decoded,
        aligned=bool(aligned),
        range=distance,
        miss=radial,
    )


def instrument(t, row):
    c, rot = center(t)
    s = t.skill
    g = t.center
    row.update(variant=t.variant, up=float(rot[2, 2]), tip=c.tolist())
    if s == "Scan":
        read_code(t, c, rot, row)
    if s == "Dip":
        row.update(
            depth=float(g[2] - c[2]),
            required=t.depth,
            inside=bool(max(abs(c[:2] - g[:2])) < 0.042),
        )
    if s == "Fill":
        under = bool(
            max(abs(c[:2] - g[:2])) < 0.019
            and 0.062 < g[2] - c[2] < 0.19
            and rot[2, 2] > 0.92
        )
        if (under or t.timer > 0) and len(t.balls) < t.dose:
            t.timer += 1
            if t.timer >= 25 and (t.timer - 25) % 50 == 0:
                bead(
                    t,
                    g
                    + np.array(
                        [
                            0.006 * (-1) ** len(t.balls),
                            0.003 * (len(t.balls) % 3 - 1),
                            -0.013,
                        ]
                    ),
                )
        row.update(dose=t.dose, under=under)
    if s in ("Fill", "Pour", "Scoop"):
        balls = np.array([b.get_pose().p for b in t.balls]).reshape(-1, 3)
        local = (balls - c) @ rot
        held = []
        passed = []
        inside = []
        lost = []
        for k, (x, y, z) in enumerate(local):
            if (
                abs(x) <= 0.034
                and abs(y) <= 0.030
                and 0.005 < z < (0.034 if s == "Scoop" else 0.047)
            ):
                held.append(k)
            if balls[k, 2] < FLOOR + 0.022:
                lost.append(k)
        row.update(kept=held, lost=lost, n=len(balls))
        if s == "Pour":
            for k, (x, y, z) in enumerate(balls - g):
                if abs(x) < t.width - 0.004 and abs(y) < 0.068:
                    if 0.006 < z < 0.063:
                        inside.append(k)
                    if 0.063 <= z <= 0.089:
                        passed.append(k)
            row.update(mouth=passed, received=inside)
        if s == "Scoop":
            row.update(clearance=float(c[2] - FLOOR))
