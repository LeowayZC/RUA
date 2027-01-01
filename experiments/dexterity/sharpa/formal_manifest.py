import hashlib, os, json
from pathlib import Path
from progress_html import MODELS


def verify():
    rows = {}
    root = Path(os.environ["DEX_OUT"])
    for line in Path("allstates.log").read_text().splitlines():
        t, l, s, h1, h2 = line.split()
        k = f"{int(t):02}-{l}-{s}"
        r = json.loads((root / k / "check.json").read_text())
        assert (r["task"], r["level"], r["seed"]) == tuple(map(int, (t, l, s)))
        assert r["success"] and r["initial"] == h2 and r["replay"] == h1
        rows[k] = [h1, h2]
    assert sorted(rows) == [
        f"{i:02}-{l}-{s}" for i in range(1, 13) for l in range(3) for s in range(5)
    ]
    assert (
        len(
            set(
                tuple(map(int, line.split()[:2]))
                for line in Path("replay.log").read_text().splitlines()
            )
        )
        == 36
    )
    assert len(Path("stroke2.log").read_text().splitlines()) == 15
    assert len(MODELS) == 8
    for m in MODELS:
        p = Path(os.environ["MROOT"]) / (
            "Fast-RUA-9B-SFT" if m.startswith("fast-") else m
        )
        assert (p / "config.json").is_file() and any(p.glob("*.safetensors")), m
    print("verified", len(rows), len(MODELS))
    return rows


if __name__ == "__main__":
    import hashlib
    import sys

    folder = Path(sys.argv[1]).resolve()
    paths = [
        *Path(".").glob("*.py"),
        *(folder / "prompts").glob("*/*.md"),
        *(folder / "src").rglob("*.py"),
    ]
    obj = dict(
        rows=verify(),
        models=MODELS,
        files={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
    )
    with open("release.json", "x") as handle:
        json.dump(obj, handle, sort_keys=True, indent=2)
