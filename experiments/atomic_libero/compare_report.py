"""Generate a self-contained replay page from audited scores and four comparison films."""

import argparse
import base64
import json
import math
import statistics
from pathlib import Path

from compare import CASES, HZ, ORDER, timeline


def report_data(data):
    samples = data["samples"]
    if len(samples) != 180 or set(data["models"]) != set(ORDER):
        raise ValueError("expected the five-system development run")
    for model in ORDER:
        for skill in ("Pick", "Place", "Open", "Close", "All"):
            rows = [x for x in samples if x["m"] == model and skill in ("All", x["skill"])]
            ms = [v[1] for row in rows for v in row["req"]]
            stats = data["table"][model][skill]
            if not (
                len(rows) == stats["count"] == (36 if skill == "All" else 9)
                and sum(x["success"] for x in rows) == stats["success"]
                and len(ms) == stats["requests"]
                and math.isclose(statistics.mean(ms), stats["mean"])
            ):
                raise ValueError((model, skill))
    for key in data["keys"]:
        rows = [e for e in samples if e["k"] == key]
        if not (len(rows) == 5 and {x["m"] for x in rows} == set(ORDER)
                and len({(x["instruction"], x["start"]) for x in rows}) == 1):
            raise ValueError(key)
    clips = []
    for case, (title, target) in CASES.items():
        items = []
        for model in ORDER:
            row, = [e for e in samples if e["k"] == case and e["m"] == model]
            calls = [dict(step=s, ms=ms) for s, ms, *_ in row["req"]]
            seq = timeline(dict(steps=row["steps"], calls=calls))
            if len(seq) / HZ != row["video"]:
                raise ValueError("source length mismatch")
            requests = []
            for j, (_, i, ms, _) in enumerate(seq):
                if ms and i > len(requests):
                    requests.append([j / HZ, ms])
            items.append(dict(
                model=model, ok=row["success"], reason=row["reason"], evidence=row["evidence"],
                wait=seq[-1][-1], control=row["steps"] / HZ, requests=requests,
                end=(len(seq) - HZ) / HZ,
            ))
        clips.append(dict(key=case, title=title, target=target, items=items, start=row["start"]))
    return dict(table=data["table"], models=data["models"], clips=clips, order=ORDER)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("scores", type=Path)
    p.add_argument("films", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    payload = report_data(json.loads(args.scores.read_text()))
    template = Path(__file__).with_name("compare.html.in").read_text()
    content = template.replace("__DATA__", json.dumps(payload, ensure_ascii=False).replace("<", r"\u003c"))
    with args.output.open("w", encoding="utf-8") as out:
        before, after = content.split("<!--FILMS-->")
        out.write(before)
        for case in CASES:
            video = args.films / (case + ".mp4")
            out.write(f'<script type="application/octet-stream" id="{case}">')
            out.write(base64.b64encode(video.read_bytes()).decode("ascii"))
            out.write("</script>")
        out.write(after)


if __name__ == "__main__":
    main()
