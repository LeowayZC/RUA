"""Check both complete RoboTwin rounds and add paired changes to the HTML reports."""

from collections import Counter
from pathlib import Path
import sys
from atomic_score import HZ
from queue270 import MODELS, TASKS, read
from report270 import summary

PREGRASP = {"Place", "Handover", "Strike"}


def pair_stats(rows):
    before = summary([a for a, b in rows])
    after = summary([b for a, b in rows])
    return dict(
        old=before["ok"],
        new=after["ok"],
        gain=sum(not a["success"] and b["success"] for a, b in rows),
        loss=sum(a["success"] and not b["success"] for a, b in rows),
        late=sum(b["first"] > 30 * HZ for a, b in rows),
        latency=after["latency"],
        turns=after["turns"],
    )


def verify(root, baseline):
    cases = read(root / "cases.json")
    assert (
        cases == read(baseline / "cases.json")
        and len(set(cases.values())) == len(cases) == 54
    )
    assert all(sum(key.startswith(s + "_") for key in cases) == 9 for s in TASKS)

    def load(directory):
        data = read(directory / "metrics.json")
        keyed = {(r["name"], r["key"]): r for r in data}
        assert len(data) == len(keyed) == 270
        return keyed

    old, new = load(baseline), load(root)
    changes = {}
    for name in MODELS:
        pairs = []
        for key, case in cases.items():
            a, b = old[name, key], new[name, key]
            assert a["case_id"] == b["case_id"] == case and a["text"] == b["text"]
            before = read(baseline / name / key / "result.json")
            result = read(root / name / key / "result.json")
            assert (
                before["start"] == result["start"]
                and before["attempt"] != result["attempt"]
            )
            for row, record in [(a, before), (b, result)]:
                assert record["model"] == MODELS[name]
                assert all(
                    record[k] == v for k, v in row.items() if k not in ("video", "name")
                )
                assert (
                    row["turns"] == len(row["ms"]) and 0 <= row["first"] <= row["steps"]
                )
                assert row["success"] == bool(row["first"])
            assert a["first"] <= 30 * HZ and b["end"] != "sim_limit"
            folder = root / name / key / result["attempt"]
            assert (
                folder / "demo.mp4" == root / b["video"]
                and (folder / "verified.json").is_file()
            )
            hold = folder / "native" / "hold.json"
            if name.startswith("f") and key.split("_")[0] in PREGRASP:
                changeset = read(hold)
                assert len(changeset) == 1
                arm, (reading, command) = next(iter(changeset.items()))
                assert (
                    arm in {"left", "right"} and 0.186 < reading < 0.97 and command == 0
                )
                assert changes.setdefault(key, changeset) == changeset
            else:
                assert not hold.exists()
            pairs.append((a, b))
        yield name, pairs
    assert len(changes) == 27


def add_panel(path, pairs):
    page = path.read_text()
    assert 'id="paired"' not in page
    # Remove the prior round's incident notes and time limit from the shared template.
    if "<p>SPAR RL 首次放杯" in page:
        start = page.index("<p>SPAR RL 首次放杯")
        end = page.index("<ul><li>抓瓶", start)
        page = (
            page[:start]
            + """<p>本轮完全取消仿真秒数截止，仍保留原生控制步数和推理轮数上限。按 250 Hz 判分，稳定窗口 0.5 秒。三类预抓起点仅为 Fast 恢复原有闭合目标，SPAR 原本已使用该指令。原始分数保留。所有有效尝试按原判分条件统计，动作解析失败计失败。</p>
"""
            + page[end:]
        )
        page = page.replace(
            "五模型原子技能评测", "五模型原子技能复评 · 无仿真时限"
        ).replace("RUA 64179ab", "RUA bf58fd6")
    records = ""
    for name in ("f27", "f9", "rl", "cos", "cpt"):
        d = pair_stats(pairs[name])
        records += f"<tr><td>{MODELS[name]}</td><td>{d['old']}/54</td><td>{d['new']}/54</td><td>{d['gain']}</td><td>{d['loss']}</td><td>{d['late']}</td><td>{(d['new'] - d['old']) * 100 / 54:+.2f}</td></tr>"
    panel = (
        """<section id="paired"><h2>与原 30 秒评测逐局对照</h2>
    <div class="scroll"><table><thead><tr><th>模型</th><th>原评测</th><th>本轮</th><th>失败转成功</th><th>成功转失败</th><th>本轮 30 秒后成功</th><th>变化（百分点）</th></tr></thead>
    <tbody>"""
        + records
        + """</tbody></table></div>
    <small>逐局重跑同一批初态，保留原有控制步数及推理轮数限制。仅在 Fast 的放杯、交接和敲击任务恢复预抓闭合指令。晚于 30 秒达标的局数来自本轮轨迹，和上轮相比策略轨迹也可能改变，不能直接算作取消时限的净收益。</small></section>"""
    )
    marker = '<section id="totals">'
    assert page.count(marker) == 1
    path.with_suffix(".part").write_text(page.replace(marker, panel + marker))
    path.with_suffix(".part").replace(path)


if __name__ == "__main__":
    base, dest = map(Path, sys.argv[1:3])
    paired = dict(verify(dest, base))
    for name, rows in paired.items():
        print(name, pair_stats(rows), dict(Counter(b["end"] for a, b in rows)))
    for path in sys.argv[3:]:
        add_panel(dest / path, paired)
