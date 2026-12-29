"""Build fixed-rate five-way comparisons from audited LIBERO episodes."""

import argparse
import contextlib
import hashlib
import json
import os
import subprocess
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from score import HZ, evaluate

ORDER = ("ft27", "ft9", "rl", "cos", "cpt")
CASES = {
    "Pick_1_22": ("抓起牛奶并保持", "双指夹持，离台至少 50 mm"),
    "Place_0_21": ("把橙汁放进篮子", "预抓起步，松爪并由篮底支撑"),
    "Open_3_20": ("打开上层抽屉", "接触后，抽屉开度至少 70%"),
    "Close_8_21": ("关闭微波炉门", "接触后，炉门开度不超过 10%"),
}
W, H = 1920, 1200
BLUE, GOLD, GREEN, RED = "#6fcbff", "#ffcf7a", "#65e4bc", "#ff9982"
BG, PANEL, WHITE, SUB = "#081420", "#132638", "#f3f8fd", "#bdd0df"


def timeline(rec):
    """Match movie.Movie.emit, including ties, repeated calls and final-step calls."""
    calls = defaultdict(list)
    last_step = 0
    for i, call in enumerate(rec["calls"], 1):
        step, ms = call["step"], call["ms"]
        if not last_step <= step <= rec["steps"] or not ms > 0:
            raise ValueError("bad request order or duration")
        calls[step].append((i, ms))
        last_step = step
    frames, wait, ordinal = [], 0.0, 0
    for step in range(rec["steps"] + 1):
        for ordinal, ms in calls[step]:
            end = wait + ms / 1000
            size = max(1, round(end * HZ) - round(wait * HZ))
            for j in range(size):
                frames.append((step, ordinal, ms, wait + (end - wait) * j / size))
            wait = end
        if step < rec["steps"]:
            frames.append((step, ordinal, 0, wait))
    return frames + [(rec["steps"], ordinal, None, wait)] * HZ


def load(root, case):
    out = []
    for model in ORDER:
        base = root / model / case
        record = json.loads(base.with_suffix(".json").read_text())
        audit = json.loads(base.with_suffix(".audit").read_text())
        src = base.with_suffix(".mp4")
        frames = timeline(record)
        score = evaluate(record["skill"], record["initial"], record["rows"])
        if not (
            record["case"] == case == audit["case"]
            and record["model"] == audit["model"]
            and record["steps"] == audit["steps"] == score["steps"]
            and record["success"] == score["success"]
            and record["first_pass_step"] == score["first_pass_step"]
            and len(frames) == audit["frames"]
            and hashlib.sha256(src.read_bytes()).hexdigest() == audit["sha256"]
        ):
            raise ValueError(f"invalid recording {base}")
        if out:
            for key in ("start", "assets", "instruction", "initial", "prehold"):
                if out[0][0][key] != record[key]:
                    raise ValueError(f"unpaired {key} at {base}")
        out.append((record, frames, src))
    return out


def metric(skill, row):
    if skill == "Pick":
        hold = "双指夹持" if row["held"] else "未夹稳"
        return f"{hold}    离台 {round(row['clearance'] * 1000)} mm"
    if skill == "Place":
        floor = "接触篮底" if row["floor"] else "未触篮底"
        return f"{floor}    爪宽 {row['width'] * 1000:.0f} mm"
    touch = "接触中" if row["contact"] else "未接触"
    return f"开度 {row['opening']:.1%}    {touch}"


@lru_cache(maxsize=16)
def font(n, bold):
    from PIL import ImageFont

    return ImageFont.truetype(
        os.environ["CJK_FONT"], n,
        index=int(os.getenv("CJK_BOLD_INDEX", "0")) if bold else 0,
    )


def label(draw, x, y, text, n=23, color=WHITE, bold=False, right=False):
    draw.text((x, y), text, fill=color, font=font(n, bold), anchor="rm" if right else "lm")


def layout(case, items, total):
    from PIL import Image, ImageDraw

    frame = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(frame)
    skill, _, state = case.split("_")
    name, target = CASES[case]
    label(d, 24, 39, f"{skill.upper()}    /    {name}", 35, WHITE, True)
    label(d, 655, 39, f"LIBERO     ·     初态 {state}     ·     同步回放  1×     ·     20 Hz", 23, SUB)
    for i in range(6):
        x, y = 22 + 630 * (i % 3), 78 + 555 * (i // 3)
        d.rounded_rectangle((x - 2, y, x + 613, y + 540), 13, fill=PANEL)
        if i < 5:
            label(d, x + 14, y + 23, items[i][0]["model"], 24, WHITE, True)
    label(d, x + 20, y + 34, "五路时间轴", 28, WHITE, True)
    label(d, x + 590, y + 34, "蓝色推理", 21, BLUE, True, True)
    label(d, x + 460, y + 34, "金色执行", 21, GOLD, True, True)
    for i, (r, seq, _) in enumerate(items):
        top = y + 70 + i * 53
        label(d, x + 20, top + 9, ("Fast 27B", "Fast 9B", "RL-Fast", "CoSFT", "CPT")[i], 21, SUB)
        d.rectangle((x + 146, top, x + 585, top + 20), fill=BG)
        for j, (_, _, ms, _) in enumerate(seq[:-HZ]):
            col = x + 146 + int(j * 440 / total)
            d.line((col, top, col, top + 20), fill=BLUE if ms else GOLD)
    label(d, x + 20, y + 352, target, 24, WHITE, True)
    label(d, x + 20, y + 395, "需持续满足判据并通过 0.5 秒稳定性检查", 21, SUB)
    label(d, x + 20, y + 454, "累计推理按请求计时，执行按仿真步计时。", 21, SUB)
    label(d, x + 20, y + 494, "结束后保持末帧，不计工具与渲染额外耗时。", 21, SUB)
    return frame


def update(tile, r, event, image):
    from PIL import ImageDraw

    step, ordinal, ms, waited = event
    row = r["rows"][step - 1] if step else r["initial"]
    if ms is None:
        color = GREEN if r["success"] else RED
        title = {"success": "成功", "finish": "失败 · 提前结束", "budget": "失败 · 步数用尽",
                 "turns": "失败 · 轮次用尽"}.get(r["reason"], "未达标")
        line = f"结束于 {waited + step / HZ:.2f} s"
    elif ms:
        color, title, line = BLUE, "模型推理", f"第 {ordinal} 次    {ms:,.0f} ms"
    else:
        color, title, line = GOLD, "动作执行", f"执行第 {step + 1} 步"
    tile.paste(image, (0, 46))
    d = ImageDraw.Draw(tile)
    d.rectangle((0, 46, 103, 80), fill=BG)
    label(d, 10, 63, f"{step:03d} 步", 19, WHITE, True)
    d.rectangle((366, 2, 606, 43), fill=PANEL)
    label(d, 596, 23, title, 23, color, True, True)
    d.rectangle((0, 442, 611, 528), fill=PANEL)
    d.rectangle((0, 442, 611, 445), fill=color)
    label(d, 14, 467, line, 22, color, True)
    label(d, 596, 467, metric(r["skill"], row), 22, WHITE, False, True)
    label(d, 14, 509, f"累计推理 {waited:.2f} s    /    {ordinal} 次", 21, SUB)
    label(d, 596, 509, f"执行 {step / HZ:.2f} s", 21, SUB, False, True)


def render(root, case, dest):
    from PIL import Image, ImageDraw
    from imageio_ffmpeg import get_ffmpeg_exe

    items = load(root, case)
    total = max(len(frames) for _, frames, _ in items)
    base = layout(case, items, total)
    origins = [(22 + 630 * (i % 3), 78 + 555 * (i // 3)) for i in range(5)]
    tiles = [base.crop((x, y, x + 612, y + 532)) for x, y in origins]
    common = [get_ffmpeg_exe(), "-loglevel", "error", "-threads", "2", "-filter_threads", "1"]
    tmp = dest.with_suffix(".part.mp4")
    with contextlib.ExitStack() as stack:
        readers = [
            stack.enter_context(subprocess.Popen(common + [
                "-i", str(src), "-vf", "crop=832:538:12:82,scale=612:396",
                "-pix_fmt", "rgb24", "-f", "rawvideo", "-",
            ], stdout=subprocess.PIPE))
            for _, _, src in items
        ]
        writer = stack.enter_context(subprocess.Popen(common + [
            "-y", "-f", "rawvideo", "-s", f"{W}x{H}", "-r", str(HZ),
            "-pix_fmt", "rgb24", "-i", "-", "-pix_fmt", "yuv420p", "-c:v", "libx264",
            "-threads", "5", "-preset", "veryfast", "-crf", "17", "-movflags", "+faststart", str(tmp),
        ], stdin=subprocess.PIPE))
        for j in range(total):
            for i, (r, seq, _) in enumerate(items):
                if j >= len(seq):
                    continue
                raw = readers[i].stdout.read(612 * 396 * 3)
                if len(raw) != 612 * 396 * 3:
                    raise ValueError("short video")
                update(tiles[i], r, seq[j], Image.frombytes("RGB", (612, 396), raw))
                base.paste(tiles[i], origins[i])
            frame = base.copy()
            d = ImageDraw.Draw(frame)
            col = 1428 + int(j * 440 / total)
            d.rectangle((col, 694, col + 2, 943), fill=WHITE)
            label(d, 1894, 39, f"{j / HZ:05.2f}  /  {total / HZ:.2f} s", 30, GREEN, True, True)
            writer.stdin.write(frame.tobytes())
        writer.stdin.close()
        for reader in readers:
            if reader.stdout.read() or reader.wait():
                raise ValueError("unexpected source duration")
        if writer.wait():
            raise RuntimeError("encode failed")
    tmp.replace(dest)
    print(case, total, total / HZ, hashlib.sha256(dest.read_bytes()).hexdigest(), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("cases", nargs="*", default=list(CASES))
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    for selected in args.cases:
        render(args.root, selected, args.output / (selected + ".mp4"))
