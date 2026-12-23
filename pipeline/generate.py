"""Write the files that the apps and the billing system would send, with the usual mess.

plays    JSON lines, one file for each upload day. Times are in UTC. Phones without data send plays up to 5 days late, some
         plays arrive twice, staff test accounts are mixed in, and from June the app sends milliseconds in place of minutes
billing  one line for each customer: joined, cancelled, app
test     who was put in which group (from the server), and what the apps reported seeing
"""
import gzip
import json
import shutil
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

import world

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"


def main():
    shutil.rmtree(ROOT / "data", ignore_errors=True)
    RAW.mkdir(parents=True)
    p = world.people()
    x, titles = world.plays(p)
    rng = np.random.default_rng(world.SEED + 2)
    n = len(x)
    staff = pd.DataFrame(dict(u=-1, title="Premier matches", episode=1, day=rng.integers(0, world.DAYS, 4_000), minutes=1, minute_of_day=rng.integers(300, 1400, 4_000)))
    x["play"] = np.arange(n)
    staff["play"] = np.arange(n, n + len(staff))
    e = pd.concat([x[["play", "u", "title", "episode", "day", "minutes", "minute_of_day"]], staff], ignore_index=True)
    e["user"] = np.where(e.u < 0, "staff_" + (e.play % 7).astype(str), (e.u + 100_001).astype(str))
    e["device"] = np.where(e.u < 0, "Web", p.device.to_numpy()[e.u.clip(lower=0)])
    late = (e.device == "Phone") & (rng.random(len(e)) < .06)
    e["sent"] = np.minimum(e.day + np.where(late, rng.integers(1, 6, len(e)), 0), world.DAYS - 1)
    again = e.sample(frac=.012, random_state=5)
    again["sent"] = np.minimum(again.sent + rng.integers(0, 2, len(again)), world.DAYS - 1)
    e = pd.concat([e, again], ignore_index=True)
    e["started_at"] = world.DAY0.astype("datetime64[s]") + (e.day * 86_400 + e.minute_of_day * 60 - 7_200).to_numpy().astype("timedelta64[s]")
    con = duckdb.connect()
    con.sql("set preserve_insertion_order = true")
    con.register("unsorted", e)
    con.sql("create table e as from unsorted order by sent, play, minutes")      # each day is then one quick read
    for d in range(world.DAYS):
        f = RAW / f"plays/upload_date={world.DAY0 + d}"
        f.mkdir(parents=True)
        amount = "minutes" if d < 151 else "minutes * 60000 as watched_ms"
        con.sql(f"""copy (select 'p' || play as play_id, user as user_id, title, episode, strftime(started_at, '%Y-%m-%dT%H:%M:%SZ') as started_at, {amount}, device
            from e where sent = {d}) to '{(f / "plays.json.gz").as_posix()}' (format json, compression gzip)""")
    day = lambda c: np.where(c < world.DAYS, (world.DAY0 + np.minimum(c, 400).astype("timedelta64[D]")).astype(str), "")
    pd.DataFrame(dict(user_id=p.user, joined=day(p.joined.to_numpy()), cancelled=day(p.end.to_numpy()), app=p.device)).to_csv(RAW / "customers.csv", index=False, lineterminator="\n")
    con.register("t", titles)
    con.sql(f"copy (select title, kind, episodes, length from t) to '{(RAW / 'titles.csv').as_posix()}' (header)")
    on = p[(p.joined < world.TEST[0]) & (p.end >= world.TEST[0])]
    pd.DataFrame(dict(user_id=on.user, version=np.where(on.group == 1, "new", "old"))).to_csv(RAW / "test_groups.csv", index=False, lineterminator="\n")
    seen = on[~((on.group == 1) & on.crash)]
    pd.DataFrame(dict(user_id=seen.user, version=np.where(seen.group == 1, "new", "old"))).to_csv(RAW / "test_seen.csv", index=False, lineterminator="\n")
    old, new = world.test_effect()
    truth = dict(plays=n, minutes=int(x.minutes.sum()), customers=len(p), cancelled=int((p.end < world.DAYS).sum()), old=old, new=new)
    (ROOT / "data" / "truth.json").write_text(json.dumps(truth, indent=1))
    print(f"generate: {world.DAYS} upload days, {len(e):,} plays with repeats, {sum(f.stat().st_size for f in RAW.rglob('*') if f.is_file()) / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
