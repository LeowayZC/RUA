"""Snapshot only verified formal rows. Hide plots for unmatched samples."""

import json, html, math, datetime, statistics, os, sys, time
from pathlib import Path
from progress_html import MODELS, tr

axes = ["包络抓取", "精细捏取", "单指控制", "手内调整", "插入", "释放放置"]
names = "钢杯搬移 圆柱防滑 二指捏块 三指提盘 食指按键 中指拨块 手内转块 指间移棒 圆销入孔 方榫对齐 定点放杯 叠放方块".split()
colors = [
    "#0d6483",
    "#c65732",
    "#707829",
    "#80439a",
    "#d69914",
    "#106e50",
    "#a83963",
    "#444dab",
]


def radial(values):
    def xy(i, r):
        t = i * math.pi / 3
        return 350 + math.sin(t) * r, 288 - math.cos(t) * r

    def pts(v):
        return " ".join("%.1f,%.1f" % xy(i, n * 2) for i, n in enumerate(v))

    data = '<svg viewBox="0 0 700 580" style="width:100%;max-width:750px;background:white">'
    for n in [20, 40, 60, 80, 100]:
        data += f'<polygon fill="none" stroke="#cdd9e7" points="{pts([n] * 6)}"/><text x="357" y="{288 - 2 * n}" font-size="12">{n}</text>'
    for i, l in enumerate(axes):
        x, y = xy(i, 200)
        u, v = xy(i, 246)
        data += f'<path d="M350 288 L{x} {y}" stroke="#cdd9e7"/><text font-size="16" text-anchor="middle" x="{u}" y="{v + 5}">{l}</text>'
    labels = ""
    for i, (name, row) in enumerate(values.items()):
        data += f'<polygon id="c{i}" stroke="{colors[i]}" stroke-width="2.7" fill="{colors[i]}" fill-opacity=".035" points="{pts(row)}"/>'
        labels += f"<label style=\"color:{colors[i]}\"><input type=\"checkbox\" checked onchange=\"document.getElementById('c{i}').style.display=this.checked?'':'none'\">{name}</label> "
    return data + "</svg><div>" + labels + "</div>"


def board(root, out):
    r = {name: {} for name in MODELS}
    hashes = {}
    checks = set()
    for model in MODELS:
        for p in (root / model).glob("T*/scored.json"):
            d = json.loads(p.read_text())
            k = tuple(d[f] for f in ("task", "level", "seed"))
            assert (
                k not in r[model]
                and d["result"]["model"] == model
                and d["result"]["success"] == d["score"]["success"]
            )
            checks.add(d["diagnostics"])
            assert hashes.setdefault(k, d["initial"]) == d["initial"]
            r[model][k] = d
    assert len(checks) <= 1
    paired = set.intersection(*(set(z) for z in r.values()))
    n = sum(map(len, r.values()))
    page = """<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Sharpa ｜正式集</title><style>
    body{font:16px/1.65 system-ui;color:#18354e;max-width:1200px;margin:4vw auto;padding:1em;background:#f4f6f9}h1{font-size:30px}h2{font-size:21px}table{width:100%;text-align:right;background:white;border-collapse:collapse;white-space:nowrap;font-size:14px}td,th{padding:.7em;border-bottom:1px solid #d7e1e8}th{background:#dfebf6}td:first-child,th:first-child{text-align:left}label{display:inline-block}div{overflow:auto}progress{width:100%;accent-color:#0d6483}</style>"""
    page += (
        "<h1>Sharpa Wave SE　｜　正式集 "
        + str(n)
        + ' / 1440</h1><progress max="1440" value="'
        + str(n)
        + '"></progress><p>'
        + datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        + " 上海时间 · 物理基线和控制预检独立统计。任务 × 难度 × 起点完全配对后再画图。未完成时不作横向排名。失败恢复需另审首次可恢复失败和后续重试，暂不计入图中。</p>"
    )
    page += (
        f"<p>待复核 {len(list(root.glob('*/T*/pending.json')))} 局，未计入成绩。</p>"
    )
    page += "<div><table>" + tr(
        ["工作框架", "已完成", "已通过", "现有成功率", "客户端请求数", "请求均值 ms"],
        "th",
    )
    for m, g in r.items():
        count = len(g)
        ok = sum(d["score"]["success"] for d in g.values())
        req = [v for d in g.values() for v in d["result"]["requests"]]
        page += tr(
            [
                m,
                f"{count}/180",
                ok if count else "—",
                f"{ok / count:.1%}" if count else "—",
                len(req),
                round(1000 * statistics.mean(req)) if req else "—",
            ]
        )
    page += "</table></div><p>沿用各项目推理方式，客户端请求粒度不同。只统计已落盘结果，百分比随进度变化。每项 3 档 × 5 起点。</p>"
    if len(paired) == 180:
        values = {
            m: [
                sum(g[k]["score"]["success"] for k in paired if (k[0] - 1) // 2 == i)
                * 100
                / 30
                for i in range(6)
            ]
            for m, g in r.items()
        }
        page += radial(values)
    else:
        page += f"<p>八系统已配对 {len(paired)} / 180 个起点，暂不绘制雷达图。</p>"
    page += "<div><table>" + tr(["任务", *MODELS], "th")
    for i, name in enumerate(names, 1):
        line = [name]
        for m, g in r.items():
            v = [d["score"]["success"] for k, d in g.items() if k[0] == i]
            line.append(f"{sum(v)}/{len(v)}" if v else "—")
        page += tr(line)
    page += "</table></div></html>"
    tmp = out.with_suffix(".writing")
    tmp.write_text(page)
    tmp.replace(out)


if __name__ == "__main__":
    p = Path(sys.argv[1])
    out = Path(sys.argv[2])
    while True:
        board(p, out)
        if not (Path("/proc") / sys.argv[3]).is_dir():
            break
        time.sleep(60)
