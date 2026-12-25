"""Paired, single-view contour distances for offline RGB alignment."""
from collections import defaultdict
from math import isfinite
from statistics import fmean, median


def measure(rgb, masks):
    """Return (boundary size, mean pixels) for each binary hand silhouette."""
    import cv2 as cv
    import numpy as np

    if rgb.shape != (480, 640, 3) or rgb.dtype != np.uint8:
        raise ValueError("Expected one rectified 640 x 480 RGB frame")
    gray = cv.cvtColor(rgb, cv.COLOR_RGB2GRAY)
    edge = cv.Canny(cv.GaussianBlur(gray, (7, 7), 1.15), 25, 62, L2gradient=True)
    edge[:4] = edge[-4:] = edge[:, :4] = edge[:, -4:] = 0
    if not edge.any():
        raise ValueError("Frame has no detectable reference edges")
    field = cv.distanceTransform(255 - edge, cv.DIST_L2, cv.DIST_MASK_PRECISE)
    result = []
    for mask in masks:
        if mask.shape != gray.shape:
            raise ValueError("Mask must share the camera grid")
        hand = (mask != 0).astype(np.uint8)
        border = hand - cv.erode(hand, np.ones((3, 3), np.uint8))
        y, x = np.nonzero(border)
        keep = (x > 4) & (x < 635) & (y > 4) & (y < 475)
        distances = field[y[keep], x[keep]]
        result.append((len(distances), float(distances.mean()) if distances.size else None))
    return result


def summarize(rows):
    """Pool matched frames within each view. Count short contours as exclusions."""
    columns = ("V2", "P2", "fixed")
    seen = set()
    groups = defaultdict(list)
    counts = defaultdict(int)
    for row in rows:
        if row["split"] != "test" or row["part"] != "hand":
            continue
        view = row["view"]
        key = row["ep"], view, float(row["t"])
        if not isfinite(key[-1]) or key in seen:
            raise ValueError("Invalid or duplicate frame")
        seen.add(key)
        counts[view] += 1
        sizes = [int(row[c]) for c in ("n_v2", "n_p2", "n_fixed")]
        if min(sizes) < 0:
            raise ValueError("Negative boundary length")
        if min(sizes) < 200:
            continue
        values = [float(row[c]) for c in columns]
        if not all(isfinite(x) and x >= 0 for x in values):
            raise ValueError("Invalid contour distance")
        groups[view].append(values)
    if not counts or any(not groups[v] for v in counts):
        raise ValueError("No matched samples for a requested view")
    return {v: dict(valid=len(groups[v]), total=counts[v],
                    mean_px=list(map(fmean, zip(*groups[v]))),
                    median_px=list(map(median, zip(*groups[v])))) for v in counts}


if __name__ == "__main__":
    import argparse
    import csv
    import json

    parser = argparse.ArgumentParser()
    parser.add_argument("pairs", type=argparse.FileType("r", encoding="utf-8-sig"))
    print(json.dumps(summarize(csv.DictReader(parser.parse_args().pairs)), indent=2))
