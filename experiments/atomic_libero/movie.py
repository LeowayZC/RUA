"""Re-render all OSC steps and validate each against the original scored trace."""

import argparse, contextlib, hashlib, json, time
from pathlib import Path
from collections import defaultdict
import numpy as np
from PIL import ImageDraw
import imageio.v2 as imageio
from paired import Scene, key, registry, save
from render import Recorder
from score import HZ


class Movie(Recorder):
    def __init__(self, path, r):
        super().__init__(path, r["model"])
        self.requests = defaultdict(list)
        self.r = r
        self.n = 0
        self.wait = 0.0
        for k, call in enumerate(r["calls"], 1):
            self.requests[call["step"]].append((k, call["ms"]))

    def caption(self, image, title, detail, color, n):
        frame = image.copy()
        draw = ImageDraw.Draw(frame)
        draw.rectangle((12, 621, 844, 706), fill="#10222e")
        draw.text((28, 635), title, font=self.font(22, True), fill=color)
        draw.text((28, 666), detail, font=self.font(17, False), fill="#f6fbff")
        array = np.asarray(frame)
        for _ in range(n):
            self.writer.append_data(array)
        self.n += n

    def emit(self, image):
        for k, ms in self.requests[self.count]:
            start = round(self.wait * HZ)
            self.wait += ms / 1000
            self.caption(
                image,
                f"MODEL REQUEST  {k:02d}    /    {ms:,.0f} ms",
                "Inference wait    |    Simulation paused",
                "#6ddfff",
                max(1, round(self.wait * HZ) - start),
            )
        if self.count < len(self.r["rows"]):
            self.writer.append_data(np.asarray(image))
            self.n += 1
        else:
            title = "PASS" if self.r["success"] else "FAIL"
            self.caption(
                image,
                title + "    /    " + self.r["reason"],
                f"{len(self.r['calls'])} requests     |     {self.wait:.2f} s inference     |     {self.count / HZ:.2f} s control     |     End card",
                "#69ebbf" if self.r["success"] else "#ffb67b",
                HZ,
            )


def render(r, row, dest):
    tmp = dest.with_suffix(".part.mp4")
    movie = Movie(tmp, r)
    with contextlib.closing(Scene(row)) as s, contextlib.closing(movie):
        assert (
            s.start == r["start"]
            and r["initial"] == s.initial
            and s.prehold == r["prehold"]
        )
        movie.start(s.t, r["skill"], r["index"], s.initial)
        for old in r["rows"]:
            assert not s.done
            s.step(old["action"])
            now = s.rows[-1]
            for name in now:
                if name != "turn" and now[name] != old[name]:
                    raise ValueError((dest, name, now[name], old[name]))
            movie.frame(s.t, dict(now, phase="motion"))
        movie.finish(r)
        assert bool(s.reward) == r["success"]
    with imageio.get_reader(
        str(tmp), format="ffmpeg", input_params=["-threads", "2"]
    ) as reader:
        assert reader.get_meta_data()["fps"] == HZ
        n = reader.count_frames()
        assert n == movie.n and reader.get_data(n - 1).shape == (800, 1280, 3)
    tmp.replace(dest)
    save(
        dest.with_suffix(".audit"),
        dict(
            frames=n,
            steps=len(s.rows),
            case=r["case"],
            model=r["model"],
            sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),
            seconds=n / HZ,
        ),
    )
    print("VIDEO", dest, n, flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folders", nargs="+", type=Path)
    p.add_argument("--worker", type=int, default=0)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--watch", action="store_true")
    args = p.parse_args()
    reg = registry("manifest.json")
    while True:
        missing = 0
        for folder in args.folders:
            for j, row in enumerate(reg):
                if j % args.workers != args.worker:
                    continue
                path = folder / (key(row) + ".json")
                dest = path.with_suffix(".mp4")
                if dest.with_suffix(".audit").is_file() and dest.is_file():
                    continue
                if not path.is_file():
                    missing += 1
                    continue
                start = time.monotonic()
                render(json.loads(path.read_text()), row, dest)
                print("wall", round(time.monotonic() - start, 1), flush=True)
        if not args.watch or not missing or Path("stop_movies").exists():
            break
        time.sleep(15)


if __name__ == "__main__":
    main()
