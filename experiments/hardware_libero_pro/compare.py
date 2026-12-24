"""Compare the same policy on two machines, paired by LIBERO-PRO initial state."""
import argparse
import csv
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean

MANIFEST = Path(__file__).resolve().parents[1] / "async_libero_pro" / "manifest.csv"
MODELS = ("fast27", "fast9", "async")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def save(path, rows):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def manifest():
    keys = [f"{r['suite']}_t{r['task']}_tr{r['trial']}" for r in read(MANIFEST)]
    check(len(keys) == len(set(keys)) == 240, "unexpected manifest")
    return keys


def load(folder, model, keys, partial=False):
    async_turns = defaultdict(dict)
    if model == "async":
        for t in read(folder / "async_turns.csv"):
            k, i = t["key"], int(t["turn"])
            check(i not in async_turns[k], f"duplicate turn {k}/{i}")
            async_turns[k][i] = (float(t["inference_ms"]),
                                 float(t["update_wall_ms"]) + float(t["forecast_wall_ms"] or 0))
    episodes = {}
    for r in read(folder / (model + ".csv")):
        k = r["key"]
        n, success = int(r["turns"]), int(r["success"])
        check(n > 0 and success in (0, 1), k)
        if model == "async":
            turns = async_turns[k]
            check(r["same_images"] == "1" and set(turns) == set(range(1, n+1)), k)
            engine, external = (sum(values) for values in zip(*turns.values()))
            check(math.isclose(engine / n, float(r["avg_inference_ms"]), abs_tol=1e-5), k)
            total = float(r["episode_s"])
            check(math.isclose(total, float(r["wait_s"]) + float(r["execution_s"]), abs_tol=1e-5), k)
        else:
            check(k.startswith("fast-") and int(r["proposed"]) > 0, k)
            k = k.removeprefix("fast-").replace("-s", "_tr")
            engine = float(r["engine_s"]) * 1000
            external = float(r["model_s"]) * 1000
            total = float(r["total_s"])
            calculated = sum(float(r[f]) for f in
                             ("model_s", "tool_s", "feedback_overhead_s", "action_s"))
            check(math.isclose(total, calculated, abs_tol=1e-5), k)
        check(k in keys and k not in episodes, f"unexpected or duplicate key {k}")
        check(all(math.isfinite(x) and x > 0 for x in (total, engine, external)), k)
        episodes[k] = dict(success=success, turns=n, engine_ms=engine, call_ms=external, total_s=total)
    if model == "async":
        check(set(async_turns) == set(episodes), "inconsistent AsyncRUA turns")
    check(episodes and (partial or set(episodes) == set(keys)), f"{model} has {len(episodes)} episodes")
    return episodes


def metrics(episodes, keys):
    rows = [episodes[k] for k in keys]
    n = sum(x["turns"] for x in rows)
    wins = sum(x["success"] for x in rows)
    return dict(n=len(rows), wins=wins, pct=100*wins/len(rows), turns=n,
                engine_ms_per_turn=sum(x["engine_ms"] for x in rows)/n,
                call_ms_per_turn=sum(x["call_ms"] for x in rows)/n,
                e2e_s=mean(x["total_s"] for x in rows))


def cross_host_images(path, keys):
    rows = list(read(path))
    check(len(rows) == len(keys) and {r["key"] for r in rows} == set(keys), "image audit keys")
    check(all(r[v] in ("0", "1") for r in rows for v in ("agentview", "wrist")), "image flags")
    return {r["key"]: int(r["agentview"] == r["wrist"] == "1") for r in rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pro", type=Path)
    parser.add_argument("l20", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--partial", action="store_true")
    args = parser.parse_args()
    keys = manifest()
    detail, summary = [], []
    for m in MODELS:
        pro = load(args.pro, m, keys)
        if args.partial and not (args.l20/(m+".csv")).exists():
            continue
        target = load(args.l20, m, keys, partial=args.partial)
        matched = [k for k in keys if k in target]
        both = [k for k in matched if pro[k]["success"] and target[k]["success"]]
        groups = [("paired", matched), ("both_success", both)]
        images = {}
        if m == "async" and (args.l20 / "image_audit.csv").exists():
            images = cross_host_images(args.l20 / "image_audit.csv", keys)
            groups.append(("same_images", [k for k in matched if images[k]]))
        for k in matched:
            pair = dict(model=m, key=k, same_images=images.get(k, ""))
            for platform, rows in (("pro", pro), ("l20", target)):
                pair.update({platform+"_"+col: v for col, v in rows[k].items()})
            detail.append(pair)
        for group, scope in groups:
            if not scope:
                continue
            a, b = metrics(pro, scope), metrics(target, scope)
            row = dict(model=m, group=group, n=len(scope), partial=args.partial,
                       pro_only=sum(pro[k]["success"] > target[k]["success"] for k in scope),
                       l20_only=sum(pro[k]["success"] < target[k]["success"] for k in scope))
            for field in ("wins", "pct", "turns", "engine_ms_per_turn", "call_ms_per_turn", "e2e_s"):
                row["pro_"+field], row["l20_"+field] = a[field], b[field]
            row["delta_pp"] = b["pct"] - a["pct"]
            for field in ("engine_ms_per_turn", "call_ms_per_turn", "e2e_s"):
                row[field+"_change_pct"] = 100*(b[field]/a[field]-1)
            print(m, group, len(scope), a, b)
            summary.append(row)
    check(summary, "no comparable rows")
    args.out.mkdir(parents=True, exist_ok=True)
    save(args.out / "paired.csv", detail)
    save(args.out / "summary.csv", summary)


if __name__ == "__main__":
    main()
