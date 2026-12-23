"""Reconstruct Fast-RUA control time from immutable LIBERO logs. No policy imports."""
import argparse
import csv
import json
from pathlib import Path


def lines(path):
    with path.open() as f:
        return [json.loads(line) for line in f if line.strip()]


def require(ok, label):
    if not ok:
        raise ValueError(label)


def episode(root, key):
    rec = json.loads((root / "records" / (key + ".json")).read_text())
    require(rec["key"] == key and not rec["infra"] and rec["trace_ok"], key)
    folder = root / rec["episode"]
    events = lines(folder / "events.jsonl")
    cells = lines(folder / "cells.jsonl") if (folder / "cells.jsonl").exists() else []
    calls = lines(root / "times" / (key + ".jsonl"))
    start, = [e["t"] for e in events if e["kind"] == "start"]
    # robot_call_timing is nested inside tool_call_timing and has a different clock.
    turns = []
    for e in events:
        if e["kind"] == "request":
            require(e["status"] == 200, key + " request error")
            turns.append([e])
        elif e["kind"] in ("reply", "tool_call_timing"):
            require(e["turn"] == len(turns), key + " event order")
            turns[-1].append(e)
    require(len(turns) == len(calls) == len(rec["requests"]) > 0, key + " requests")
    rows = []
    step = 0
    for i, (ev, call) in enumerate(zip(turns, calls), 1):
        require(call["key"] == key and call["turn"] == i and call["count"] == 1,
                key + " timing counter")
        actions = [x for x in ev if x["kind"] == "tool_call_timing"]
        before = step
        for cell in cells:
            if cell["turn"] == i:
                require(step == cell["step_before"], key + " step gap")
                step = cell["step_after"]
        stop = ev[-1]["t"]
        physical = sum(x["physics_s"] for x in actions)
        observation = sum(x["observation_s"] for x in actions)
        tool = sum(x["s"] for x in actions) - physical - observation
        model = call["backend_http_s"]
        # The remainder includes feedback processing, serialization and proxy overhead.
        feedback = stop - start - model - sum(x["s"] for x in actions)
        motion = (step - before) / 20
        require(min(model, tool, motion, feedback) >= -0.0011, key + " timing overlap")
        rows.append(dict(key=key, turn=i, success=int(rec["success"]), before=before,
                         after=step, model_s=model, tool_s=tool, feedback_overhead_s=feedback,
                         action_s=motion, total_s=model + tool + feedback + motion,
                         excluded_physics_s=physical, excluded_observation_s=observation,
                         engine_s=call["server_s"], ttft_s=call["ttft_s"], decode_s=call["decode_s"],
                         proposed=int(call["proposed"]), accepted=int(call["accepted"]),
                         output_tokens=call["output_tokens"]))
        start = stop
    require(step == rec["steps"] and abs(step / 20 - rec["sim_s"]) < 0.0001, key + " steps")
    return rows


def save(path, rows):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()})
    tmp.replace(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--dflash", action="store_true")
    args = ap.parse_args()
    with (args.root / "manifest.csv").open(encoding="utf-8-sig") as f:
        keys = [x["key"] for x in csv.DictReader(f)]
    require(len(set(keys)) == len(keys) == 240, "expected 240 distinct IDs")
    turns, games = [], []
    for key in keys:
        if not (args.root / "records" / (key + ".json")).exists():
            require(not args.final, key + " missing")
            continue
        rows = episode(args.root, key)
        totals = {k: sum(r[k] for r in rows) for k in rows[0]
                  if k.endswith("_s") or k in ("proposed", "accepted", "output_tokens")}
        require(0 <= totals["accepted"] <= totals["proposed"], key + " draft counts")
        require(not args.dflash or totals["proposed"] > 0, key + " no drafts")
        turns.extend(rows)
        games.append(dict(key=key, success=rows[0]["success"], turns=len(rows),
                          steps=rows[-1]["after"], **totals))
    require(games, "no completed episodes")
    args.out.mkdir(parents=True, exist_ok=True)
    save(args.out / "turns.csv", turns)
    save(args.out / "episodes.csv", games)
    print(len(games), "episodes,", sum(g["success"] for g in games), "successes,",
          len(turns), "turns,", round(sum(r["model_s"] for r in turns) / len(turns), 4),
          "s/request,", round(sum(g["total_s"] for g in games) / len(games), 4), "s/episode")


if __name__ == "__main__":
    main()
