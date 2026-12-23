"""Move the files into S3 and build the layers there.

raw/      the files as they came, one folder for each upload day
silver/   clean plays, one Parquet file for each day that people watched
gold/     small tables with the answers

It runs on a practice S3 (moto) on this computer. For the real one, set S3_ENDPOINT=aws and S3_BUCKET, and sign in to AWS the usual way.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import boto3
import duckdb

ROOT = Path(__file__).resolve().parent.parent
RAW, SQL = ROOT / "data" / "raw", ROOT / "sql"
BUCKET = os.environ.get("S3_BUCKET", "streaming-practice")
REGION, PORT = "af-south-1", 5055
REAL = os.environ.get("S3_ENDPOINT") == "aws"


def practice():
    from moto.server import ThreadedMotoServer
    import logging
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    server = ThreadedMotoServer(ip_address="127.0.0.1", port=PORT, verbose=False)
    server.start()
    return server


def connect():
    if REAL:
        s3 = boto3.client("s3")
        secret = "type s3, provider credential_chain"
    else:
        s3 = boto3.client("s3", endpoint_url=f"http://127.0.0.1:{PORT}", aws_access_key_id="practice", aws_secret_access_key="practice", region_name=REGION)
        s3.create_bucket(Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": REGION})
        secret = f"type s3, key_id 'practice', secret 'practice', region '{REGION}', endpoint '127.0.0.1:{PORT}', url_style 'path', use_ssl false"
    con = duckdb.connect()
    con.sql("install httpfs")
    con.sql("load httpfs")
    con.sql(f"create secret ({secret})")
    con.sql("set memory_limit = '1500MB'")
    return s3, con


def keys(s3, prefix):
    return {o["Key"] for page in s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix=prefix) for o in page.get("Contents", [])}


def load(s3, con, until):
    """Upload what S3 doesn't have yet, then rebuild only the days that the new files touch."""
    there = keys(s3, "raw/")
    files = {f"raw/{f.relative_to(RAW).as_posix()}": f for f in RAW.glob("plays/*/*.gz") if f.parent.name.split("=")[1] <= until}
    new = sorted(set(files) - there)
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda k: s3.upload_file(str(files[k]), BUCKET, k), new))
    for f in RAW.glob("*.csv"):
        s3.upload_file(str(f), BUCKET, f"raw/{f.name}")
    if not new:
        print("load: nothing new")
        return 0
    url = lambda ks: "[" + ", ".join(f"'s3://{BUCKET}/{k}'" for k in ks) + "]"
    sql = (SQL / "silver_plays.sql").read_text(encoding="utf-8")
    con.sql(f"create or replace temp table fresh as {sql.replace('$FILES', url(new))}")
    days = [str(d) for d, in con.sql("select distinct play_date from fresh order by 1").fetchall()]
    old = sorted(keys(s3, "silver/plays/") & {f"silver/plays/play_date={d}/plays.parquet" for d in days})
    if old:                                                 # late plays go into days that are already there
        con.sql(f"insert into fresh by name select * from read_parquet({url(old)}, hive_partitioning = true)")
    con.sql("create or replace table days as select * from fresh qualify row_number() over (partition by play_id order by minutes desc) = 1 order by play_date, play_id")

    def write(d):
        con.cursor().sql(f"copy (select * exclude (play_date) from days where play_date = '{d}' order by play_id) to 's3://{BUCKET}/silver/plays/play_date={d}/plays.parquet' (format parquet, compression zstd)")
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(write, days))
    print(f"load: {len(new)} new files, {len(days)} days written, {len(old)} of them had to be opened again for late plays")
    return len(new)


def gold(s3, con):
    con.sql(f"create or replace temp view plays as from read_parquet('s3://{BUCKET}/silver/plays/*/*.parquet', hive_partitioning = true)")
    for t in ("customers", "titles", "test_groups", "test_seen"):
        con.sql(f"create or replace temp table {t} as from read_csv('s3://{BUCKET}/raw/{t}.csv', header = true)")
    out = ROOT / "data" / "report"
    out.mkdir(exist_ok=True)
    for f in sorted(SQL.glob("gold_*.sql")):
        name = f.stem.split("_", 2)[2]
        con.sql(f"create or replace temp table {name} as {f.read_text(encoding='utf-8')}")
        con.sql(f"copy {name} to 's3://{BUCKET}/gold/{name}.parquet' (format parquet)")
        s3.download_file(BUCKET, f"gold/{name}.parquet", str(out / f"{name}.parquet"))
        print(f"gold {name}: {con.sql(f'select count(*) from {name}').fetchall()[0][0]:,} rows")
