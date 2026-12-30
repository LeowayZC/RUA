"""Qualify scripts on independent starts and validate deterministic replay."""

import gc, os, sys, traceback
from pathlib import Path
from unlimited270 import remove_deadline

remove_deadline()
from capture270 import retain_planners
from link import Episode
from fixed import perform
from envs.utils.create_actor import UnStableError
from record import Movie


def qualify(s, v, seed, out, film=False):
    key = f"{s}_{v}_{seed}"
    print("TRY", key, flush=True)
    ep = Episode(s, seed, v)
    movie = None
    try:
        if film:
            movie = Movie(ep, out / (key + ".mp4"))
        perform(ep.t)
        j = ep.judge
        if not j.first:
            print(
                "FAILED",
                key,
                j.broken,
                getattr(j, "travel", None),
                getattr(j, "angle", None),
                getattr(j, "legs", None),
                max(abs(r["p"][2] - ep.initial["p"][2]) for r in ep.rows),
                ep.rows[-1],
                flush=True,
            )
            return False
        ep.save(out / (key + ".json"))
        print("PASS", key, j.first, flush=True)
        return True
    finally:
        if movie:
            movie.close(ep)
        ep.t.close_env()


def main():
    retain_planners()
    out = Path(os.environ["W"]) / sys.argv[1]
    out.mkdir(exist_ok=True)
    for job in sys.argv[2:]:
        s, v = job[:-1], int(job[-1])
        index = out / (job + ".list")
        good = index.read_text().splitlines() if index.exists() else []
        for seed in range(100000, 100016):
            if len(good) == 3:
                break
            key = f"{s}_{v}_{seed}"
            if key in good:
                continue
            try:
                if qualify(s, v, seed, out, not good and v == 0):
                    good.append(key)
                    index.write_text("".join(k + "\n" for k in good))
            except (ValueError, RuntimeError, UnStableError):
                traceback.print_exc()
            gc.collect()
        print("QUALIFIED", job, good, flush=True)


if __name__ == "__main__":
    main()
