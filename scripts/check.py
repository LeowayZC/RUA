"""Check the Git pins, both benchmark protocols and source syntax without a GPU."""
import ast
import csv
from pathlib import Path
import subprocess
import tempfile
import sys
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "codex_bridge"))
from run_case import DEBUG, PINS
from plan import commands


def require(value, reason):
    if not value:
        raise SystemExit(reason)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def main():
    for name, sha in PINS.values():
        require((ROOT / name / ".git").exists(), "Run git submodule update --init")
        require(git("-C", name, "rev-parse", "HEAD") == sha, name + " has moved")
        require(git("ls-files", "-s", name).startswith("160000 " + sha), name + " pin mismatch")
        require(not git("-C", name, "status", "--porcelain", "--untracked-files=no"),
                name + " has tracked edits")
        print(name, sha[:12])

    plan = ROOT / "eval50"
    rows = read_csv(plan / "manifest.csv")
    require(Counter(r["benchmark"] for r in rows) == {"libero": 100, "robodojo": 135},
            "Unexpected benchmark sizes")
    for bench, count in [("libero", 20), ("robodojo", 27)]:
        entries = [(r["config"], r["seed"], r["layout_id"])
                   for r in rows if r["benchmark"] == bench]
        require(len(set(entries)) == count * 5, bench + " duplicates")
        require(sorted(Counter(t for t, _, _ in entries).values()) == [5] * count,
                bench + " grouping changed")
        require(DEBUG[bench][0] not in {t for t, _, _ in entries}, "Debug task in plan")
        if bench == "libero":
            fast = [f"libero {t} {s}" for t, s, _ in entries]
            py = [f"{t.rsplit('_t', 1)[0]}\t{t.rsplit('_t', 1)[1]}\t{s}" for t, s, _ in entries]
        else:
            fast = [f"{t} {s} {l}" for t, s, l in entries]
            py = [f"{t}\t{l}" for t, s, l in entries]
            require(all(s == "2" and l in {"0", "1", "2", "3", "4"} for _, s, l in entries),
                    "Unexpected RoboDojo layout")
        for file, expected in [(plan / "fast" / (bench + ".todo"), fast),
                               (plan / "pyrua" / (bench + ".tsv"), py)]:
            require(file.read_text().splitlines() == expected, "Check " + str(file))
        for backend in PINS:
            groups = [list(commands(backend, bench, wave)) for wave in range(1, 6)]
            require(all(len(group) == count for group in groups), "Check wave sizes")
            require(Counter(cmd for group in groups for cmd in group) ==
                    Counter(commands(backend, bench, None)), "Check case indices")
        print(bench, len(entries), "matched cases")

    paired = ROOT / "experiments" / "async_libero_pro"
    # Reuse the experiment's frozen ordering check without touching local run files.
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "manifest.csv").write_bytes((paired / "manifest.csv").read_bytes())
        subprocess.run([sys.executable, "-I", "-B", str(paired / "scenes.py"),
                        "--manifest-only"], cwd=tmp, check=True)
    print("LIBERO-PRO 240 paired cases")

    files = git("ls-files").splitlines()
    for f in files:
        if f.endswith(".py"):
            ast.parse((ROOT / f).read_text(), filename=f)
        if f.endswith(".sh") or f.endswith("/observe"):
            subprocess.run(["bash", "-n", str(ROOT / f)], check=True)
    print("Python and Bash syntax OK")


if __name__ == "__main__":
    main()
