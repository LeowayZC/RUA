"""Five synchronized views, retaining every request wait and every physical movement."""

import contextlib
import math
import os
from functools import lru_cache
from pathlib import Path
import subprocess
import sys
from paired_replay import HZ, FPS, CASES, NAMES, ORDER, read

W, H = 1920, 1296
BG, PANEL, INK, MUTE = "#091621", "#122735", "#f2f8ff", "#b5cbd6"
BLUE, GOLD, OK, RED = "#73cdff", "#ffcc75", "#67edc4", "#ff968d"
SHORT = ("Fast 27B", "Fast 9B", "RL-Fast", "CoSFT", "CPT")


def spans(r):
    elapsed = 0.0
    for j, (ms, c) in enumerate(zip(r["ms"], r["calls"])):
        step = c["step"]
        stop = r["steps"] if j + 1 == r["turns"] else r["calls"][j + 1]["step"]
        if not 0 <= step <= stop <= r["steps"] or ms <= 0:
            raise ValueError("bad request timing")
        begin = elapsed + step / HZ
        elapsed += ms / 1000
        end = elapsed + step / HZ
        yield (begin, end, j, step, True)
        if stop > step:
            yield (end, elapsed + stop / HZ, j, step, False)
    assert math.isclose(elapsed + r["steps"] / HZ, r["elapsed"])


def frames(r, n):
    events = iter(spans(r))
    event = next(events)
    for i in range(n):
        t = i / FPS
        while event and t >= event[1] - 1e-9:
            event = next(events, None)
        if not event:
            yield (
                len(r["states"]) - 1,
                r["turns"] - 1,
                None,
                sum(r["ms"]) / 1000,
                r["steps"] / HZ,
            )
            break
        begin, end, j, step, waiting = event
        physical = step / HZ + (0 if waiting else t - begin)
        index = min(len(r["states"]) - 2, math.floor(physical * FPS + 1e-7))
        yield index, j, waiting, t - physical, physical


@lru_cache(None)
def font(n):
    from PIL import ImageFont

    return ImageFont.truetype(
        os.environ["CJK_FONT"], n, index=int(os.getenv("CJK_INDEX", "0"))
    )


@lru_cache(3200)
def glyph(s, n, color):
    from PIL import Image, ImageDraw

    f = font(n)
    x, y, a, b = f.getbbox(s)
    mask = Image.new("L", (a - x, b - y))
    ImageDraw.Draw(mask).text((-x, -y), s, font=f, fill=255)
    return Image.new("RGB", mask.size, color), mask


def label(img, x, y, s, n=21, color=INK, right=False):
    ink, mask = glyph(s, n, color)
    img.paste(ink, (x - ink.width * int(right), y - ink.height // 2), mask)


def stamp(t):
    return f"{int(t // 60):02}:{int(t % 60):02}.{int((t + 1e-7) * 10) % 10}"


def base(key, items, total):
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    name, variant, seed = key.split("_")
    title, rule = CASES[key]
    label(img, 24, 42, name.upper(), 32, OK)
    label(img, 250, 42, title, 33)
    label(
        img,
        820,
        42,
        f"RoboTwin    /    布局 {variant}    /    seed {seed}    /    同步原速  1×",
        22,
        MUTE,
    )
    for i in range(6):
        x, y = 24 + i % 3 * 632, 86 + i // 3 * 604
        d.rounded_rectangle((x, y, x + 607, y + 583), radius=14, fill=PANEL)
        if i < 5:
            label(img, x + 15, y + 24, NAMES[i], 24)
    label(img, x + 20, y + 35, "五路时间轴", 27)
    label(img, x + 371, y + 35, "推理", 21, BLUE)
    label(img, x + 467, y + 35, "执行", 21, GOLD)
    for z, col in ((352, BLUE), (448, GOLD)):
        d.ellipse((x + z, y + 29, x + z + 11, y + 40), fill=col)
    for i, r in enumerate(items):
        cy = y + 91 + i * 53
        label(img, x + 20, cy, SHORT[i], 20, MUTE)
        d.rectangle((x + 144, cy - 9, x + 580, cy + 9), fill=BG)
        for a, b, _, _, waiting in spans(r):
            start = x + 144 + int(a * 436 / total)
            d.rectangle(
                (start, cy - 9, x + 144 + int(b * 436 / total), cy + 9),
                fill=BLUE if waiting else GOLD,
            )
    d.line((x + 20, y + 345, x + 588, y + 345), fill="#35505d", width=2)
    label(img, x + 20, y + 382, "达标条件", 20, OK)
    label(img, x + 20, y + 422, rule, 24)
    note = {
        "Scan": "持续对准 ≥ 0.30 秒 · 读头图像实际解码",
        "Dip": "稳定 0.5 秒 · 负值表示高于液面 · 仅测几何",
    }.get(name, "满足条件后须通过 0.5 秒稳定性检查")
    label(img, x + 20, y + 461, note, 20, MUTE)
    label(img, x + 20, y + 514, "计时包含模型请求和仿真动作。", 19, MUTE)
    label(img, x + 20, y + 548, "不计工具处理和渲染。结束后画面定格。", 19, MUTE)
    return img


def overlay(img, origin, r, ev):
    from PIL import ImageDraw

    x, y = origin
    idx, j, waiting, wait, physical = ev
    done = waiting is None
    col = (OK if r["success"] else RED) if done else (BLUE if waiting else GOLD)
    if done:
        title = (
            "成功"
            if r["success"]
            else {
                "turn_limit": "失败 · 轮次用尽",
                "finish": "失败 · 提前结束",
                "episode_over": "失败 · 步数用尽",
            }.get(r["end"], "失败")
        )
        left = f"共 {j + 1} 轮   ·   {r['elapsed']:.2f} s 结束"
    else:
        title = "模型推理" if waiting else "动作执行"
        left = f"第 {j + 1:02} 轮   ·   {r['ms'][j]:,.0f} ms"
    d = ImageDraw.Draw(img)
    d.rectangle((x + 294, y + 4, x + 598, y + 43), fill=PANEL)
    label(img, x + 592, y + 24, title, 22, col, True)
    d.rectangle((x + 1, y + 502, x + 606, y + 571), fill=PANEL)
    d.rectangle((x, y + 502, x + 607, y + 505), fill=col)
    label(img, x + 15, y + 526, left, 21, col)
    label(img, x + 593, y + 526, r["states"][idx], 20, INK, True)
    label(img, x + 15, y + 561, f"累计推理 {wait:.2f} s", 19, MUTE)
    label(img, x + 593, y + 561, f"执行 {physical:.2f} s", 19, MUTE, True)


def render(folder, out, key):
    from PIL import Image, ImageDraw
    from imageio_ffmpeg import get_ffmpeg_exe

    items = read(folder / (key + ".json"))
    assert (
        tuple(r["name"] for r in items) == ORDER
        and len({r["case_id"] for r in items}) == 1
    )
    total = max(r["elapsed"] for r in items)
    n = math.ceil(total * FPS) + FPS
    img = base(key, items, total)
    bar = img.crop((1432, 764, 1869, 1003))
    pos = [(24 + i % 3 * 632, 86 + i // 3 * 604) for i in range(5)]
    it = [frames(r, n) for r in items]
    current = [-1] * 5
    seen = [None] * 5
    temp = out / (key + ".part.mp4")
    ff = [
        get_ffmpeg_exe(),
        "-nostdin",
        "-loglevel",
        "error",
        "-xerror",
        "-threads",
        "1",
        "-filter_threads",
        "1",
    ]
    with contextlib.ExitStack() as stack:
        sources = [
            stack.enter_context(
                subprocess.Popen(
                    ff
                    + [
                        "-i",
                        str(folder / (key + "-" + m + ".mp4")),
                        "-f",
                        "rawvideo",
                        "-pix_fmt",
                        "rgb24",
                        "-",
                    ],
                    stdout=subprocess.PIPE,
                )
            )
            for m in ORDER
        ]
        writer = stack.enter_context(
            subprocess.Popen(
                ff
                + [
                    "-y",
                    "-f",
                    "rawvideo",
                    "-s",
                    f"{W}x{H}",
                    "-r",
                    str(FPS),
                    "-pix_fmt",
                    "rgb24",
                    "-i",
                    "-",
                    "-an",
                    "-c:v",
                    "libx264",
                    "-threads",
                    "4",
                    "-preset",
                    "veryfast",
                    "-crf",
                    "18",
                    "-g",
                    "50",
                    "-pix_fmt",
                    "yuv420p",
                    "-movflags",
                    "+faststart",
                    str(temp),
                ],
                stdin=subprocess.PIPE,
            )
        )
        for i in range(n):
            for k, (r, source) in enumerate(zip(items, sources)):
                ev = next(it[k], None)
                if not ev:
                    continue
                idx, j, waiting, wait, physical = ev
                x, y = pos[k]
                if current[k] < idx:
                    while current[k] < idx:
                        raw = source.stdout.read(608 * 456 * 3)
                        if len(raw) != 608 * 456 * 3:
                            raise ValueError("missing source frame")
                        current[k] += 1
                    img.paste(Image.frombytes("RGB", (608, 456), raw), (x, y + 46))
                ident = (j, waiting)
                if ident != seen[k] or i % 3 == 0:
                    overlay(img, pos[k], r, ev)
                    seen[k] = ident
            img.paste(bar, (1432, 764))
            px = 1432 + int(min(i / FPS / total, 1) * 436)
            d = ImageDraw.Draw(img)
            d.rectangle((px, 767, px + 2, 1002), fill=INK)
            d.rectangle((1530, 10, 1919, 72), fill=BG)
            label(
                img,
                1896,
                42,
                stamp(min(i / FPS, total)) + "   /   " + stamp(total),
                29,
                INK,
                True,
            )
            writer.stdin.write(img.tobytes())
        writer.stdin.close()
        for k, source in enumerate(sources):
            assert current[k] == len(items[k]["states"]) - 1
            if len(source.stdout.read()) != 24 * 608 * 456 * 3 or source.wait():
                raise ValueError("source duration mismatch")
        if writer.wait():
            raise RuntimeError("encoding failed")
    temp.replace(out / (key + ".mp4"))
    print(key, n, n / FPS, flush=True)


if __name__ == "__main__":
    folder, out = map(Path, sys.argv[1:3])
    for key in sys.argv[3:] or CASES:
        render(folder, out, key)
