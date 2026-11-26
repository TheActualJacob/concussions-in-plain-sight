#!/usr/bin/env python3
"""A1: re-fetch nflverse raw data for the DEV window only (2009-2023) into
data_raw/nflverse/, from the same release URLs prepare.py uses.
NEVER fetches 2024 or 2025 (program.md §5.4; prereg commitment #3).
Also fetches pbp_participation for 2016-2023 (on-field players per snap; ~25 MB).
Usage: python3 audit/a1_fetch_raw_dev.py"""
import os, sys, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(HERE, "data_raw", "nflverse")
DEV = list(range(2009, 2024))
assert max(DEV) <= 2023, "sealed seasons must never be fetched"
os.makedirs(RAW, exist_ok=True)

for y in DEV:
    for kind, url in [("pbp", f"https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{y}.parquet"),
                      ("injuries", f"https://github.com/nflverse/nflverse-data/releases/download/injuries/injuries_{y}.parquet")]:
        fn = os.path.join(RAW, f"{kind}_{y}.parquet")
        if os.path.exists(fn) and os.path.getsize(fn) > 0:
            continue
        print(f"  downloading {kind} {y}", flush=True)
        urllib.request.urlretrieve(url, fn + ".part")
        os.replace(fn + ".part", fn)
# per-play on-field participation (offense_players), available 2016+; DEV years only
for y in [y for y in DEV if y >= 2016]:
    fn = os.path.join(RAW, f"participation_{y}.parquet")
    if os.path.exists(fn) and os.path.getsize(fn) > 0:
        continue
    print(f"  downloading participation {y}", flush=True)
    urllib.request.urlretrieve(f"https://github.com/nflverse/nflverse-data/releases/download/pbp_participation/pbp_participation_{y}.parquet", fn + ".part")
    os.replace(fn + ".part", fn)
print("done:", sorted(os.listdir(RAW)))
