import unittest
from atomic_score import Judge


class Tools(unittest.TestCase):
    def test_tool_conditions(self):
        for skill, start, valid, bad in [
            (
                "Pour",
                dict(kept=list(range(5)), received=[], mouth=[]),
                dict(kept=[], up=0.68, received=list(range(5)), mouth=list(range(5))),
                [dict(mouth=[]), dict(received=list(range(4))), dict(up=1.0)],
            ),
            (
                "Dip",
                dict(required=0.04, depth=-0.04, inside=False),
                dict(depth=0.042, inside=True),
                [dict(inside=False), dict(depth=0.038)],
            ),
            (
                "Fill",
                dict(n=0, under=False, dose=5, kept=[]),
                dict(under=True, n=5, kept=list(range(5))),
                [dict(under=False), dict(kept=[1, 2, 3])],
            ),
            (
                "Scan",
                dict(target="id", aligned=False, decoded=None),
                dict(aligned=True, decoded="id"),
                [dict(decoded="wrong"), dict(aligned=False)],
            ),
            (
                "Scoop",
                dict(n=3, kept=[], clearance=0.001),
                dict(kept=[0, 1], clearance=0.045),
                [dict(kept=[1]), dict(clearance=0.01)],
            ),
        ]:
            for flaw in [None, *bad, dict(hold=False)]:
                initial = dict(p=[0, 0, 0], hold=True, up=1.0, **start)
                j = Judge(skill, initial)
                if skill == "Scoop":
                    j.step(dict(initial, kept=[0, 1]))
                for k in range(140):
                    row = {**initial, **valid, **(flaw or {})}
                    if skill == "Scan" and k % 10:
                        row["decoded"] = None
                    j.step(row)
                self.assertEqual(bool(j.first), not flaw, (skill, flaw))
