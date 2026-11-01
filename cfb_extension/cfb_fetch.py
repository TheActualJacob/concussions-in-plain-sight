#!/usr/bin/env python3
"""cfb_fetch.py — fetch ESPN summaries (AP recaps) for every CFB starter QB-game and its team's next game.
Resumable: cached files are skipped. Prints progress every 500 fetches."""
import os, threading
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
from textutil import fetch_summary

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache"); ESPN = os.path.join(CACHE, "espn_cfb"); os.makedirs(ESPN, exist_ok=True)
qg = pd.read_parquet(os.path.join(CACHE, "cfb_qbgames.parquet"))
ids = sorted(set(qg.game_id.astype("int64")) | set(qg.next_game.dropna().astype("int64")))
todo = [e for e in ids if not os.path.exists(os.path.join(ESPN, f"{e}.json"))]
print(f"{len(ids)} summaries needed, {len(todo)} to fetch", flush=True)
n, fails, lock = [0], [0], threading.Lock()
def work(e):
    ok = fetch_summary("college-football", e, ESPN)
    with lock:
        n[0] += 1; fails[0] += ok is None
        if n[0] % 500 == 0: print(f"  {n[0]}/{len(todo)} fetched ({fails[0]} failed)", flush=True)
with ThreadPoolExecutor(3) as ex: list(ex.map(work, todo))
print(f"FETCH DONE: {n[0]} fetched, {fails[0]} failed", flush=True)
