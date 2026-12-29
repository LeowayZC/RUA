"""Seed qualification independent of the five model outputs."""

import traceback
from pathlib import Path
from reference import test


def qualify(out, jobs, required=3, start=100000, attempts=12):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for item in jobs.split():
        skill, v = item[:-1], int(item[-1])
        index = out / (item + ".list")
        good = index.read_text().splitlines() if index.exists() else []
        for seed in range(start, start + attempts):
            if len(good) >= required:
                break
            key = f"{skill}_{v}_{seed}"
            if key in good:
                continue
            try:
                if test(skill, seed, v, out):
                    good.append(key)
                    index.write_text("".join(k + "\n" for k in good))
                else:
                    print("REJECT", key)
            except (ValueError, RuntimeError):
                traceback.print_exc()
        print("ACCEPTED", item, good, flush=True)
        if len(good) != required:
            raise RuntimeError(f"{item} has only {len(good)} qualified cases")


if __name__ == "__main__":
    from world import TASKS
    import sys

    qualify(sys.argv[1], " ".join(f"{s}{v}" for s in TASKS for v in range(3)))
