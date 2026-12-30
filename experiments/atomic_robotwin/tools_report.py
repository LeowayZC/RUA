"""Paired five-task report. No changes to the recorded score."""

from hashlib import sha256
from pathlib import Path
import sys
from report270 import generate
from tools_score import PROFILES
from tools_stages import STAGES, summarize
from unlimited270 import remove_deadline


def adapt(content, data, root):
    assert list(PROFILES) == data["skills"]
    data["labels"] = ["倾倒", "扫码", "接取灌装", "舀取", "浸入（几何）"]
    checksum = sha256((root / "cases.json").read_bytes()).hexdigest()
    content = content.replace("五模型原子技能评测", "五模型工具使用评测")
    marker = '<section id="review">'
    assert marker in content
    content = content.replace(
        marker,
        '<section><h2>成功局快速定位</h2><p>选择一局查看同初态的五路结果和请求耗时。</p><div id="hits" class="tabs" style="justify-content:flex-start"></div></section>'
        + marker,
    )
    content = content.replace(
        "</script></html>",
        """
for (const r of rows.filter(row=>row.success)){
 const [s,v,seed]=r.key.split('_'),i=models.indexOf(r.name);
 btn('hits',labels[i]+' · '+cn[skills.indexOf(s)]+' V'+v+' · '+seed,()=>{
   get('skill').value=s;choice=i;choose();get('key').value=r.key;show();get('review').scrollIntoView();
 });
}
if(!get('hits').childElementCount)txt('hits','目前尚无通过的用例');
</script></html>""",
    )
    sections = {
        33: "<p>先按脚本可解性筛选初态，5 类 × 3 个变体 × 3 个种子 × 5 个模型。预抓后开始判分。所有模型均在同一份控制回放清单上运行，逐局重算判分、比对初态和解码录像。未完成时各模型样本不同。</p>",
        37: "<p>自建工具场景，250 Hz 判分，无额外仿真秒数上限。五类均从单臂预抓开始，使用已验证的 Fast 夹持指令初始化。倾倒、接取与舀取测量离散颗粒。浸入只测几何关系，未模拟液体阻力与润湿。</p>",
        38: "<ul><li>倾倒 · 持杯倾转，5 颗球中至少 4 颗穿过目标口并留存，限制外洒。</li><li>扫码 · 随动相机在有效范围内解码正确 ID，持续对准至少 0.3 秒。</li><li>接取灌装 · 杯子移到喷口下触发固定剂量出料，接住全部颗粒。</li><li>舀取 · 贴近桌面装料，抬离至少 30 mm 且保留至少 2 颗球。</li><li>浸入 · 黄色端点在杯口内达到指定深度。除扫码外，均要求达标且稳定 0.5 秒。</li></ul>",
        39: f"<code>Fast-RUA 5fcb7f3 · SPAR 2a12a9b · cases SHA-256 {checksum}</code></details></section></main>",
    }
    for i, replacement in sections.items():
        start = content.index(f"<!-- base {i} -->")
        end = content.index("<!-- end base -->", start) + len("<!-- end base -->")
        content = content[:start] + replacement + content[end:]
    if len(data["rows"]) == len(PROFILES) * 9 * 5:
        counts = summarize(root)
        labels = dict(
            f27="Fast 27B SFT",
            f9="Fast 9B SFT",
            rl="SPAR RL-Fast",
            cos="SPAR CoSFT",
            cpt="SPAR CPT",
        )
        table = '<section id="stages"><h2>完成到哪一步</h2><p>每格按顺序列出到达第一步、第二步和正式通过的局数，每组 9 局。前两步为事后诊断，单个物理步即可计入，要求仍保持夹持。正式通过还需满足判分条件与稳定时间。</p><div class="scroll"><table><tr><th>技能和前两步</th>'
        table += "".join(f"<th>{name}</th>" for name in labels.values()) + "</tr>"
        for skill, cn in zip(PROFILES, data["labels"]):
            table += f"<tr><td>{cn}<small>{' → '.join(STAGES[skill])}</small></td>"
            for key in labels:
                n, a, b, passed, *_ = counts[skill][key]
                assert n == 9 and passed == data["summary"][key][skill]["ok"]
                table += f"<td>{a} → {b} → <b>{passed}</b></td>"
            table += "</tr>"
        table += '</table></div><h3>失败局中的夹持与动作进度</h3><p>先按是否出现连续 6 个物理步缺少双指接触分组，再按上表第一步分组。三列互斥。接触中断可能是主动松爪或物体滑脱，也可能发生在其他错误之后。</p><div class="scroll"><table><tr><th>模型</th><th>夹持中断</th><th>未中断，未达第一步</th><th>未中断，已达第一步</th><th>失败总计</th></tr>'
        for key, name in labels.items():
            totals = [sum(col) for col in zip(*(counts[s][key] for s in PROFILES))]
            n, _, _, passed, lost, early, late = totals
            assert lost + early + late == n - passed
            table += f"<tr><td>{name}</td><td>{lost}</td><td>{early}</td><td>{late}</td><td>{n - passed}</td></tr>"
        table += "</table></div></section>"
        marker = "<section><h2>实验口径</h2>"
        assert marker in content
        content = content.replace(marker, table + marker)
    return content


if __name__ == "__main__":
    remove_deadline()
    generate(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else None, adapt)
