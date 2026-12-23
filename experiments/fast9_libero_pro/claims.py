"""Allocate disjoint LIBERO episodes to independent local policy processes."""
import os
import time
from pathlib import Path


def claim_next(keys, records, claims, worker):
    """Create a durable exclusive claim before starting any episode."""
    if worker not in (0, 1):
        raise ValueError(worker)
    for key in keys:
        if Path(key).name != key or not key or key in (".", ".."):
            raise ValueError(key)
        record = records / (key + ".json")
        if record.exists():
            continue
        path = claims / key
        try:
            stream = path.open("x")
        except FileExistsError:
            continue
        with stream:
            stream.write(f"{worker} {os.getpid()} {time.time()}\n")
        if record.exists():
            raise RuntimeError(f"Unexpected concurrent writer for {key}")
        return key
    return None
