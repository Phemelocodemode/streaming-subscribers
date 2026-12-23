"""Run everything: python run.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "pipeline"))
import check_results
import generate
import lake

if __name__ == "__main__":
    generate.main()
    server = None if lake.REAL else lake.practice()
    try:
        s3, con = lake.connect()
        for until in ("2026-08-31", "2026-11-30", "2026-11-30"):      # first load, the rest, and once more to show that nothing doubles
            lake.load(s3, con, until)
        lake.gold(s3, con)
        bad = check_results.main(s3, con)
    finally:
        if server:
            server.stop()
    sys.exit(bad)
