from __future__ import annotations
import bisect
from datetime import datetime, timezone


class Curve:
    def __init__(self, pts):
        self.x = [p[0] for p in pts]
        self.y = [p[1] for p in pts]

    def ts(self, pid):
        i = bisect.bisect_left(self.x, pid)
        if i == 0:
            return self.y[0]
        if i >= len(self.x):
            return self.y[-1]
        x0, x1, y0, y1 = self.x[i - 1], self.x[i], self.y[i - 1], self.y[i]
        return y0 + (y1 - y0) * (pid - x0) / max(1, x1 - x0)

    def year(self, pid):
        return datetime.fromtimestamp(self.ts(pid), timezone.utc).year

    def month(self, pid):
        d = datetime.fromtimestamp(self.ts(pid), timezone.utc)
        return d.year * 12 + d.month - 1