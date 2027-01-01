"""Post-diagnostic evaluation. Only simulation inputs and externally supplied service aliases."""

import hashlib, os, json, sys, time, shutil
from pathlib import Path
import numpy as np
import basic
from formal import load_episode, solved
from screen import native
from progress_html import MODELS


def gate(checks):
    from formal_manifest import verify

    release = json.loads((checks / "release.json").read_text())
    assert release["rows"] == verify()
    for f, digest in release["files"].items():
        if hashlib.sha256(Path(f).read_bytes()).hexdigest() != digest:
            raise RuntimeError("frozen file changed: " + f)
    return hashlib.sha256((checks / "release.json").read_bytes()).hexdigest()


def store(path, a, r, approval):
    if (
        r.get("end") in ("gateway_error", "error", "exception", "kernel_error")
        or r.get("errors")
        or not r["requests"]
    ):
        raise RuntimeError("invalid episode")
    if solved(a) != r["success"]:
        raise ValueError("verdict mismatch")
    u = np.array(a.controls)
    changed = np.flatnonzero(np.r_[True, (u[1:] != u[:-1]).any(1)])
    # Sparse command changes reconstruct the exact full-resolution stream without rounding.
    commands = np.c_[changed, u[changed, 29:]]
    np.save(path / "right.npy", commands, allow_pickle=False)
    q = np.asarray(a.q)
    row = dict(
        result=r,
        score=a.verdict,
        task=a.t,
        level=a.l,
        seed=a.s,
        steps=len(q),
        initial=a.spec["initial"],
        replay=a.spec["replay"],
        diagnostics=approval,
        full_pose_sha256=hashlib.sha256(q.tobytes()).hexdigest(),
        right_sha256=hashlib.sha256(commands.tobytes()).hexdigest(),
    )
    target = path / "scored.json"
    tmp = path / "result.new"
    tmp.write_text(json.dumps(row, default=native, allow_nan=False))
    tmp.rename(target)


def episode(name, port, root, approval, t, l, s):
    target = root / name / f"T{t:02}-L{l}-S{s}"
    if (target / "scored.json").exists():
        rec = json.loads((target / "scored.json").read_text())
        if rec["diagnostics"] != approval:
            raise RuntimeError("changed diagnostic release")
        return
    if (root / "pause").exists():
        raise RuntimeError("queue paused")
    if shutil.disk_usage(root).free < 100 * 1024**3:
        raise RuntimeError("low volume space")
    if "fast-rua" in name.lower():
        from fastpilot import run
    elif "SPAR" in name:
        from sparpilot import run
    elif "Ora" in name:
        from orapilot import run
    elif name == "RUA-R1":
        from rpilot import run
    else:
        raise ValueError(name)
    target.mkdir(parents=True, exist_ok=True)
    a = basic.CURRENT = load_episode(t, l, s)
    try:
        label = "fast-rua-9b-sft" if name == "fast-rua-9b-sft" else name
        r = run(t, s, target / "native", label, port)
        if (
            r.get("errors")
            or r.get("end") in ("gateway_error", "error", "exception", "kernel_error")
            or not r["requests"]
        ):
            (target / "invalid.json").write_text(json.dumps(r, default=native))
            raise RuntimeError("invalid episode")
        store(target, a, r, approval)
        print(name, t, l, s, r["success"], len(r["requests"]), r["end"], flush=True)
    finally:
        a.close()
        basic.CURRENT = None


def batch(name, port, out):
    here = Path(__file__).resolve().parent
    release = gate(here)
    assert name in MODELS
    for s in range(5):
        for l in range(3):
            for t in range(1, 13):
                root = Path(out)
                if (root / "pause").exists():
                    raise RuntimeError("queue paused")
                target = root / name / f"T{t:02}-L{l}-S{s}"
                if (target / "pending.json").exists():
                    continue
                print("begin", name, t, l, s, time.time(), flush=True)
                try:
                    episode(name, int(port), root, release, t, l, s)
                except Exception as exc:
                    import traceback

                    if not target.exists() or (root / "pause").exists():
                        raise
                    (target / "pending.json").write_text(
                        json.dumps(
                            dict(
                                time=time.time(),
                                reason=str(exc),
                                trace=traceback.format_exc(),
                            )
                        )
                    )
                    traceback.print_exc()
                    if len(
                        list((root / name).glob("T*/pending.json"))
                    ) >= 3 and not list((root / name).glob("T*/scored.json")):
                        raise


if __name__ == "__main__":
    batch(*sys.argv[1:])
