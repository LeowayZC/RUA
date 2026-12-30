"""Render a paired four-skill board from decoded and verified rows."""

from hashlib import sha256
from pathlib import Path
import sys
import json
from html import escape
from report270 import generate


def notes(data, root):
    if len(data["rows"]) != 180:
        return ""
    path = root / "direction.json"
    if not path.exists():
        return ""
    audit = json.loads(path.read_text())
    eligible = [r for r in audit if r["pass_at"]]
    disputed = [r for r in eligible if not r["axis_longest"]]
    assert len(audit) == 54
    assert sum(x["model"] == "script" and x["axis_longest"] for x in eligible) == 9
    rows = []
    for name, model in data["models"].items():
        x = [r for r in data["rows"] if r["name"] == name]
        shaken = [r for r in eligible if r["model"] == model]
        assert sum(r["success"] and r["key"].startswith("Shake_") for r in x) == len(
            shaken
        )
        extra = sum(r["axis_longest"] for r in shaken)
        adjusted = sum(r["success"] for r in x) - len(shaken) + extra
        rows.append(
            f"<tr><td>{escape(model)}</td><td>{len(shaken)}/9</td><td>{extra}/9</td><td>{adjusted}/36</td></tr>"
        )
    lines = "".join(
        f"<li>{escape(r['model'])} · {escape(r['key'])} · 目标 {'XYZ'[r['variant']]} 轴，X、Y、Z 累计行程分别为 {', '.join(str(x) for x in r['travel_m'])} 米。</li>"
        for r in disputed
    )
    failures = "".join(
        f"<li>{escape(data['models'][r['name']])} · {escape(r['key'])} 动作格式无效，计失败，保留已返回请求的耗时。</li>"
        for r in data["rows"]
        if r["end"] == "invalid_action"
    )
    return f"""<section><h2>摇晃方向复核</h2>
    <p>原规则检查指定轴上的四个交替行程。额外统计从计分开始到首次通过，每个物理步三轴位移绝对值各自的总和。9 个固定脚本的指定轴行程均最长。下表仅展示附加这一条件对结果的影响，上方主表仍按原规则计分。</p>
    <div class="scroll"><table><thead><tr><th>模型</th><th>原摇晃通过数</th><th>其中指定轴最长</th><th>附加条件后总计</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
    <h3>需要留意的用例</h3><ul>{lines}{failures}</ul></section>"""


def adapt(content, data, root):
    from easy_score import PROFILES

    assert list(PROFILES) == data["skills"]
    data["labels"] = ["推移", "拉移", "定向旋转", "摇晃"]
    checksum = sha256((root / "cases.json").read_bytes()).hexdigest()
    sections = {
        33: "<p>固定脚本筛选可解初态。四类各 3 种目标，每种 3 个种子，五模型共 180 局。每局校验指令和初态，重算轨迹并逐帧解码录像。未完成时各模型样本不同，请按同一用例比较。</p>",
        37: "<p>250 Hz 独立判分，无外加仿真秒数上限。推移从空爪开始，拉移从桌上预夹开始，旋转和摇晃从已举起开始。预抓场景恢复 Fast 初始夹持目标。使用自定义红色方块和无碰撞目标区，摇晃使用原场景瓶子。</p>",
        38: "<ul><li>推移和拉移沿目标方向至少 60 mm，接触有效行程至少 50 mm，垂直偏离不超过 6 mm。距目标不超过 20 mm 且有桌面支撑，稳定 0.5 秒。推移禁止对夹，拉移要求对夹牵引。</li><li>定向旋转按有符号偏航角计算，误差不超过 10°，全程中心偏移不超过 30 mm，保持 0.5 秒。</li><li>摇晃要求指定轴四个交替行程，每程至少 60 mm，不掉落。三个方向分别为左右、前后、上下。</li></ul>",
        39: f"<code>Fast-RUA 5fcb7f3 · SPAR 2a12a9b · cases SHA-256 {checksum}</code></details></section></main>",
    }
    for i, replacement in sections.items():
        start = content.index(f"<!-- base {i} -->")
        end = content.index("<!-- end base -->", start) + len("<!-- end base -->")
        content = content[:start] + replacement + content[end:]
    return content.replace(
        "<section><h2>实验口径</h2>", notes(data, root) + "<section><h2>实验口径</h2>"
    )


if __name__ == "__main__":
    generate(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else None, adapt)
