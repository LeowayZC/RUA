"""Film a reference execution using a review camera and the two actual wrist views."""

from functools import lru_cache
import imageio.v2 as imageio
from PIL import Image, ImageDraw, ImageFont
import numpy as np
import sapien
from scipy.spatial.transform import Rotation
from atomic_score import HZ


@lru_cache(None)
def font(n):
    return ImageFont.truetype("DejaVuSans-Bold.ttf", n)


def metric(t, r):
    if t.skill == "Scan":
        if r["decoded"] is not None:
            t.last_read = r["decoded"]
        return f"Range {1000 * r['range']:.0f} mm   /   Alignment {int(r['aligned'])}   /   Last read {getattr(t, 'last_read', '--')}"
    if t.skill == "Dip":
        return f"Inside {int(r['inside'])}   /   Depth {max(0, r['depth']) * 1000:.0f} mm   /   Target {1000 * r['required']:.0f} mm"
    if t.skill == "Fill":
        return f"Received {len(r['kept'])} / {r['dose']}   /   Dispensed {r['n']}"
    if t.skill == "Scoop":
        return f"Scooped {len(r['kept'])} / 3   /   Lift {1000 * r['clearance']:.0f} mm"
    if t.skill == "Pour":
        return f"In bin {len(r['received'])} / 5   /   Source {len(r['kept'])} / 5"
    if t.skill in ("Push", "Pull"):
        return f"Goal error {1000 * r['error']:.1f} mm   /   Grip {int(r['hold'])}   /   Table contact {int(r['table'])}"
    if t.skill == "Rotate":
        return f"Object yaw {r['yaw']:.1f} deg   /   Grip {int(r['hold'])}"
    if t.skill == "Shake":
        return f"Axis {'XYZ'[t.variant]}   /   Position {r['p'][t.variant] * 1000:.1f} mm   /   Grip {int(r['hold'])}"
    if t.skill == "Pick":
        return f"Lift {(r['p'][2] - t.z0) * 1000:.0f} mm    /    Dual contact {int(r['hold'])}"
    if t.skill == "Place":
        return f"Offset {r['error'] * 1000:.1f} mm    /    Supported {int(r['supported'])}    /    Tilt {r['tilt']:.1f} deg"
    if t.skill == "Open":
        return f"Hinge opening {r['opening']:.1%}    /    Goal 70%"
    if t.skill == "Handover":
        return f"Giver grip {int(r['hold'])}    /    Receiver grip {int(r['other'])}    /    On table {int(r['table'])}"
    if t.skill == "Press":
        return f"Travel {r['travel']:.1%}    /    Peak {t.peak:.1%}"
    return (
        f"Head height {r['head'][2] * 1000:.0f} mm    /    Impact seen {int(t.impact)}"
    )


class Movie:
    def __init__(self, ep, path):
        t = ep.t
        t.z0 = ep.initial["p"][2]
        t.peak = 0
        t.impact = False
        cam = t.scene.add_camera("review", 960, 720, np.deg2rad(42), 0.01, 10.0)
        aim = np.array([0.0, 0.0, 0.91])
        eye = np.array([0.36, -0.56, 1.42])
        if t.skill == "Open":
            eye = np.array([0.72, -0.90, 1.47])
        if t.skill == "Press":
            aim = np.array([-0.115, -0.08, 0.87])
            eye = np.array([0.26, -0.50, 1.13])
        if t.skill == "Strike":
            aim = np.array([-0.10, 0.0, 0.865])
            eye = np.array([0.24, -0.54, 1.21])
        if t.skill == "Handover":
            aim = np.array([-0.03, 0.0, 0.96])
            eye = np.array([0.12, -0.56, 1.25])
        if t.skill == "Pick":
            aim = np.array([-0.04, 0.10, 0.90])
            eye = np.array([0.33, -0.85, 1.32])
        x = aim - eye
        x /= np.linalg.norm(x)
        y = np.cross([0, 0, 1], x)
        y /= np.linalg.norm(y)
        q = Rotation.from_matrix(np.stack([x, y, np.cross(x, y)], axis=1)).as_quat()
        cam.set_pose(sapien.Pose(eye, np.roll(q, 1)))
        self.cams = [cam, t.cameras.left_camera, t.cameras.right_camera]
        self.writer = imageio.get_writer(
            str(path),
            fps=25,
            codec="libx264",
            quality=None,
            macro_block_size=1,
            ffmpeg_params=[
                "-threads",
                "3",
                "-crf",
                "18",
                "-preset",
                "veryfast",
                "-movflags",
                "+faststart",
            ],
        )
        self.draw(t, ep.initial, ep.judge)
        ep.on_frame = self.draw

    def draw(self, t, r, j, final=False):
        t.peak = max(t.peak, r.get("travel", 0))
        t.impact |= j.event
        if not final and j.count % 10:
            return
        t._update_render()
        im = Image.new("RGB", (1440, 880), "#091928")
        for i, cam in enumerate(self.cams):
            cam.take_picture()
            rgb = (
                (cam.get_picture("Color")[:, :, :3] * 255).clip(0, 255).astype("uint8")
            )
            v = Image.fromarray(rgb)
            if i:
                v = v.resize((480, 360), Image.Resampling.BILINEAR)
            im.paste(v, [(0, 66), (960, 66), (960, 426)][i])
        d = ImageDraw.Draw(im)
        label = t.skill.upper() + "    /    " + t.text
        size = 24
        while font(size).getlength(label) > 1160:
            size -= 1
        d.text((24, 32), label, font=font(size), anchor="lm", fill="#f0fbff")
        d.text(
            (1416, 32),
            f"{j.count / HZ:05.2f} s     1x",
            anchor="rm",
            font=font(25),
            fill="#6be2c8",
        )
        for title, x, y in [
            ("OVERVIEW", 14, 80),
            ("LEFT WRIST", 974, 80),
            ("RIGHT WRIST", 974, 440),
        ]:
            d.rounded_rectangle((x, y, x + 159, y + 32), 6, fill="#0e2639")
            d.text((x + 10, y + 4), title, font=font(17), fill="white")
        d.text(
            (22, 800),
            "ROBOTWIN   /   SCRIPTED     +     " + r["phase"],
            font=font(19),
            fill="#83cef5",
        )
        d.text((22, 836), metric(t, r), font=font(23), fill="white")
        d.text(
            (1415, 808),
            f"Seed {t.seed}     /     {j.count} steps",
            font=font(18),
            anchor="rm",
            fill="#c2d9e9",
        )
        d.text(
            (1415, 850),
            "PASS" if j.first else ("FAIL" if final else "IN PROGRESS"),
            anchor="rm",
            font=font(24),
            fill="#64ecc1" if j.first else "#ffcb76",
        )
        for _ in range(25 if final else 1):
            self.writer.append_data(np.asarray(im))

    def close(self, ep):
        self.draw(ep.t, ep.judge.previous, ep.judge, True)
        self.writer.close()
