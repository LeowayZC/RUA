"""Render a paired four-skill board from decoded and verified rows."""

from hashlib import sha256
from pathlib import Path
import sys
from report270 import generate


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
    return content


if __name__ == "__main__":
    generate(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else None, adapt)
