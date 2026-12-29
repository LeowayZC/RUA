"""Check actual no-action stability, reset pairing and score evidence."""

import gc
import json
import os
from pathlib import Path
from atomic_score import Judge, WINDOW, LIMIT


def verify(label, folder):
    from link import Episode

    neg = {
        "Pick": {"hold": False},
        "Place": {"supported": False},
        "Open": {"contact": False},
        "Press": {"contact": False},
        "Handover": {"other": False},
        "Strike": {"impact": 0.0},
    }
    root = Path(folder)
    os.environ["RT_PRESETS"] = str(root)
    item = json.loads((root / (label + ".json")).read_text())
    skill = item["skill"]
    a = Judge(skill, item["initial"])
    b = Judge(skill, item["initial"])
    for r in item["rows"]:
        a.step(r)
        b.step(dict(r, **neg[skill]))
    if not (a.first == item["first"] and 0 < a.first <= LIMIT and not b.first):
        raise ValueError("score mismatch")
    ids = set()
    for _ in range(2):
        episode = Episode(skill, item["seed"], item["variant"])
        try:
            ids.add(episode.case_id)
            if episode.start != item["start"] or episode.initial != item["initial"]:
                raise ValueError("reset mismatch")
            for j in range(2 * WINDOW):
                episode.t.scene.step()
            if episode.judge.first:
                raise ValueError("idle false positive")
        finally:
            episode.t.close_env()
            del episode
            gc.collect()
    if len(ids) != 1:
        raise ValueError("layout changed across resets")
    print("CHECKED", label, flush=True)
    return ids.pop()


if __name__ == "__main__":
    import sys

    root = Path(sys.argv[1])
    from world import TASKS

    cases = {}
    for skill in TASKS:
        for variant in range(3):
            labels = (root / f"{skill}{variant}.list").read_text().splitlines()
            if len(labels) != 3 or not all(
                k.startswith(f"{skill}_{variant}_") for k in labels
            ):
                raise ValueError(labels)
            for label in labels:
                cases[label] = verify(label, root)
    if len(set(cases.values())) != 54:
        raise ValueError("duplicate case")
    manifest = root / "cases.json"
    if not manifest.exists():
        manifest.write_text(json.dumps(cases, indent=2))
    elif json.loads(manifest.read_text()) != cases:
        raise ValueError("manifest drift")
    print("Verified", len(cases), "distinct cases")
