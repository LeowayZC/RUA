"""Print a partition of the public plan. Never starts a model or simulator."""
import argparse
import csv
from pathlib import Path
import shlex


def commands(backend, benchmark, wave):
    source = Path(__file__).resolve().parents[1] / "eval50" / "manifest.csv"
    with source.open(encoding="utf-8-sig", newline="") as stream:
        selected = (row for row in csv.DictReader(stream) if row["benchmark"] == benchmark)
        for i, row in enumerate(selected, 1):
            if wave is not None and int(row["wave"]) != wave:
                continue
            yield shlex.join(["python3", "codex_bridge/run_case.py", backend, benchmark,
                              "--index", str(i)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backend", choices=["fast", "pyrua"])
    parser.add_argument("benchmark", choices=["libero", "robodojo"])
    parser.add_argument("--wave", type=int, choices=range(1, 6))
    args = parser.parse_args()
    for line in commands(args.backend, args.benchmark, args.wave):
        print(line)
