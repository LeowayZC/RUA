"""Offline acceptance checks for a single, unassisted tabletop transfer."""
from dataclasses import dataclass
from math import dist, isfinite
from typing import Sequence, Tuple


@dataclass(frozen=True)
class Sample:
    ms: int
    xy_mm: Tuple[float, float]
    height_mm: float  # change in height of the object's base center
    wrist_mm: Tuple[float, float, float]
    table: bool  # base supported by the table, including verified resting contacts
    right: bool
    opposed: bool  # loaded thumb and at least one other digit on the target
    assisted: bool  # other hand or any other support/contact on the object
    inside: bool  # full base footprint on the tabletop
    tilt_deg: float
    speed_m_s: float
    spin_rad_s: float


def score(rows: Sequence[Sample], release_ms: int) -> dict:
    """Consume one row per millisecond, starting at zero. Release is command start."""
    if not 0 < release_ms < len(rows):
        raise ValueError("missing or invalid release time")
    for i, r in enumerate(rows):
        values = (*r.xy_mm, r.height_mm, *r.wrist_mm, r.tilt_deg,
                  r.speed_m_s, r.spin_rad_s)
        if (r.ms != i or len(values) != 9 or not all(map(isfinite, values))
                or min(r.tilt_deg, r.speed_m_s, r.spin_rad_s) < 0
                or (r.opposed and not r.right)):
            raise ValueError(f"invalid sample at {i} ms")

    def failed(reason):
        return {"success": False, "reason": reason}

    if not rows[0].table or rows[0].right or any(r.assisted for r in rows):
        return failed("initial state or external contact")
    # Take the last uninterrupted flight before the commanded release.
    land = max((r.ms + 1 for r in rows[:release_ms] if not r.table), default=0)
    if not land or land >= release_ms or not rows[release_ms].opposed:
        return failed("no supported grasp before release")
    start = max(r.ms for r in rows[:land] if r.table) + 1
    flight = rows[start:land]
    if not all(r.opposed for r in rows[start:release_ms + 1]):
        return failed("grip lost")
    high = longest = 0
    for r in flight:
        high = high + 1 if r.height_mm >= 20 else 0
        longest = max(longest, high)
    airborne_mm = dist(flight[0].xy_mm, flight[-1].xy_mm)
    final_mm = dist(rows[0].xy_mm, rows[-1].xy_mm)
    if longest < 300 or min(airborne_mm, final_mm) < 50:
        return failed("insufficient lift or net displacement")
    separate = next((r.ms for r in rows[release_ms:] if not r.right), len(rows))
    if len(rows) - separate < 1000 or any(r.right for r in rows[separate:]):
        return failed("incomplete separation or recontact")
    if not all(r.table and r.inside and r.tilt_deg <= 5 for r in rows[land:]):
        return failed("unstable placement")
    if any(r.speed_m_s >= .02 or r.spin_rad_s >= .2 for r in rows[-500:]):
        return failed("residual motion")
    retreat = dist(rows[separate].wrist_mm, rows[-1].wrist_mm)
    if retreat < 50:
        return failed("insufficient retreat")
    return dict(success=True, flight_start_ms=start, land_ms=land,
                release_ms=release_ms, separate_ms=separate, high_ms=longest,
                max_lift_mm=max(r.height_mm for r in flight), airborne_mm=airborne_mm,
                final_mm=final_mm, retreat_mm=retreat,
                max_tilt_deg=max(r.tilt_deg for r in rows))
