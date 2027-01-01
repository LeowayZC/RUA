"""Replay recorded free-space controls without invoking a model or changing scores."""

import ast
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from basic import make, passed
from dex import tcp


def cells_for(path, record):
    pattern = f"D{record['task']:02}_s{record['seed']}*/cells.jsonl"
    (file,) = (path.parent / "records").glob(pattern)
    return [json.loads(line) for line in file.read_text().splitlines()]


def actions(record, cells):
    # SDK events include exact time stamps. The legacy gripper bypasses the
    # SDK, so reconstruct its start from the end of that cell's motion series.
    events = list(record["hand_events"])
    for cell in cells:
        if not any(c["name"] == "gripper" for c in cell["calls"]):
            continue
        at = cell["step_after"]
        for c in reversed(cell["calls"]):
            if c.get("error"):
                continue
            name = c["name"]
            if name == "gripper":
                args = ast.literal_eval(c["args"])
                at -= 515
                events.append((at, name, args, {}))
            elif name == "wait":
                at -= int(c["args"]) * 200
            elif name.startswith("hand."):
                # Successful SDK motions already have a precise start stamp.
                op = name.split(".")[1]
                if op in ("state", "get_hand_state", "hand_fk", "get_contacts",
                          "finger_ik", "get_fingertip_forces"):
                    continue
                at = max(t for t, method, _, _ in record["hand_events"]
                         if method == op and cell["step_before"] <= t < at)
        assert at == cell["step_before"], "ambiguous legacy gripper timing"
    return sorted(events, key=lambda row: row[0])


def replay_fast(a, path, r):
    cells = cells_for(path, r)
    changes = 0
    for at, op, args, kwargs in actions(r, cells):
        assert at >= a.tick
        a.advance(at - a.tick)
        if op == "gripper":
            target = a.d.ctrl.copy()
            target[36:] = a.grip(args[1])
            a.trajectory(target, 500)
        else:
            try:
                a.command(op, *args, **kwargs)
            except (ValueError, KeyError, TypeError, IndexError):
                assert a.tick == at
                continue
            if a.tick > at and op != "wait":
                changes += 1
    return dict(
        cells=len(cells),
        errors=sum(bool(c["error"]) for c in cells),
        locked=sum("arm locked" in str(c["error"]) for c in cells),
        arm_calls=sum(n in ("home", "goto") for n in r["calls"]),
        finger_moves=changes,
        grip_calls=r["calls"].count("gripper"),
    )


def replay_ora(a, r):
    from orapilot import chunk

    rows = r["calls"]
    accepted = 0
    for c in rows:
        a.advance(round(c["chat_s"] * 1000) + round(c["act_s"] * 1000))
        chunk(a, np.array(c["actions"]), c["hand"], tcp(a.d), hold=c["mode"] == "hold")
        assert a.tick == c["step"]
        accepted += (c.get("feedback") in ("accepted hand_action", "accepted from_start_deg")
                     if "feedback" in c else bool(c["hand"]))
    return dict(
        blocks=len(rows),
        fresh=accepted,
        native=sum(c["mode"] == "native_grip" for c in rows),
        rejected=sum(c.get("feedback", "").startswith("rejected") for c in rows),
        retained=sum(c.get("feedback", "").startswith("rejected")
                     and c["mode"] != "native_grip" for c in rows),
    )


def replay(path):
    r = json.loads(path.read_text())
    i, s = r["task"], r["seed"]
    assert r["model"] == path.parent.name and path.name == f"D{i:02}-s{s}.json"
    assert 1 <= i <= 6 and 0 <= s < 3 and not r.get("errors")
    assert r["requests"] and np.isfinite(r["requests"]).all()
    a = make(i, s)
    try:
        start = hashlib.sha256(a.d.qpos.tobytes() + a.d.qvel.tobytes()
                               + a.d.ctrl.tobytes()).hexdigest()
        if r["model"] == "fast-rua-9b-sft":
            counts = replay_fast(a, path, r)
        else:
            assert r["model"] == "Ora-BF16"
            counts = replay_ora(a, r)
        assert r["step"] >= a.tick
        a.advance(r["step"] - a.tick)
        assert r["measured"]["joints_deg"] == a.state()["joints_deg"]
        assert r["success"] == passed(a)
        q = np.degrees(np.array(a.q)[:, 36:58])
        x = q - np.degrees(a.start[36:58])
        if i == 1:
            value = min(abs(q[:, 7] - 20))
        elif i == 2:
            value = x[:, 7].max()
        elif i == 3:
            value = sum(x[:, ix].max() >= 20 for ix in
                        [[0, 2, 4], [5, 7, 8], [9, 11, 12], [13, 15, 16], [17, 18, 20, 21]])
        elif i == 4:
            value = min(np.linalg.norm(b[3][0] - b[3][1]) * 1000 for b in a.traces)
        elif i == 5:
            value = np.array([b[2][1:] for b in a.traces]).any(0).sum()
        else:
            value = abs(q - np.degrees(a.open)).max(1).min()
        return dict(
            model=r["model"], task=i, seed=s, success=r["success"], start=start,
            end=r["end"], requests=len(r["requests"]), infer=sum(r["requests"]),
            step=a.tick, metric=round(float(value), 4), **counts,
        )
    finally:
        a.close()


if __name__ == "__main__":
    for file in sys.argv[1:]:
        print(json.dumps(replay(Path(file))), flush=True)
