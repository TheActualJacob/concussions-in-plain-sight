#!/usr/bin/env python3
"""00_fetch.py — download the allowed nflverse release assets (2009-2023 only) into
allpos_extension/data_raw/. Every attempt is logged to logs/fetch_log.csv.
Allowed list is hard-coded; any year outside 2009-2023 raises before a request is made.
Existing files are not re-downloaded (logged as 'cached')."""
import os, csv, datetime, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data_raw")
LOG = os.path.join(ROOT, "logs", "fetch_log.csv")
BASE = "https://github.com/nflverse/nflverse-data/releases/download"

ITEMS = ([("snap_counts", f"snap_counts_{y}.parquet", y) for y in range(2012, 2024)]
         + [("weekly_rosters", f"roster_weekly_{y}.parquet", y) for y in range(2009, 2024)]
         + [("players", "players.parquet", None)]
         + [("ftn_charting", f"ftn_charting_{y}.parquet", y) for y in (2022, 2023)])
for _, _, y in ITEMS:
    assert y is None or 2009 <= y <= 2023, "sealed year in download list"

new = not os.path.exists(LOG)
with open(LOG, "a", newline="") as fh:
    w = csv.writer(fh)
    if new:
        w.writerow(["timestamp_utc", "url", "local_file", "bytes", "status"])
    for tag, fn, _ in ITEMS:
        url, dst = f"{BASE}/{tag}/{fn}", os.path.join(RAW, fn)
        ts = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        if os.path.exists(dst):
            w.writerow([ts, url, fn, os.path.getsize(dst), "cached"]); continue
        try:
            urllib.request.urlretrieve(url, dst + ".part")
            os.replace(dst + ".part", dst)
            w.writerow([ts, url, fn, os.path.getsize(dst), "ok"])
            print("ok", fn, os.path.getsize(dst))
        except Exception as e:  # noqa
            w.writerow([ts, url, fn, 0, f"FAILED: {type(e).__name__}: {e}"])
            print("FAILED", fn, e)
