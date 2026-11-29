import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "r34"))

import curve  # noqa: E402


def test_curve_edges():
    c = curve.Curve([[10, 1_300_000_000.0], [20, 1_400_000_000.0]])
    assert c.ts(5) == 1_300_000_000.0
    assert c.ts(99) == 1_400_000_000.0
    assert 1_300_000_000.0 <= c.ts(15) <= 1_400_000_000.0
    assert c.month(15) > c.month(10)
    assert c.year(10) == 2011 and c.year(20) == 2014


def test_aggregate_end_to_end(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "noise.json").write_text("[]")
    (tmp_path / "curve.json").write_text(json.dumps([[1, 1300000000.0],
                                                     [400, 1300100000.0]]))
    con = sqlite3.connect("r34.db")
    con.execute("CREATE TABLE posts(id INTEGER PRIMARY KEY, change_ts INTEGER, "
                "score INTEGER, rating TEXT, tags TEXT, tag_info TEXT)")
    rows = []
    for i in range(1, 401):
        rows.append((i, 1300000000, 0, "explicit", "alpha beta",
                     json.dumps({"alpha": ["general", 10],
                                 "beta": ["general", 10]})))
    con.executemany("INSERT INTO posts VALUES(?,?,?,?,?,?)", rows)
    con.commit()

    import aggregate
    monkeypatch.setattr(sys, "argv", [
        "aggregate", "--min-years", "1", "--min-total", "5",
        "--top", "10", "--max-jump", "0", "--out", "data.json"])
    aggregate.main()

    d = json.loads((tmp_path / "data.json").read_text(encoding="utf-8"))
    assert d["tags"]
    assert set(d["tags"][0]["shares"]) == set(d["years"])