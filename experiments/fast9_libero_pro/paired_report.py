"""Compare identical task/initial-state IDs. Outputs summaries, never raw logs."""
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


if __name__ == "__main__":
    new = read("report")
    data = {name: compare(read(folder), new)
            for name, folder in [("9b_plain", "report9"), ("27b_dflash2", "report27")]}
    Path("comparison.json").write_text(json.dumps(data, indent=2) + "\n")
    print(json.dumps(data, indent=2))
