from __future__ import annotations
import json
from pathlib import Path


def load_raw(paths):
    raw = {}
    for p in paths:
        if Path(p).exists():
            for e in json.loads(Path(p).read_text(encoding="utf-8")):
                if e["old"] != e["new"]:
                    raw[e["old"]] = e["new"]
    return raw


def resolve(raw):
    def final(t):
        seen = set()
        while t in raw and t not in seen:
            seen.add(t)
            t = raw[t]
        return t
    return {k: final(k) for k in raw}