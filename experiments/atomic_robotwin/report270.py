"""Offline tables with case-level playback and per-request details."""

from pathlib import Path
from datetime import datetime, timezone, timedelta
import json, base64, subprocess, os
import sys
from statistics import mean
from queue270 import MODELS, TASKS, read


def summary(rows):
    if not rows:
        return None
    calls = [t for r in rows for t in r["ms"]]
    n = len(rows)
    ok = sum(r["success"] for r in rows)
    return dict(
        n=n,
        ok=ok,
        pct=100 * ok / n,
        latency=mean(calls),
        requests=len(calls),
        turns=mean(r["turns"] for r in rows),
    )


def table(rows):
    return {
        name: {
            skill: summary(
                [
                    r
                    for r in rows
                    if r["name"] == name
                    and (not skill or r["key"].startswith(skill + "_"))
                ]
            )
            for skill in ["", *TASKS]
        }
        for name in MODELS
    }


def generate(root, remote=None, adapt=None):
    rows = read(root / "metrics.json")
    assert len({(r["name"], r["key"]) for r in rows}) == len(rows)
    if remote and os.environ.get("REPORT_FFMPEG"):
        for row in rows:
            path = (root / row["video"]).resolve()
            if not path.is_relative_to(root.resolve()):
                raise ValueError("unexpected video path")
            result = subprocess.run(
                [
                    os.environ["REPORT_FFMPEG"],
                    "-v",
                    "error",
                    "-xerror",
                    "-threads",
                    "2",
                    "-sseof",
                    "-0.45",
                    "-i",
                    str(path),
                    "-frames:v",
                    "1",
                    "-q:v",
                    "4",
                    "-f",
                    "image2pipe",
                    "-vcodec",
                    "mjpeg",
                    "pipe:1",
                ],
                stdout=subprocess.PIPE,
                check=True,
            )
            if not result.stdout.startswith(bytes([255, 216])):
                raise ValueError("missing final frame")
            row["preview"] = base64.b64encode(result.stdout).decode()
    data = dict(
        models=MODELS,
        skills=list(TASKS),
        rows=rows,
        summary=table(rows),
        remote=remote,
        updated=datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M"),
    )
    content = Path(__file__).with_name("robotwin.html.in").read_text()
    if adapt:
        content = adapt(content, data, root)
    page = content.replace(
        "/*DATA*/", json.dumps(data, ensure_ascii=False).replace("<", r"\u003c")
    )
    target = root / ("offline.html" if remote else "index.html")
    temp = target.with_suffix(".part")
    temp.write_text(page)
    temp.replace(target)


if __name__ == "__main__":
    generate(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else None)
