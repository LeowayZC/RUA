"""Record one synchronized frame per control step. No inserted pauses."""

import imageio.v2 as imageio
import mujoco
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from score import HZ, WINDOW, Scorer


class Recorder:
    def __init__(self, path, policy=None):
        self.policy = policy
        self.path = path
        self.render = None
        self.writer = None
        self.fonts = {}

    def start(self, t, skill, index, state):
        self.skill = skill
        self.index = index
        self.count = 0
        self.judge = Scorer(skill, state)
        self.writer = imageio.get_writer(
            str(self.path),
            fps=HZ,
            codec="libx264",
            macro_block_size=1,
            quality=None,
            ffmpeg_params=[
                "-crf",
                "17",
                "-preset",
                "veryfast" if self.policy else "fast",
                "-threads",
                "4",
                "-movflags",
                "+faststart",
            ],
        )
        t.m.vis.global_.offwidth = 832
        t.m.vis.global_.offheight = 624
        if self.policy:
            t.m.vis.quality.offsamples = 0
        self.render = mujoco.Renderer(t.m, 624, 832)
        self.render.scene.flags[mujoco.mjtRndFlag.mjRND_SHADOW] = 0
        self.cam = mujoco.MjvCamera()
        self.cam.lookat[:] = (
            [0, 0.05, 0.15] if t.i < 3 else [0, -0.16 if t.i < 6 else 0.16, 1.07]
        )
        self.cam.distance = 0.83 if t.i < 3 else 0.70
        self.cam.azimuth = 143 if t.i < 3 else (-137 if t.i < 6 else 137)
        self.cam.elevation = -28 if t.i < 3 else -23
        if self.policy and t.i in (5, 8):
            self.cam.lookat[:] = t.d.xpos[t.target] + [0, 0, 0.05]
            self.cam.distance = 1.05
            self.cam.azimuth = 125
        self.opt = mujoco.MjvOption()
        self.opt.geomgroup[0] = 0
        self.frame(t, {**state, "phase": "start"})

    def font(self, n, bold):
        if (n, bold) not in self.fonts:
            self.fonts[n, bold] = ImageFont.truetype(
                "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", n
            )
        return self.fonts[n, bold]

    def frame(self, t, row):
        image = Image.new("RGB", (1280, 800), "#0c1f2b")
        draw = ImageDraw.Draw(image)

        def text(pos, string, n=19, color="#f4fafc", bold=False):
            draw.text(pos, string, font=self.font(n, bold), fill=color)

        if self.count:
            self.judge.step(row)
        good = "#69ebbf"
        text(
            (18, 11),
            "LIBERO    /    ATOMIC     +     " + (self.policy or "SCRIPTED CONTROL"),
            15,
            good,
            True,
        )
        text(
            (18, 34),
            self.skill
            + "    /    "
            + (
                "Orange juice",
                "Milk",
                "Ketchup",
                "Top drawer",
                "Bottom drawer",
                "Microwave",
            )[t.i if t.i < 3 else 3 + t.i % 3],
            29,
            bold=True,
        )
        text((919, 17), f"Initial state {self.index}    ·    20 Hz    ·    1x", 19)
        text(
            (919, 43),
            f"{self.count / HZ:05.2f} s     /     Step {self.count:03d}",
            20,
            good,
            True,
        )
        for cam, x, y, w, title in [
            (self.cam, 12, 82, 832, "OVERVIEW"),
            ("agentview", 852, 82, 416, "AGENT"),
            ("robot0_eye_in_hand", 852, 396, 416, "WRIST"),
        ]:
            self.render.update_scene(t.d, camera=cam, scene_option=self.opt)
            frame = Image.fromarray(self.render.render())
            if w < 832:
                frame = frame.resize((416, 312), Image.Resampling.LANCZOS)
            image.paste(frame, (x, y))
            draw.rounded_rectangle((x + 9, y + 9, x + 131, y + 37), 5, fill="#152d3b")
            text((x + 19, y + 14), title, 14, bold=True)
        text((18, 721), "PHASE", 14, good, True)
        text((18, 744), row["phase"].capitalize(), 23, bold=True)
        if self.skill == "Pick":
            value = f"Lift  {1000 * row['clearance']:.0f} mm     |     Dual contact  {'YES' if row['held'] else 'NO'}"
        elif self.skill == "Place":
            value = f"Basket support  {'YES' if row['floor'] else 'NO'}     |     Jaw  {1000 * row['width']:.0f} mm"
        else:
            value = f"Opening  {row['opening'] * 100:.1f}%     |     Target  {'>= 70%' if self.skill == 'Open' else '<= 10%'}"
        text((247, 721), "SIMULATOR MEASUREMENT", 14, good, True)
        text((247, 746), value, 21)
        text((914, 721), "STABILITY CHECK", 14, good, True)
        label = "PASS" if self.judge.success else "In progress"
        text(
            (914, 745),
            f"{len(self.judge.window):02d} / {WINDOW}     {label}",
            22,
            good if self.judge.success else "#ffdd91",
            True,
        )
        self.emit(image)
        self.count += 1

    def emit(self, image):
        self.writer.append_data(np.asarray(image))

    def finish(self, report):
        if self.count != 1 + report["steps"] or self.judge.success != report["success"]:
            raise ValueError("video/score mismatch")

    def close(self):
        if self.writer:
            self.writer.close()
        if self.render:
            self.render.close()
