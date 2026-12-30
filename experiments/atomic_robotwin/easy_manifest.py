"""Build the shared manifest in a fresh output folder after checking all selected skills."""

from pathlib import Path
import json, hashlib
import os

if os.getenv("RUA_TOOLS5") == "1":
    from tools_score import PROFILES
else:
    from easy_score import PROFILES


def freeze():
    P = Path("grid")
    cases = {}
    views = {}
    for p in Path(".").glob("views*.log"):
        for line in p.read_text().splitlines():
            if line.startswith("VIEWS "):
                _, k, i = line.split()
                assert views.setdefault(k, i) == i
    for s in PROFILES:
        valid = json.loads((P / (s + ".verified")).read_text())
        for v in range(3):
            labels = (P / f"{s}{v}.list").read_text().splitlines()
            assert len(set(labels)) == 3
            for label in labels:
                assert label.startswith(f"{s}_{v}_") and label.split("_")[-1].isdigit()
                ref = json.loads((P / (label + ".json")).read_text())
                check = json.loads(Path("replay", label + ".json").read_text())
                assert (
                    valid[label] == ref["case_id"] == check["case_id"] == views[label]
                )
                assert ref["first"] and check["first"]
                cases[label] = valid[label]
    assert len(set(cases.values())) == len(cases) == 9 * len(PROFILES)
    body = json.dumps(cases, indent=2).encode()
    for path in (P / "cases.json", Path("batch/cases.json")):
        if not path.exists():
            path.write_bytes(body)
        assert path.read_bytes() == body
    digest = hashlib.sha256(body).hexdigest()
    Path("batch/manifest.sha").write_text(digest + "\n")
    print(len(cases), digest)


if __name__ == "__main__":
    freeze()
