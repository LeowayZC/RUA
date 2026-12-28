"""Audit all cases, idle controls, replay, counterfactual traces and optional videos."""

import argparse
import json
from collections import Counter
from pathlib import Path

from run import tasks
from score import HZ, evaluate


def check(ok, label):
    if not ok:
        raise ValueError(label)


def verify_video(path, n):
    import imageio.v2 as imageio

    with imageio.get_reader(str(path), format="ffmpeg") as frames:
        check(frames.get_meta_data()["fps"] == HZ, path)
        count = 0
        for frame in frames:
            check(frame.shape == (800, 1280, 3), path)
            count += 1
        check(count == n + 1, path)


def verify(scripted, idle, replayed, videos):
    def read(path):
        return json.loads(path.read_text())

    totals = Counter()
    starts = set()
    summaries = {folder: [] for folder in (scripted, idle, replayed)}
    for skill, i, idx, scene in tasks():
        case = f"{skill}_{i}_{idx}"
        items = []
        for folder in (scripted, idle, replayed):
            data = read(folder / (case + ".json"))
            items.append(data)
            report = data["result"]
            summaries[folder].append(report)
            check(
                (report["skill"], report["scene"], report["variant"], report["index"])
                == (skill, scene, i, idx),
                case,
            )
            check(report["noop"] == (folder == idle), case)
            res = evaluate(skill, data["initial"], data["rows"])
            check(all(report[k] == v for k, v in res.items()), case)
            check(res["success"] == (folder != idle), case)
            check(0 < res["steps"] <= 15 * HZ, case)
        ref, neg, again = items
        check(ref == again, case + " replay")
        key = ref["result"]["start_sha256"]
        check(
            key not in starts and key == neg["result"]["start_sha256"],
            case + " initial state",
        )
        starts.add(key)
        check(
            neg["initial"] == ref["initial"] and neg["setup"] == ref["setup"],
            case + " setup",
        )
        if skill == "Place":
            pick = read(scripted / f"Pick_{i}_{idx}.json")
            check(pick["rows"] == ref["setup"], case + " prehold")
        else:
            check(not ref["setup"], case)
        remove = {
            "Pick": {"held": False},
            "Place": {"floor": False},
            "Open": {"contact": False},
            "Close": {"contact": False},
        }[skill]
        altered = [s | remove for s in ref["rows"]]
        check(
            not evaluate(skill, ref["initial"], altered)["success"],
            case + " missing evidence",
        )
        if videos and idx == 20 and i in (0, 3, 6):
            verify_video(replayed / (case + ".mp4"), len(ref["rows"]))
            totals["videos"] += 1
        totals["steps"] += len(ref["rows"])
        totals[skill] += 1
    for path, reports in summaries.items():
        check(reports == read(path / "summary.json"), path)
    check(len(starts) == 36, "incomplete registry")
    print(
        f"Verified {len(starts)} scripted, idle, replay and altered cases each.",
        dict(totals),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("scripted", "idle", "replayed"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--videos", action="store_true")
    args = parser.parse_args()
    verify(args.scripted, args.idle, args.replayed, args.videos)
