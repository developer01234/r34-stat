from __future__ import annotations
import argparse, difflib, json, math, re, sqlite3
from collections import Counter, defaultdict
from pathlib import Path

from aliasing import resolve
from curve import Curve


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["fuzzy", "time"], default="fuzzy")
    ap.add_argument("--sim", type=float, default=0.93)
    ap.add_argument("--min-total", type=int, default=40)
    ap.add_argument("--min-total-old", type=int, default=150)
    ap.add_argument("--min-total-new", type=int, default=80)
    ap.add_argument("--min-peak", type=int, default=10)
    ap.add_argument("--dead-months", type=int, default=2)
    ap.add_argument("--min-new-after", type=int, default=3)
    ap.add_argument("--ratio", type=float, nargs=2, default=(0.7, 1.4))
    ap.add_argument("--vol", type=float, nargs=2, default=(0.4, 2.5))
    ap.add_argument("--max-tail", type=float, default=0.3)
    ap.add_argument("--out", default="aliases.json")
    a = ap.parse_args()

    curve = Curve(json.loads(Path("curve.json").read_text()))
    con = sqlite3.connect("r34.db")

    first, last, total, types = {}, {}, Counter(), {}
    months = defaultdict(Counter)
    max_m = 0
    for pid, tags, ti in con.execute("SELECT id, tags, tag_info FROM posts"):
        m = curve.month(pid)
        max_m = max(max_m, m)
        info = json.loads(ti or "{}")
        for t in tags.split():
            total[t] += 1
            months[t][m] += 1
            types[t] = info.get(t, ["general", 0])[0]
            if t not in first or m < first[t]:
                first[t] = m
            if t not in last or m > last[t]:
                last[t] = m

    found = []

    if a.mode == "fuzzy":
        norm = {t: re.sub(r"[^a-z0-9]", "", t.lower()) for t in total}
        GENDER = {"male": "male", "man": "male", "boy": "male",
                  "female": "female", "woman": "female", "girl": "female",
                  "futa": "futa", "futanari": "futa", "dickgirl": "futa"}

        def gset(t):
            return {GENDER[w] for w in re.split(r"[^a-z0-9]+", t.lower())
                    if w in GENDER}

        buckets = defaultdict(list)
        for t, n in norm.items():
            if total[t] >= a.min_total and len(n) >= 4:
                buckets[n[:4]].append(t)
        for group in buckets.values():
            for i, x in enumerate(group):
                for y in group[i + 1:]:
                    if types.get(x) != types.get(y):
                        continue
                    exact = norm[x] == norm[y]
                    if not exact:
                        if gset(x) != gset(y) or len(norm[x]) < 8:
                            continue
                    r = 1.0 if exact else difflib.SequenceMatcher(
                        None, norm[x], norm[y]).ratio()
                    if r < a.sim:
                        continue
                    old, new = (x, y) if total[x] <= total[y] else (y, x)
                    found.append({"old": old, "new": new, "sim": round(r, 3),
                                  "exact": exact, "posts_old": total[old],
                                  "posts_new": total[new],
                                  "last_year": last[old] // 12,
                                  "first_year": first[new] // 12})
    else:
        peak = {t: max(c.values()) for t, c in months.items()}
        by_last = defaultdict(list)
        for t, n in total.items():
            if n >= a.min_total_old:
                by_last[last[t]].append(t)
        for new, n in total.items():
            if n < a.min_total_new:
                continue
            for old in by_last.get(first.get(new), []):
                if old == new or types.get(old) != types.get(new):
                    continue
                if not (a.ratio[0] <= n / total[old] <= a.ratio[1]):
                    continue
                if last[old] > max_m - a.dead_months or peak[old] < a.min_peak:
                    continue
                fm = first[new]
                tail = sum(c for mm, c in months[old].items() if fm - 2 <= mm <= fm)
                head = sum(c for mm, c in months[new].items() if fm <= mm <= fm + 2)
                if not head or tail / peak[old] > a.max_tail:
                    continue
                vr = tail / head
                if not (a.vol[0] <= vr <= a.vol[1]):
                    continue
                found.append({"old": old, "new": new, "vol": round(vr, 2),
                              "posts_old": total[old], "posts_new": total[new],
                              "last_year": last[old] // 12,
                              "first_year": fm // 12})

    final = resolve({f["old"]: f["new"] for f in found})
    best = {}
    for f in found:
        f["final"] = final[f["old"]]
        if f["final"] == f["old"]:
            continue
        k = f["old"]
        score = (f.get("exact", False), f.get("sim", 0))
        if k not in best or score > (best[k].get("exact", False), best[k].get("sim", 0)):
            best[k] = f

    out = sorted(best.values(), key=lambda f: -f.get("sim", 0))
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1))
    for f in out[:50]:
        mark = "=" if f.get("exact") else "~"
        print(f'{mark} {f["old"]} -> {f["final"]}  {f.get("sim", "")}  '
              f'{f["posts_old"]}/{f["posts_new"]}')
    print(f"итого: {len(out)} → {a.out}")


if __name__ == "__main__":
    main()