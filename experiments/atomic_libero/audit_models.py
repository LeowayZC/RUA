"""Audit paired simulator runs, returning metrics only from registered cases."""

import argparse
import hashlib
import json
import statistics
from collections import Counter
from pathlib import Path
from math import dist
from score import evaluate, Scorer, HZ, WINDOW

MODELS = {
    "ft27": "Fast-RUA-27B-SFT",
    "ft9": "Fast-RUA-9B-SFT",
    "rl": "SPAR-9B-RL-LIBERO-Fast",
    "cos": "SPAR-9B-CoSFT",
    "cpt": "SPAR-9B-CPT",
}
SKILLS = ("Pick", "Place", "Open", "Close")


def require(ok, label):
    if not ok:
        raise ValueError(label)


def percentile(values, q):
    s = sorted(values)
    i = (len(s) - 1) * q
    left = int(i)
    return s[left] + (i - left) * (s[min(left + 1, len(s) - 1)] - s[left])


def stats(items):
    ms = [x[1] for e in items for x in e["req"]]
    if not ms:
        return {}
    return dict(
        count=len(items),
        success=sum(e["success"] for e in items),
        requests=len(ms),
        mean=statistics.mean(ms),
        p50=percentile(ms, 0.50),
        p95=percentile(ms, 0.95),
        finishes=dict(Counter(e["reason"] for e in items)),
        videos=sum(bool(e["video"]) for e in items),
        tokens=statistics.mean(x[3] for e in items for x in e["req"]),
    )


def evidence(e):
    """Summarize independent physical signals without changing the registered score."""
    rows = e["rows"]
    if not rows:
        return "未执行控制动作"
    if e["skill"] == "Pick":
        sc = Scorer("Pick", e["initial"])
        closest = []
        top = 0
        for row in rows:
            sc.step(row)
            if sc.window:
                top = max(top, row["clearance"])
            if len(sc.window) == WINDOW:
                closest.append(max(dist(q["xyz"], row["xyz"]) for q in sc.window))
        if not top:
            return "未同时满足双指夹持、脱离支撑和抬升高度条件"
        suffix = (
            f"最稳窗口内最大位移 {min(closest) * 1000:.2f} mm"
            if closest
            else "有效夹持未满 10 步"
        )
        return f"有效夹持下最大抬升 {top * 1000:.1f} mm，{suffix}"
    if e["skill"] == "Place":
        grip = rows[0]["action"][-1]
        first = "张开" if grip < 0 else "闭合" if grip > 0 else "保持"
        return f"首步夹爪指令为{first}，接触篮底 {sum(x['floor'] for x in rows)} 步，结束时爪宽 {rows[-1]['width'] * 1000:.1f} mm"
    touch = "已触碰" if e["touched"] else "未触碰"
    other = "，另有非目标抽屉移动超限" if e["wrong_drawer"] else ""
    return f"{touch}目标，初始开度 {e['initial']['opening']:.1%}，最终开度 {rows[-1]['opening']:.1%}{other}"


def audit(root, partial=False, verify_digest=False):
    raw = (root / "manifest.json").read_bytes()
    reg = json.loads(raw)
    keys = [f"{r['skill']}_{r['variant']}_{r['index']}" for r in reg]
    require(
        len(reg) == len(set(keys)) == len(set(r["start_sha256"] for r in reg)) == 36,
        "manifest",
    )
    require(
        Counter(r["skill"] for r in reg) == Counter({s: 9 for s in SKILLS}),
        "class balance",
    )
    pairs = {}
    samples = []
    for m, name in MODELS.items():
        for k, r in zip(keys, reg):
            path = root / m / (k + ".json")
            if not path.exists() and partial:
                continue
            e = json.loads(path.read_text())
            require(
                (e["model"], e["case"], e["start"]) == (name, k, r["start_sha256"]),
                path,
            )
            require(
                all(
                    e[a] == r[a]
                    for a in ("scene", "variant", "index", "skill", "assets")
                ),
                path,
            )
            stamp = (e["start"], e["initial"], e["prehold"], e["instruction"])
            require(pairs.setdefault(k, stamp) == stamp, path)
            result = evaluate(e["skill"], e["initial"], e["rows"])
            require(all(e[a] == v for a, v in result.items()), path)
            require(
                e["steps"] <= 300
                and (
                    e["first_pass_step"] is None or e["first_pass_step"] == e["steps"]
                ),
                path,
            )
            require(
                e["calls"]
                and e["reason"]
                not in ("pending", "limit", "api_error", "server_error"),
                path,
            )
            req = []
            t = 0
            for c in e["calls"]:
                require(
                    c["model"] == name
                    and t <= c["t0"] < c["t1"]
                    and c["ms"] == (c["t1"] - c["t0"]) / 1e6,
                    path,
                )
                require((req[-1][0] if req else 0) <= c["step"] <= e["steps"], path)
                t = c["t1"]
                u = c["usage"]
                req.append(
                    [
                        c["step"],
                        c["ms"],
                        u["prompt_tokens"],
                        u["completion_tokens"],
                        c["choice"]["finish_reason"],
                        c["images"],
                    ]
                )
            require(req[0][0] == 0, path)
            video = path.with_suffix(".mp4")
            a = path.with_suffix(".audit")
            length = 0
            if a.is_file():
                info = json.loads(a.read_text())
                require(
                    video.stat().st_size > 0
                    and info["model"] == name
                    and info["case"] == k
                    and info["steps"] == e["steps"],
                    a,
                )
                length = info["frames"] / HZ
                require(
                    abs(length - e["steps"] / HZ - sum(x[1] for x in req) / 1000 - 1)
                    < 0.051,
                    a,
                )
                if verify_digest:
                    require(
                        hashlib.sha256(video.read_bytes()).hexdigest()
                        == info["sha256"],
                        video,
                    )
            elif not partial:
                raise ValueError(a)
            samples.append(
                dict(
                    m=m,
                    k=k,
                    skill=e["skill"],
                    variant=e["variant"],
                    index=e["index"],
                    instruction=e["instruction"],
                    success=e["success"],
                    reason=e["reason"],
                    steps=e["steps"],
                    video=length,
                    evidence=evidence(e),
                    req=req,
                    start=e["start"],
                )
            )
    table = {
        m: {
            s: stats(
                [e for e in samples if e["m"] == m and (s == "All" or e["skill"] == s)]
            )
            for s in (*SKILLS, "All")
        }
        for m in MODELS
    }
    return dict(
        models=MODELS,
        table=table,
        keys=keys,
        manifest=hashlib.sha256(raw).hexdigest(),
        samples=samples,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--partial", action="store_true")
    p.add_argument("--verify-digest", action="store_true")
    p.add_argument(
        "--html",
        type=Path,
        help="Write alongside model subdirectories for relative links",
    )
    p.add_argument("--out", type=Path)
    p.add_argument("root", type=Path, nargs="?", default=Path("."))
    args = p.parse_args()
    data = audit(args.root, args.partial, args.verify_digest)
    if args.html:
        template = Path(__file__).with_name("report.html.in").read_text()
        metrics = json.dumps(
            data, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        ).replace("<", "\\u003c")
        tmp = args.html.with_suffix(".tmp")
        tmp.write_text(template.replace("__METRICS__", metrics))
        tmp.replace(args.html)
    if args.out:
        tmp = args.out.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, separators=(",", ":"), allow_nan=False))
        tmp.replace(args.out)
    for m, record in data["table"].items():
        z = record["All"]
        if z:
            print(
                m,
                z["success"],
                z["count"],
                z["requests"],
                round(z["mean"], 1),
                z["videos"],
                z["finishes"],
            )
