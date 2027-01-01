"""Run disjoint diagnostic episodes. No formal tasks accepted."""

import os, json, time, sys
from pathlib import Path
import numpy as np


def native(v):
    if isinstance(v, np.ndarray):
        return v.tolist()
    if isinstance(v, np.generic):
        return v.item()
    raise TypeError(type(v).__name__)


def batch(model, port, output):
    label = model.lower()
    out = Path(output) / model
    out.mkdir(exist_ok=True, parents=True)
    if "fast-rua" in label:
        from fastpilot import run
    elif "spar" in label:
        from sparpilot import run
    elif "ora" in label:
        from orapilot import run
    elif "rua-r1" in label:
        from rpilot import run
    else:
        raise ValueError(model)
    for s in range(3):
        for i in range(1, 7):
            target = out / f"D{i:02}-s{s}.json"
            if target.exists():
                continue
            print("begin", model, i, s, time.time(), flush=True)
            rec = run(i, s, out / "records", model, int(port))
            if not rec["requests"] or rec.get("errors"):
                raise RuntimeError("inspect episode")
            tmp = target.with_suffix(".tmp")
            tmp.write_text(json.dumps(rec, default=native, allow_nan=False))
            tmp.rename(target)
            print("done", model, i, s, rec["success"], len(rec["requests"]), flush=True)


if __name__ == "__main__":
    batch(*sys.argv[1:])
