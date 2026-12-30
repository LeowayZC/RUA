"""Generate a local player with links to model requests."""

import json, base64, math, subprocess
from pathlib import Path
import sys

from paired_replay import read, CASES, NAMES, HZ, FPS
from render_replay import spans


def build(source, out):
    from imageio_ffmpeg import get_ffmpeg_exe
    from audit270 import decode

    tasks = []
    for key, (title, rule) in CASES.items():
        rows = read(source / (key + ".json"))
        assert len(rows) == 5 and len(set(r["case_id"] for r in rows)) == 1
        for r in rows:
            r["jumps"] = [round(a, 5) for a, _, _, _, waiting in spans(r) if waiting]
            r["infer"] = sum(r["ms"]) / 1000
            r["exec"] = r["steps"] / HZ
            r["snapshot"] = [r["states"][c["step"] // 10] for c in r["calls"]]
            r["snapshot"].append(r["states"][-1])
            del r["states"]
        clip = out / (key + ".mp4")
        frames = math.ceil(max(x["elapsed"] for x in rows) * FPS) + FPS
        decode(clip, frames, get_ffmpeg_exe())
        poster = subprocess.check_output(
            [
                get_ffmpeg_exe(),
                "-v",
                "error",
                "-i",
                str(clip),
                "-frames:v",
                "1",
                "-vf",
                "scale=1200:810",
                "-f",
                "image2pipe",
                "-c:v",
                "mjpeg",
                "-q:v",
                "3",
                "-",
            ]
        )
        tasks.append(
            dict(
                title=title,
                key=key,
                rule=rule,
                rows=rows,
                video=True,
                poster="data:image/jpeg;base64," + base64.b64encode(poster).decode(),
            )
        )
        print(key, frames, flush=True)
    page = Path(__file__).with_name("replay.html.in").read_text()
    data = json.dumps(dict(tasks=tasks, names=NAMES), ensure_ascii=False).replace(
        "<", r"\u003c"
    )
    (out / "index.html").write_text(page.replace("/*PAYLOAD*/", data))


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:3]))
