"""Post-hoc direction check for shaking. Does not modify the registered verdict."""

import json
from pathlib import Path
import sys


def inspect(item):
    index = item["variant"]
    first = item["first"]
    before = item["initial"]["p"]
    travel = [0.0] * 3
    for r in item["rows"][: first or None]:
        for k in range(3):
            travel[k] += abs(r["p"][k] - before[k])
        before = r["p"]
    return dict(
        variant=index,
        pass_at=first,
        travel_m=[round(z, 3) for z in travel],
        axis_longest=travel[index] == max(travel),
    )


def review(root, grid):
    items = []
    manifest = json.loads((root / "cases.json").read_text())
    for key in manifest:
        if not key.startswith("Shake_"):
            continue
        ref = json.loads((grid / (key + ".json")).read_text())
        assert ref["case_id"] == manifest[key]
        items.append(dict(model="script", key=key, **inspect(ref)))
        for path in sorted(root.glob("*/" + key + "/result.json")):
            row = json.loads(path.read_text())
            data = json.loads((path.parent / row["attempt"] / "trace.json").read_text())
            assert data["case_id"] == row["case_id"] == manifest[key]
            assert data["first"] == row["first"]
            items.append(dict(model=row["model"], key=key, **inspect(data)))
    if len(items) != 54 or len({(x["model"], x["key"]) for x in items}) != 54:
        raise ValueError("incomplete shake data")
    return items


if __name__ == "__main__":
    print(json.dumps(review(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
