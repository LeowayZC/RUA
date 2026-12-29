"""Observation-only recorder for the frozen RoboTwin adapters."""

import gc
import io
import json
import os
import time
import urllib.request
from pathlib import Path
import imageio.v2 as imageio
import numpy as np
import sapien
from PIL import Image, ImageDraw
from scipy.spatial.transform import Rotation
from record import font, metric
from link import Episode
from atomic_score import HZ


def retain_planners():
    from envs.robot import robot

    original = robot.CuroboPlanner
    store = {}

    class Cached(original):
        def __new__(cls, *args, **kw):
            key = kw["yml_path"]
            if key not in store:
                store[key] = super().__new__(cls)
            return store[key]

        def __init__(self, *args, **kw):
            if hasattr(self, "motion_gen"):
                for p in (self.motion_gen, self.motion_gen_batch):
                    p.reset(reset_seed=True)
                return
            super().__init__(*args, **kw)

    robot.CuroboPlanner = Cached


class Recorded(Episode):
    current = None

    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        Recorded.current = self
        self.folder = Path(os.environ["TRACE"]).parent
        self.model = os.environ["CHECKPOINT"]
        self.requests = []
        self.clock = []
        t = self.t
        t.z0 = self.initial["p"][2]
        t.peak = 0
        t.impact = False
        eye = np.array([0.32, -0.78, 1.42])
        aim = np.array([0.0, 0.025, 0.91])
        if t.skill == "Open":
            eye = np.array([0.72, -0.90, 1.47])
        elif t.skill == "Handover":
            eye = np.array([0.1, -0.67, 1.26])
        elif t.skill in ("Press", "Strike"):
            sign = 1 if t.side == "left" else -1
            eye = np.array([0.26 * sign, -0.6, 1.22])
            aim = np.array([-0.095 * sign, -0.01, 0.88])
        x = aim - eye
        x /= np.linalg.norm(x)
        y = np.cross([0, 0, 1], x)
        y /= np.linalg.norm(y)
        q = Rotation.from_matrix(np.stack([x, y, np.cross(x, y)], axis=1)).as_quat()
        cam = t.scene.add_camera("review", 640, 480, np.deg2rad(44), 0.01, 10.0)
        cam.set_pose(sapien.Pose(eye, np.roll(q, 1)))
        self.cams = (cam, t.cameras.left_camera, t.cameras.right_camera)
        self.writer = imageio.get_writer(
            str(self.folder / "demo.mp4"),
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
        self.draw(t, self.initial, self.judge)
        self.on_frame = self.draw

    def draw(self, t, r, j, final=False):
        t.peak = max(t.peak, r.get("travel", 0))
        t.impact |= j.event
        if not final and j.count % 10:
            return
        self.clock.append([j.count, time.monotonic_ns(), time.time_ns()])
        t._update_render()
        im = Image.new("RGB", (960, 576), "#091928")
        for cam, xy in zip(self.cams, [(0, 40), (640, 40), (640, 280)]):
            cam.take_picture()
            im.paste(
                Image.fromarray(
                    (cam.get_picture("Color")[:, :, :3] * 255)
                    .clip(0, 255)
                    .astype("uint8")
                ),
                xy,
            )
        d = ImageDraw.Draw(im)
        title = f"{t.skill}   /   {t.text}"
        size = 17
        while font(size).getlength(title) > 820:
            size -= 1
        d.text((12, 20), title, font=font(size), anchor="lm", fill="white")
        d.text(
            (944, 20),
            f"{j.count / HZ:05.2f} s   1x",
            font=font(17),
            anchor="rm",
            fill="#6be2c8",
        )
        for title, x, y in [
            ("OVERVIEW", 9, 49),
            ("LEFT WRIST", 649, 49),
            ("RIGHT WRIST", 649, 289),
        ]:
            d.rectangle((x, y, x + 110, y + 22), fill="#0e2639")
            d.text((x + 7, y + 3), title, font=font(12), fill="white")
        d.text(
            (12, 525),
            f"{self.model}    /    V{t.variant}    /    seed {t.seed}    /    {t.take_action_cnt} actions",
            font=font(15),
            fill="#83cef5",
        )
        d.text((12, 549), metric(t, r), font=font(16), fill="white")
        d.text(
            (944, 549),
            "PASS" if j.first else ("FAIL" if final else "IN PROGRESS"),
            font=font(17),
            anchor="rm",
            fill="#64ecc1" if j.first else "#ffcb76",
        )
        frame = np.asarray(im)
        for _ in range(25 if final else 1):
            self.writer.append_data(frame)

    def save(self, path):
        self.draw(self.t, self.judge.previous, self.judge, True)
        self.writer.close()
        self.on_frame = None
        (self.folder / "clock.json").write_text(json.dumps(self.clock))
        (self.folder / "wire.json").write_text(json.dumps(self.requests))
        super().save(path)
        Recorded.current = None


def fast(root):
    import rt_fast as f

    class Lane(f.Atomic):
        def open(self, task, seed):
            path = Path(root, "current.json")
            job = json.loads(path.read_text())
            os.environ.update(
                TRACE=job["trace"], VARIANT=str(job["variant"]), CHECKPOINT=job["model"]
            )
            if hasattr(self, "ep"):
                self.ep = None
            gc.collect()
            return super().open(task, seed)

    f.Episode = Recorded
    f.sim.TwinSim = Lane
    return f.daemon.main(
        [
            "rua_harness.benches.robotwin.server",
            os.environ["SOCKET"],
            "--idle-s",
            "1800",
        ]
    )


def metering(port):
    orig = urllib.request.OpenerDirector.open

    def wrapped(self, req, *args, **kw):
        if (
            getattr(req, "full_url", None)
            != f"http://127.0.0.1:{port}/v1/chat/completions"
        ):
            return orig(self, req, *args, **kw)
        ep = Recorded.current
        start = time.monotonic_ns()
        with orig(self, req, *args, **kw) as response:
            body = response.read()
            end = time.monotonic_ns()
            if response.status != 200:
                raise RuntimeError(response.status)
        data = json.loads(body)
        ep.requests.append(
            dict(
                ms=(end - start) / 1e6,
                step=len(ep.rows),
                start=start,
                end=end,
                usage=data.get("usage"),
                choice=data["choices"][0],
            )
        )
        return io.BytesIO(body)

    urllib.request.OpenerDirector.open = wrapped


if __name__ == "__main__":
    retain_planners()
    fast(os.environ["RUN_ROOT"])
