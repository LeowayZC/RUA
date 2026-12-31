"""Build the December 2026 private offline report. No raw traces are published."""

import argparse
from base64 import b64encode
from hashlib import sha256
import json
import math
from pathlib import Path

MODELS = ("f27", "f9", "rl", "cos", "cpt")
SKILLS = [
    "Pick Place Open Close",
    "Pick Place Open Press Handover Strike",
    "Push Pull Rotate Shake",
    "Pour Scan Fill Scoop Dip",
]


def require(test, message):
    if not test:
        raise ValueError(message)


def collect(files):
    tasks = []
    for g, filename in enumerate(files):
        raw = json.loads(filename.read_text())
        batch = {}
        for x in raw["samples"] if g == 0 else raw:
            model = x["name"] if g else x["m"].replace("ft", "f")
            key = x["key"] if g else x["k"]
            label = key.split("_")[0]
            require(label in SKILLS[g].split(), key)
            ident = x["case_id"] if g else x["start"]
            text = x["text"] if g else x["instruction"]
            case = batch.setdefault(key, dict(key=key, ident=ident, text=text, runs={}))
            require((ident, text) == (case["ident"], case["text"]), "unpaired " + key)
            calls = x["ms"] if g else [req[1] for req in x["req"]]
            require(
                calls and all(t > 0 and math.isfinite(t) for t in calls),
                "request duration",
            )
            require(len(calls) == x.get("turns", len(calls)), key)
            require(model in MODELS and model not in case["runs"], key)
            case["runs"][model] = dict(
                ok=bool(x["success"]),
                ms=calls,
                steps=x["steps"],
                end=x["end"] if g else x["reason"],
            )
        for skill in SKILLS[g].split():
            cases = [batch[k] for k in sorted(batch) if k.startswith(skill + "_")]
            require(len(cases) == len({c["ident"] for c in cases}) == 9, skill)
            variants = [c["key"].split("_")[1] for c in cases]
            require(
                len(set(variants)) == 3
                and all(variants.count(v) == 3 for v in variants),
                skill,
            )
            for c in cases:
                c["runs"] = [c["runs"][m] for m in MODELS]
            tasks.append(dict(g=g, skill=skill, cases=cases))
    return tasks


def fingerprint(tasks):
    return sha256(
        json.dumps(tasks, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def build(args):
    tasks = collect(args.inputs)
    digest = fingerprint(tasks)
    # The narrative describes only this frozen cohort.
    require(
        digest == "19332ebbc0f1a709ae37c7ed18b7aa8c20ff06e66fed95d1307fc3c9b15d8baa",
        "unexpected cohort " + digest,
    )
    if args.demos:
        for task in tasks:
            (clip,) = args.demos[task["g"]].glob(task["skill"] + "_*.mp4")
            require(clip.stem in {c["key"] for c in task["cases"]}, clip.name)
            task["demo"] = b64encode(clip.read_bytes()).decode()
            task["example"] = clip.stem
    page = Path(__file__).with_suffix(".html.in").read_text()
    payload = json.dumps(tasks, ensure_ascii=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    args.output.write_text(
        page.replace("/*TASKS*/", payload).replace("COHORT_SHA", digest)
    )
    print(len(tasks), digest, args.output.stat().st_size)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("inputs", nargs=4, type=Path)
    p.add_argument("--demos", nargs=4, type=Path)
    build(p.parse_args())
