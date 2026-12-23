# Streaming subscribers: who stays, where they stop watching, and an A/B test that fooled its first report

A data lake on S3 and a Power BI report for a made-up South African streaming service: 45,000 customers and 1.7 million plays,
January to November 2026. Built with Python, **AWS S3** (boto3), **DuckDB SQL**, Parquet and **Power BI**.

**The data is synthetic.** `pipeline/world.py` invents every customer, show and play. No real service is involved. Built with AI
assistance (Claude Code).

**It runs on a practice S3** ([moto](https://github.com/getmoto/moto)) on your own computer, so it's free and needs no AWS
account. The code uses the same S3 calls as the real one, but it hasn't run on a real AWS account yet.

![Power BI: a cinema where every red seat is a customer who stayed](docs/report-page-1.png)

## The main findings

**1. Football brings people in, and local drama keeps them.** Football brings the most new customers, but after six months 33 of
100 are left, and 68% of those who left did it in June or July, when the season stops. Of people who joined for local drama,
72 of 100 are still there.

**2. One episode costs a series a third of the people who would have finished it.** A normal middle episode loses 7%. Episode 4 of *Cold Harbour* loses
39%, and only 32 of 100 viewers finish it, against 49 for most series.

**3. The new home page works, but only half as well as the first report said.** The app's own report said that cancellations fell
by 3.1 points. Counting everyone in the test, it's **1.7 points** (likely between 0.9 and 2.5), and the true answer is 1.8. The
new page crashed on an old TV app. Those people cancelled more, and their app never reported them, so nobody counted them.

All results: [analysis/results.md](analysis/results.md). The questions in SQL: [analysis/queries.sql](analysis/queries.sql)

## How it works

```
334 daily files -> S3 raw/ -> S3 silver/ (one Parquet file for each day) -> S3 gold/ (the answers) -> Power BI
```

| Part | What it does |
|---|---|
| `pipeline/generate.py` | Writes the files with the usual mess: plays sent twice or days late, UTC times, staff accounts, and an app update that swaps minutes for milliseconds |
| `pipeline/lake.py` | Uploads only new files, then rebuilds only the days they touch. Late plays go into the day that they belong to, and a second run changes nothing |
| `sql/gold_*.sql` | The three answers |
| `pipeline/check_results.py` | Compares the answers with what the generator knows |

The part worth a look is the test in [`gold_4_test.sql`](sql/gold_4_test.sql) and
[`check_results.py`](pipeline/check_results.py). Before reading a result, it checks that a 50/50 split really is 50/50. The app's
report had 14,240 people on one side and 12,622 on the other. A fair split lands that far apart far less than once in a thousand
tests, so people had to be missing.

## The Power BI report

[`powerbi/StreamingSubscribers.pbip`](powerbi/) has three pages. The cinema, film strip and tickets are drawn by DAX measures,
with no custom visuals.

![Power BI: a film strip shows where people stop watching](docs/report-page-2.png)
![Power BI: two tickets, the first report and the real answer](docs/report-page-3.png)

## Limits

- I wrote the data generator, so the patterns are cleaner than in real life.
- What people joined for is a guess: the first thing they played.
- The effect on football fans is too small to call. It lies between 0.7 points fewer and 3.1 points more cancellations.

## Run it

Tested with Python 3.13 on Windows and Linux. It takes about a minute.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

To open the report, set the `DataFolder` parameter in Power BI to the full path of your `data\report` folder.
