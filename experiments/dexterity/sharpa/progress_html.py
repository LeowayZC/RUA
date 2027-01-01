"""Read only finished episode records. Standalone HTML with a frozen timestamp."""

from pathlib import Path
import datetime as dt, json, html, sys, statistics as st

MODELS = [
    "fast-rua-9b-sft",
    "SPAR-9B-CoSFT",
    "SPAR-9B-RL-RoboDojo",
    "Ora-BF16",
    "Fast-RUA-27B-SFT",
    "Fast-RUA-27B-RL",
    "Fast-RUA-27B-Real",
    "RUA-R1",
]
TITLES = ["单关节", "单指屈曲", "五指顺序", "拇食对掌", "逐指接触", "归零"]


def records(root):
    rows = []
    for name in MODELS:
        for p in sorted((root / name).glob("D??-s?.json")):
            v = json.loads(p.read_text())
            i, s = v["task"], v["seed"]
            assert (
                i in range(1, 7)
                and s in range(3)
                and p.stem == f"D{i:02}-s{s}"
                and name == v["model"]
            )
            assert v["requests"] and not v.get("errors") and type(v["success"]) is bool
            rows.append(v)
    return rows


def counts(group):
    return f"{sum(r['success'] for r in group)}/{len(group)}" if group else "—"


def tr(cells, tag="td"):
    return (
        "<tr>"
        + "".join(f"<{tag}>{html.escape(str(x))}</{tag}>" for x in cells)
        + "</tr>"
    )


def write(root, out):
    r = records(root)
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    page = """<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Sharpa ｜基础控制</title><style>
    *{box-sizing:border-box}body{background:#f4f6f9;color:#112941;margin:4vw auto;max-width:1150px;padding:1em;font:16px/1.7 system-ui}header{background:#102d45;color:white;padding:24px;border-radius:15px}h1{font-size:30px;margin:8px 0}h2{font-size:21px;margin:30px 0 10px}strong{color:#0d7168}div{overflow:auto}table{width:100%;text-align:center;white-space:nowrap;border-collapse:collapse;font-size:14px;background:white}td,th{border-bottom:1px solid #d7e1e8;padding:11px 9px}th{background:#deebf1}td:first-child,th:first-child{text-align:left}small{color:#b5d8ea}summary{cursor:pointer}progress{accent-color:#28c4a4;width:100%}</style>"""
    page += f'<header><small>R1 / SHARPA WAVE SE　·　{now} 上海时间</small><h1>基础控制已完成 {len(r)} / 144 局</h1><progress value="{len(r)}" max="144"></progress>固定脚本 18/18　·　12 项任务固定脚本 180/180　·　正式测评独立计分</header>'
    page += (
        "<h2>六项基础控制</h2>每格为通过局数 / 已完成局数。每项 3 个初态，未完成的格子不补零。这里只统计模型及其原生框架，不含固定脚本和联调。<div><table>"
        + tr(["工作框架", "进度", *TITLES, "合计", "请求数"], "th")
    )
    for m in MODELS:
        g = [v for v in r if m == v["model"]]
        page += tr(
            [
                m.replace("fast-rua-9b-sft", "Fast-RUA-9B-SFT"),
                f"{len(g)}/18",
                *[counts([v for v in g if v["task"] == i]) for i in range(1, 7)],
                counts(g),
                sum(len(v["requests"]) for v in g),
            ]
        )
    page += "</table></div><p>右腕和左侧保持固定。200 Hz 读取实测关节与接触，末态须连续满足 3 秒。D01 要求食指 PIP 为 20°±3°，其余关节变化不超过 5°。D02 仅食指屈曲。D03 要求拇指到小指依次屈曲。D04 要求拇食指尖间距 ≤18 mm。D05 要求拇指依次接触其余四指并保持末次接触。D06 从预屈曲手形回到自然张开，各关节误差 ≤5°。</p>"
    ora = [v for v in r if v["model"] == "Ora-BF16"]
    ev = [e for v in ora for e in v["calls"]]
    page += "<h2>Ora 的两条控制通道</h2>指定关节格式探针通过 9/9。该探针与模型自主完成任务分开计数。"
    if ev:
        n = sum(e["mode"] == "B" for e in ev)
        page += f"<p><strong>自主输出有效的独立手指命令 {n}/{len(ev)} 段</strong>，其余 {len(ev) - n} 段仅使用原生夹爪标量控制整手。仅执行明确、完整、合法的关节指令。原生动作段仍为 5 × 20。</p>"
        page += f"<p>带执行动作的轮次，手指请求平均 {1000 * st.mean(e['chat_s'] for e in ev):.0f} ms，原生动作请求平均 {1000 * st.mean(e['act_s'] for e in ev):.0f} ms。末轮推理期间已满足判据时可提前结束。</p>"
    page += (
        "<h2>逐局记录</h2><p>延迟为实际客户端请求耗时，包括本地通信，未统一推理方式。Ora 的 act 可能包含内部多次生成。不同请求粒度不能直接作为同一速度排名。若接口异常中断，保留现场，未完成局不写入本表。</p><div><table>"
        + tr(
            ["系统", "控制测试", "起点", "结果", "请求数", "请求均值 ms", "停止原因"],
            "th",
        )
    )
    for v in r:
        page += tr(
            [
                v["model"],
                TITLES[v["task"] - 1],
                v["seed"],
                "通过" if v["success"] else "未通过",
                len(v["requests"]),
                round(st.mean(v["requests"]) * 1000),
                v["end"],
            ]
        )
    out = Path(out)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(page + "</table></div></html>")
    tmp.replace(out)


if __name__ == "__main__":
    write(Path(sys.argv[1]), Path(sys.argv[2]))
