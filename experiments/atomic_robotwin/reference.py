"""Reference trials, independent negative controls and videos."""

from pathlib import Path
from fixed import perform
from link import Episode
from atomic_score import Judge, LIMIT


def test(skill, seed, variant, out, film=False):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    name = f"{skill}_{variant}_{seed}"
    print("TRY", name, flush=True)
    ep = Episode(skill, seed, variant)
    movie = None
    try:
        if film:
            from record import Movie

            movie = Movie(ep, out / (name + ".mp4"))
        t = ep.t
        if skill == "Open":
            t.check_success = lambda **kw: type(t).check_success(t, target=0.70)
        perform(t)
        ep.save(out / (name + ".json"))
        positive = ep.judge.first
        still = Judge(skill, ep.initial)
        bad = Judge(skill, ep.initial)
        remove = dict(
            Pick=dict(hold=False),
            Place=dict(supported=False),
            Open=dict(contact=False),
            Press=dict(contact=False),
            Handover=dict(other=False),
            Strike=dict(impact=0.0),
        )
        for row in ep.rows:
            still.step(ep.initial)
            bad.step(dict(row, **remove[skill]))
        assert not still.first and not bad.first
        print("RESULT", name, positive, len(ep.rows), ep.rows[-1], flush=True)
        return bool(0 < positive <= LIMIT)
    finally:
        if movie:
            movie.close(ep)
        ep.t.close_env()


def batch(skills, out, film=True):
    for skill in skills.split():
        if not test(skill, 100000, 2 if skill == "Open" else 0, out, film):
            raise RuntimeError("reference failed: " + skill)


if __name__ == "__main__":
    import sys

    batch("Pick Place Open Press Handover Strike", sys.argv[1])
