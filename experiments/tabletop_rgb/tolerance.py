"""Aggregate paired localization and offline XY perturbation experiments."""
from collections import defaultdict
from math import isfinite
from statistics import mean


def matched_errors(rows):
    """Keep the common set of returned estimates, regardless of task outcome."""
    keys, pairs = set(), []
    for row in rows:
        if row["id"] in keys:
            raise ValueError("Duplicate position")
        keys.add(row["id"])
        pair = []
        for field in ("V2_error_mm", "R1_error_mm"):
            if row[field] in ("", None):
                continue
            value = float(row[field])
            if not isfinite(value) or value < 0:
                raise ValueError("Invalid distance")
            pair.append(value)
        if len(pair) == 2:
            pairs.append(pair)
    if not pairs:
        raise ValueError("No matched positions")
    return len(pairs), mean(x for x, _ in pairs), mean(y for _, y in pairs)


def summarize(rows, radii, positions, angles=range(0, 360, 45)):
    """Require the planned Cartesian product and reject duplicates or holes."""
    fields = ("lift", "transport", "strict", "stable")
    remaining = {(float(r), p, a) for r in radii for p in positions for a in angles}
    if not remaining:
        raise ValueError("Empty plan")
    counts = defaultdict(lambda: dict(total=0, **dict.fromkeys(fields, 0)))
    for row in rows:
        radius = float(row["mm"])
        key = radius, row["id"], int(row["angle"])
        if key not in remaining:
            raise ValueError(f"Unexpected or repeated observation {key}")
        remaining.remove(key)
        values = [float(row[f]) for f in fields]
        lift, transport, strict, stable = values
        if (any(v not in (0, 1) for v in values)
                or strict > transport or transport > lift or strict > stable):
            raise ValueError(f"Inconsistent outcomes {key}")
        counts[radius]["total"] += 1
        for field, value in zip(fields, values):
            counts[radius][field] += int(value)
    if remaining:
        raise ValueError(f"Missing {len(remaining)} observations")
    return dict(sorted(counts.items()))
