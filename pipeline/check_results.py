"""Compare the lake with what the generator knows, and write analysis/results.md."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(s3, con):
    truth = json.loads((ROOT / "data" / "truth.json").read_text())
    one = lambda sql: con.sql(sql).fetchall()[0]
    bad = 0

    def check(name, ok):
        nonlocal bad
        bad += not ok
        print(("ok    " if ok else "FAIL  ") + name)

    check(f"every real play is there once ({truth['plays']:,})", one("select count(*), count(distinct play_id) from plays") == (truth["plays"],) * 2)
    check("the minutes add up over both versions of the app", int(one("select sum(minutes) from plays")[0]) == truth["minutes"])
    check("each play sits in the folder of its own day", one("select count(*) from plays where play_date <> started_at::date")[0] == 0)
    check("every customer has a reason to join", one("select count(*), count(*) filter (cancelled is not null) from joined_for") == (truth["customers"], truth["cancelled"]))
    t = {(c, v): (n, k) for c, v, n, k in con.sql("select counted, version, people, cancelled from test where split = 'All'").fetchall()}
    out = []
    for c in ("Everyone in the test", "Reported by the app"):
        (n0, k0), (n1, k1) = t[c, "old"], t[c, "new"]
        a, b = k0 / n0, k1 / n1
        half = 1.96 * (a * (1 - a) / n0 + b * (1 - b) / n1) ** .5
        odd = (n0 - n1) ** 2 / (n0 + n1)                    # chi-square for a 50/50 split. Above 10.8 happens once in 1,000 fair tests
        out.append((c, n0, n1, a, b, b - a, b - a - half, b - a + half, odd))
    real = truth["new"] - truth["old"]
    check(f"counting everyone gives the true effect ({100 * real:.1f} points, we say {100 * out[0][5]:.1f})", out[0][6] <= real <= out[0][7])
    check("the split is fair for everyone, and the alarm goes off for what the app reported", out[0][8] < 10.8 < out[1][8])
    con.sql("create or replace temp table readout (counted varchar, old_people int, new_people int, old_rate double, new_rate double, change double, low double, high double, split_alarm double)")
    con.executemany("insert into readout values (?, ?, ?, ?, ?, ?, ?, ?, ?)", out)
    con.sql(f"copy readout to '{(ROOT / 'data' / 'report' / 'readout.parquet').as_posix()}' (format parquet)")
    lines = ["# Results", "", "Written by `pipeline/check_results.py` from `analysis/queries.sql`.", ""]
    for part in (ROOT / "analysis" / "queries.sql").read_text(encoding="utf-8").split(";\n"):
        if part.strip():
            head, sql = part.strip().split("\n", 1)
            title, *cols = [x.strip() for x in head.removeprefix("--").split("|")]
            lines += [f"## {title}", "", "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols), *("| " + " | ".join("-" if v is None else str(v) for v in r) + " |" for r in con.sql(sql).fetchall()), ""]
    (ROOT / "analysis" / "results.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print("results: analysis/results.md written")
    return int(bad > 0)
