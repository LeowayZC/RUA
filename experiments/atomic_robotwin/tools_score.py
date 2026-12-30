"""Five instrumented tool tasks. These upstream IDs select control budgets only."""

PROFILES = dict(
    Pour="dump_bin_bigbin",
    Scan="scan_object",
    Fill="place_empty_cup",
    Scoop="grab_roller",
    Dip="stamp_seal",
)


def ready(s, i):
    if not i["hold"] or i["up"] < 0.9:
        return False
    if s == "Dip":
        return i["depth"] < 0
    if s == "Scan":
        return not i["aligned"]
    if s == "Fill":
        return not i["under"] and not i["n"]
    if s == "Scoop":
        return not i["kept"] and i["n"] == 3
    return len(i["kept"]) == 5 and not i["received"]


def update(j, r, prev):
    s = j.skill
    j.gap = 0 if r["hold"] else getattr(j, "gap", 0) + 1
    j.broken |= j.gap > 5
    if s == "Dip":
        return r["hold"] and r["inside"] and r["required"] <= r["depth"] <= 0.068
    if s == "Scan":
        if not r["aligned"] or (
            r["decoded"] is not None and r["decoded"] != j.initial["target"]
        ):
            j.streak = 0
            j.reads = 0
        else:
            j.streak = getattr(j, "streak", 0) + 1
            j.reads = getattr(j, "reads", 0) + int(r["decoded"] == j.initial["target"])
        return r["hold"] and j.streak >= 75 and j.reads >= 8
    if s == "Fill":
        j.event |= r["under"] and r["n"] > 0
        return (
            j.event
            and r["hold"]
            and len(r["kept"]) == j.initial["dose"]
            and r["up"] > 0.9
        )
    if s == "Scoop":
        if r["clearance"] < 0.014 and r["kept"]:
            j.loaded = getattr(j, "loaded", set()) | set(r["kept"])
        return (
            r["hold"]
            and r["clearance"] >= 0.03
            and len(set(r["kept"]) & getattr(j, "loaded", set())) >= 2
        )
    j.event |= r["up"] < 0.92
    if j.event:
        j.gate = getattr(j, "gate", set()) | set(r["mouth"])
    inside = set(r["received"])
    return (
        r["hold"]
        and len(inside & getattr(j, "gate", set())) >= 4
        and inside | set(r["kept"]) == set(range(5))
    )
