"""Build an offline comparison from two complete sets of verified replays."""

import json
import sys
from pathlib import Path

SYSTEMS = {"fast-rua-9b-sft": "Fast-RUA-9B-SFT", "Ora-BF16": "Ora-BF16"}
TASKS = [
    ("单关节定角", "距目标最近误差", "°"),
    ("食指独立屈曲", "最大屈曲增量", "°"),
    ("五指依次屈曲", "越过门槛的手指数", " 指"),
    ("拇指与食指对指", "最近指腹间距", " mm"),
    ("依次触指", "触达手指数", " 指"),
    ("整手复位", "最接近时的最大角误差", "°"),
]


def load(base):
    result = {}
    for version in ("old", "new"):
        for file in sorted((base / version).glob("*.json")):
            row = json.loads(file.read_text())
            key = (version, row["model"], row["task"], row["seed"])
            if key in result or type(row["success"]) is not bool:
                raise ValueError("duplicate or unscored episode")
            result[key] = row
    if len(result) != 72:
        raise ValueError("expected 36 original and 36 retest episodes")
    for i in range(1, 7):
        for s in range(3):
            hashes = {result[v, m, i, s]["start"] for v in ("old", "new") for m in SYSTEMS}
            if len(hashes) != 1:
                raise ValueError("unpaired starting states")
    return result


def table(columns, rows):
    return (
        '<div class="scroll"><table><thead><tr>'
        + "".join(f"<th>{column}</th>" for column in columns)
        + "</tr></thead><tbody>"
        + "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
        + "</tbody></table></div>"
    )


def pair(a, b):
    return f"{a} → <strong>{b}</strong>"


def badge(row):
    if row["success"]:
        return '<span class="pass">通过</span>'
    return '<span class="miss">未过</span>'


def summarize(records, model):
    old, new = [[records[v, model, t, s] for t in range(1, 7) for s in range(3)]
                for v in ("old", "new")]
    wins = sum(not a["success"] and b["success"] for a, b in zip(old, new))
    losses = sum(a["success"] and not b["success"] for a, b in zip(old, new))
    stats = []
    for group in (old, new):
        data = {k: sum(r[k] for r in group) for k in group[0]
                if k not in ("model", "start", "end")}
        data["ms"] = data["infer"] * 1000 / data["requests"]
        stats.append(data)
    return stats, wins, losses


def report(records):
    body = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sharpa · 六项基础控制复测</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#172d38;background:#f5f7f6;font:16px/1.7 system-ui,'PingFang SC',sans-serif}
main{max-width:1160px;margin:auto;padding:3vw 4vw 60px}header{padding:28px 32px;background:#092f3b;color:white;border-radius:18px}
header small{color:#82dcc7;letter-spacing:.08em}h1{font-size:clamp(24px,3vw,38px);margin:.3em 0}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:16px;margin:16px 0}
article{background:white;border:1px solid #dee6e6;border-radius:15px;padding:20px}
article strong{font-size:30px;color:#006457}h2{font-size:22px;margin-top:34px}h3{font-size:18px}
.scroll{overflow:auto}table{width:100%;border-collapse:collapse;background:white;font-size:15px}
th,td{text-align:left;border-bottom:1px solid #dce6e7;white-space:nowrap;padding:11px 14px}
th{background:#dceae9}tr:hover td{background:#edf6f4}small,footer{color:#536672}
.pass,.miss{font-weight:600}.pass{color:#00644e}.miss{color:#9c4a20}
aside{border-left:4px solid #228d7e;background:#e6f2f0;padding:14px 20px}
@media print{main{padding:0}body{background:white}tr,article{break-inside:avoid}table{font-size:11px}
th,td{padding:7px 5px}.scroll{overflow:visible}h2,h3{break-after:avoid}}
</style><main><header><small>SHARPA WAVE SE　/　R1　·　2027.01.01　·　正式评测暂停</small>
<h1>六项基础控制复测</h1>原配置与 P0 适配修复对比。每套系统各 18 个相同起点，分别使用原生推理配置。</header><section>"""
    runtime = []
    checks = []
    for m, label in SYSTEMS.items():
        (a, b), wins, losses = summarize(records, m)
        x, y = a["success"], b["success"]
        body += (
            f'<article><b>{label}</b><br>{pair(f"{x}/18", f"{y}/18")}<br>'
            f'{x/18:.2%} → {y/18:.2%}　变化 {(y-x)*100/18:+.2f} 个百分点'
            f'<br><small>新增通过 {wins} 局　原过现失 {losses} 局　不变 {18-wins-losses} 局</small></article>'
        )
        runtime.append([label, pair(a["requests"], b["requests"]),
                        pair(round(a["ms"]), round(b["ms"])),
                        pair(round(a["infer"]/18, 2), round(b["infer"]/18, 2))])
        metrics = (
            [("执行单元", "cells"), ("报错单元", "errors"), ("锁臂报错单元", "locked"),
             ("goto / home 调用", "arm_calls"), ("独立手部运动调用", "finger_moves"), ("整手开合调用", "grip_calls")]
            if m.startswith("fast") else
            [("执行块", "blocks"), ("接受新关节指令的块", "fresh"), ("原生开合控制块", "native")]
        )
        for key, field in metrics:
            checks.append([label, key, a[field], b[field]])
        if m == "Ora-BF16":
            checks.append([label, "拒绝后保留手部控制的块", "旧版无此机制", b["retained"]])
            checks.append([label, "被拒绝的输出所对应的执行块", "旧版未分原因", b["rejected"]])
    body += "</section><h2>01　哪些动作发生了变化</h2>"
    scores = []
    for i, (title, _, _) in enumerate(TASKS, 1):
        row = [f"D{i:02}　{title}"]
        for m in SYSTEMS:
            groups = [[records[v, m, i, s]["success"] for s in range(3)] for v in ("old", "new")]
            row.append(pair(*(f"{sum(g)}/3" for g in groups)))
            row.append("　".join(f"s{s}" for s, ok in enumerate(groups[1]) if ok) or "—")
        scores.append(row)
    body += table(["任务", "9B　前 → 后", "复测通过", "Ora　前 → 后", "复测通过"], scores)
    body += """<p>每项三个起点。固定手腕与机械臂，继续采用原判分器和连续保持 3 秒的要求。未修改角度容差、重试、执行上限和先后顺序规则。小样本适合排查功能问题，不能据此估计真实泛化率。</p>
<h2>02　适配器和动作执行</h2>
<p><b>Fast-RUA</b> 为固定手腕场景单独加载硬件说明。保留原生 Episode、持久 Python、视觉工具、动作调用和腕臂锁定，增加状态中的关节与接触读数以及参数错误反馈。</p>
<p><b>Ora</b> 保留三相机、原生 chat 和 act 连续流。支持绝对角度与相对初态的增量。原生开合是初始模式。接管手指后，拒绝的输出保留原目标，只有明确要求才切回整手开合。合法指令不代表完成了正确动作。</p>"""
    body += table(["系统", "执行统计", "原始", "复测"], checks)
    body += "<h3>通过局实际使用了哪些控制方式</h3>"
    paths = []
    for m, label in SYSTEMS.items():
        for v, ver in (("old", "原始"), ("new", "复测")):
            direct, coupled, neither = [], [], []
            for i in range(1, 7):
                for s in range(3):
                    r = records[v, m, i, s]
                    if not r["success"]:
                        continue
                    if r.get("finger_moves", 0) or r.get("fresh", 0):
                        group = direct
                    elif r.get("grip_calls", 0) or r.get("native", 0):
                        group = coupled
                    else:
                        group = neither
                    group.append(f"D{i:02} s{s}")
            paths.append([label + " · " + ver] + ["、".join(g) or "—" for g in (direct, coupled, neither)])
    body += table(["系统", "含独立关节命令", "仅有整手开合", "其他"], paths)
    body += "<p>按通过局的实际动作路径分组。含独立关节命令的局可能也用过整手开合。该分组仅说明动作路径，不做因果归因。</p>"
    body += "<h2>03　原生请求与耗时</h2>"
    body += table(["系统", "请求次数", "平均单次请求（ms）", "平均每局累计请求（s）"], runtime)
    task_latency = []
    for i, (title, _, _) in enumerate(TASKS, 1):
        row = [f"D{i:02}　{title}"]
        for m in SYSTEMS:
            times = []
            for version in ("old", "new"):
                group = [records[version, m, i, s] for s in range(3)]
                times.append(round(sum(r["infer"] for r in group) * 1000 / sum(r["requests"] for r in group)))
            row.append(pair(*times))
        task_latency.append(row)
    body += table(["任务", "9B 单次请求（ms）", "Ora 单次请求（ms）"], task_latency)
    body += """<p>Fast 采用单卡 vLLM + DFlash，最多 40 轮。Ora 采用单卡 SGLang + DFlash2，最多 45 个动作块。Ora 的 chat 和 act 分别计一次请求。按请求总时长除以请求总数计算平均值，未统一推理频率。请求耗时不含仿真渲染，不能替代整局耗时。</p>
<h2>04　36 对逐局复核</h2>
<aside>复建后核对相同任务和 seed 的初态位置、速度与控制目标。72 条记录按动作与请求时间回放，逐条核对末态 22 个关节角和判分。下表诊断读数只描述单个指标的最佳值，完整判定还涉及隔离、顺序和连续保持。</aside>"""
    for m, label in SYSTEMS.items():
        rows = []
        for i, (title, metric, unit) in enumerate(TASKS, 1):
            for s in range(3):
                a, b = (records[v, m, i, s] for v in ("old", "new"))
                values = pair(*(f'{r["metric"]:.3f}{unit}' for r in (a, b)))
                rows.append([f"D{i:02} · s{s}", pair(badge(a), badge(b)), metric,
                             values, pair(a["requests"], b["requests"])])
        body += f"<h3>{label}</h3>" + table(["起点", "前 → 后", "诊断读数", "前 → 后", "请求次数"], rows)
    return body + "<footer>独立复测，不覆盖初版数据。仅含仿真基础测试，无正式任务成绩。</footer></main></html>"


if __name__ == "__main__":
    Path(sys.argv[2]).write_text(report(load(Path(sys.argv[1]))), encoding="utf-8")
