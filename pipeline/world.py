"""A made-up South African streaming service, January to November 2026. Nobody and nothing in here is real.

Built into it, for the pipeline to find:
  1. Football brings the most new subscribers, and loses most of them when the season stops in June.
  2. Every series loses viewers, but two have one episode where far more people stop.
  3. A test of a new home page (September and October) helps people who watch series, does nothing for football fans, and
     crashes on an old TV app. The app of a person whose TV crashed never reports that they were in the test.
"""
import numpy as np
import pandas as pd

SEED = 9109
N = 45_000
DAY0, DAYS = np.datetime64("2026-01-01"), 334
TEST = (243, 304)                                           # 1 September up to 1 November
KINDS = ["Football", "Local drama", "Reality", "Movies", "Kids", "Foreign series"]
SHARE = [.31, .18, .14, .16, .08, .13]
LEAVE = [.07, .05, .085, .13, .04, .10]                     # chance to cancel at each monthly renewal
PRICE = 99
SERIES = {"Local drama": ["Karoo Secrets", "The Ninth Floor", "Mama Thandi's House", "Goldfields"], "Reality": ["Braai Wars", "Love on the N1", "Flip My Shack"],
          "Kids": ["Zuki the Meerkat", "Rocket Rusks"], "Foreign series": ["Cold Harbour", "Station Twelve", "The Lisbon Job"]}
SLOW = {("Karoo Secrets", 1): .34, ("Cold Harbour", 4): .38}
FILMS = [f"Film {i:02d}" for i in range(1, 25)]


def people(arm=None):
    """arm: None for the real test, 0 or 1 to put everyone in the old or the new page. The luck stays the same."""
    rng = np.random.default_rng(SEED)
    kind = rng.choice(6, N, p=SHARE)
    joined = np.sort(rng.choice(243, N, p=(lambda w: w / w.sum())(1 + .5 * np.sin(np.arange(243) / 243 * 6.28) + .25 * (np.arange(243) % 7 > 4))))
    device = rng.choice(["Phone", "Smart TV", "Old TV app", "Web"], N, p=[.42, .30, .16, .12])
    group = rng.integers(0, 2, N)
    side = group if arm is None else np.full(N, arm)
    crash = (device == "Old TV app") & (rng.random(N) < .55)
    luck = rng.random((N, 12))
    end = np.full(N, 9999)
    for k in range(1, 12):
        day = joined + 30 * k
        month = (DAY0 + np.minimum(day, 400).astype("timedelta64[D]")).astype("datetime64[M]").astype(int) % 12 + 1
        h = np.array(LEAVE)[kind] * (1.4 if k == 1 else 1)
        h = np.where((kind == 0) & np.isin(month, (6, 7)), .33, h)
        new = (side == 1) & (day >= TEST[0]) & (day < TEST[1])
        h = np.where(new & (kind != 0), h * .74, h)
        h = np.where(new & crash, h * 2.1, h)
        end = np.where((end == 9999) & (day < DAYS) & (luck[:, k] < h), day, end)
    return pd.DataFrame(dict(user=np.arange(N) + 100_001, kind=kind, joined=joined, device=device, group=group, crash=crash, end=end))


def test_effect():
    """The true answer: the same people in both versions."""
    out = []
    for arm in (0, 1):
        p = people(arm)
        q = people()
        on = (q.joined < TEST[0]) & (q.end >= TEST[0])
        out.append(float((p[on].end < TEST[1]).mean()))
    return out


def plays(p):
    rng = np.random.default_rng(SEED + 1)
    titles = [("Football", "Premier matches", 60, 95)] + [(k, s, 10, 46 if k != "Kids" else 22) for k, v in SERIES.items() for s in v] + [("Movies", f, 1, 104) for f in FILMS]
    t = pd.DataFrame(titles, columns=["kind", "title", "episodes", "length"])
    stay = np.minimum(p.end, DAYS).to_numpy() - p.joined.to_numpy()
    starts = rng.poisson(stay / 30 * 3.3) + 1
    u = np.repeat(np.arange(len(p)), starts)
    first = np.r_[True, u[1:] != u[:-1]]                    # the first thing they play is what they joined for
    own = first | (rng.random(len(u)) < .55)
    k = np.where(own, p.kind.to_numpy()[u], rng.choice(6, len(u), p=[.12, .24, .18, .24, .06, .16]))
    pick = np.zeros(len(u), int)
    for i, name in enumerate(KINDS):
        ids = np.flatnonzero(t.kind == name)
        pick[k == i] = rng.choice(ids, (k == i).sum())
    s = pd.DataFrame(dict(u=u, t=pick, at=p.joined.to_numpy()[u] + np.where(first, 0, rng.random(len(u)) * stay[u])))
    s = s.sort_values(["u", "at"]).drop_duplicates(["u", "t"])
    eps = t.episodes.to_numpy()[s.t]
    last = np.ones(len(s), int)
    going = np.ones(len(s), bool)
    title = t.title.to_numpy()[s.t]
    for e in range(1, 10):
        stop = np.full(len(s), .065 if e > 1 else .12)
        for (name, ep), v in SLOW.items():
            stop[(title == name) & (ep == e)] = v
        going &= rng.random(len(s)) >= stop
        last = np.where(going, e + 1, last)
    last = np.where(eps == 1, 1, np.where(eps == 60, rng.poisson(5, len(s)) + 1, last))
    i = np.repeat(np.arange(len(s)), last)
    ep = np.arange(len(i)) - np.repeat(np.cumsum(last) - last, last) + 1
    gap = np.where(eps[i] == 60, 7, np.repeat(rng.choice([1, 2, 4], len(s), p=[.45, .35, .2]), last))
    x = pd.DataFrame(dict(u=s.u.to_numpy()[i], t=s.t.to_numpy()[i], episode=ep, day=np.floor(s["at"].to_numpy()[i]).astype(int) + (ep - 1) * gap))
    off = (x.t == 0) & (x.day >= 151) & (x.day < 212)       # no football in June and July
    x = x[~off & (x.day < np.minimum(p.end, DAYS).to_numpy()[x.u])]
    done = np.where(ep[x.index] == last[i][x.index], rng.uniform(.1, 1, len(x)), rng.uniform(.93, 1, len(x)))
    x["minutes"] = np.maximum(1, np.round(done * t.length.to_numpy()[x.t])).astype(int)
    x["minute_of_day"] = np.clip(rng.normal(20 * 60 + 10, 95, len(x)), 300, 1410).astype(int)
    x["title"], x["kind"] = t.title.to_numpy()[x.t], t.kind.to_numpy()[x.t]
    return x, t


if __name__ == "__main__":
    p = people()
    x, t = plays(p)
    print(len(x), "plays"); print(p.assign(still=lambda d: d.end - d.joined > 180)[p.joined < 150].groupby("kind").still.mean().round(2).tolist())
    on = p[(p.joined < TEST[0]) & (p.end >= TEST[0])].assign(left=lambda d: d.end < TEST[1])
    print("in test", len(on), on.groupby("group").left.agg(["mean", "size"]).round(4).values.tolist(), "true", test_effect())
    seen = on[~((on.group == 1) & on.crash)]
    print("seen", seen.groupby("group").left.agg(["mean", "size"]).round(4).values.tolist())
