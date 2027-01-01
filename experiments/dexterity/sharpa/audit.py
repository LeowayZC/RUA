import hashlib
import multiprocessing

from judge import evaluate
from reference import Path, Trial, json, np, os, sys


def run(args):
    t, l, s = args
    try:
        a = Trial(t, l, s)
        a.solve()
        q, u, x = map(np.array, (a.tr, a.ctrl, a.rec.samples))
        off = a.offset or 600
        goal = getattr(a, "goal", None)
        row = evaluate(t, l, q[off:], u[off:], x[off:], goal)
        out = Path(os.environ["OUT"]) / f"{t:02}-{l}-{s}"
        out.mkdir(parents=True, exist_ok=True)
        from snapshot import freeze

        replay = freeze(a, out, off)
        if s == 0:
            for k, v in [("pose", q), ("cmd", u), ("evidence", x)]:
                np.save(out / (k + ".npy"), v)
        row.update(
            replay=replay,
            task=t,
            level=l,
            seed=s,
            offset=off,
            stages=a.stage,
            goal=goal.tolist() if goal is not None else None,
            initial=hashlib.sha256(np.r_[q[off], u[off]].tobytes()).hexdigest(),
        )
        if t >= 7:
            start = x[off - 3000 : off]
            row.update(
                preload=float(np.min(start[:, :10].sum(1))),
                predrift=float(
                    np.max(
                        np.linalg.norm(
                            q[off - 3000 : off, 58:61] - q[off - 1, 58:61], axis=1
                        )
                    )
                    * 1000
                ),
            )
        (out / "check.json").write_text(json.dumps(row, indent=2))
        print(t, l, s, row["success"], row["failures"], flush=True)
        return row["success"]
    except (ValueError, RuntimeError, OSError, KeyError) as exc:
        print(t, l, s, "error", exc, flush=True)
        return False


if __name__ == "__main__":
    with multiprocessing.Pool(12) as pool:
        results = pool.map(
            run,
            [
                (i, l, s)
                for s in range(int(sys.argv[1]))
                for i in range(1, 13)
                for l in range(3)
            ],
            chunksize=1,
        )

    if len(results) != 180 or not all(results):
        raise SystemExit("incomplete audit")
