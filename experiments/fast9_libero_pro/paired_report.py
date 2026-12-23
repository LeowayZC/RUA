"""Compare identical task/initial-state IDs. Outputs summaries, never raw logs."""
import argparse
import csv
import json
from pathlib import Path


def read(root):
    with (Path(root) / "episodes.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    games = {r["key"]: r for r in rows}
    if not games or len(games) != len(rows):
        raise ValueError("Missing or duplicated episode keys")
    return games


def summary(games, keys):
    def total(k):
        return sum(float(games[i][k]) for i in keys)
    n = len(keys)
    return dict(n=n, successes=int(total("success")), calls=int(total("turns")),
                request_s=total("model_s") / total("turns"),
                avg_task_s=total("total_s") / n,
                avg_model_s=total("model_s") / n,
                avg_tool_s=total("tool_s") / n,
                avg_feedback_s=total("feedback_overhead_s") / n,
                avg_action_s=total("action_s") / n,
                acceptance=total("accepted") / total("proposed") if total("proposed") else None)


def compare(left, right, partial=False):
    if not partial and (len(left) != 240 or left.keys() != right.keys()):
        raise ValueError("Expected 240 matched keys")
    same = sorted(left.keys() & right.keys())
    passed = [k for k in same if left[k]["success"] == right[k]["success"] == "1"]
    result = {}
    for group, keys in [("matched", same), ("both_successful", passed)]:
        if keys:
            result[group] = dict(baseline=summary(left, keys), dflash=summary(right, keys))
    return result


def report(plain, new, reference, expected_plain=240):
    if not 0 < expected_plain <= 240 or len(plain) != expected_plain or not plain.keys() <= new.keys():
        raise ValueError("Unexpected plain 9B coverage")
    return {"9b_plain": compare(plain, new, partial=expected_plain < 240),
            "27b_dflash2": compare(reference, new),
            "coverage": {"9b_plain": len(plain), "9b_plain_stopped": expected_plain < 240,
                         "dflash": len(new), "27b": len(reference)}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-plain", type=int, default=240)
    args = parser.parse_args()
    data = report(read("report9"), read("report"), read("report27"), args.expected_plain)
    Path("comparison.json").write_text(json.dumps(data, indent=2) + "\n")
    print(json.dumps(data, indent=2))
