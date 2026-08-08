#!/usr/bin/env python3
"""E2b: difference-in-differences control for E2.

Routine benching in blowouts removes QBs regardless of hits. The incentive
signature is the EXCESS removal after violent events over the baseline
switch rate after non-violent dropbacks, compared across leverage bands:

  DiD = (P(miss|violent) - P(miss|quiet))_DECIDED - (same)_CLOSE

Positive DiD = hits trigger extra removals mainly when the game no longer
matters -> removal responds to stakes, not just medicine.
"""
import os, math
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db = pd.read_parquet(os.path.join(HERE, "tables", "qb_dropbacks.parquet"))
g = pd.read_parquet(os.path.join(HERE, "tables", "qb_games.parquet"))

db = db.sort_values(["game_id", "posteam", "team_db_idx"]).copy()
grp = db.groupby(["game_id", "posteam"])["passer_player_id"]
db["next1"] = grp.shift(-1)
db["next2"] = grp.shift(-2)
db = db[db["next2"].notna()].copy()  # >=2 subsequent team dropbacks
db["miss_next"] = ((db["passer_player_id"] != db["next1"])
                   & (db["passer_player_id"] != db["next2"])).astype(int)
lev = (db["wp"] - 0.5).abs()
db["band"] = np.where(lev <= 0.20, "CLOSE", np.where(lev > 0.35, "DECIDED", "MID"))
db = db[db["band"] != "MID"]
db = db.merge(g[["game_id", "passer_player_id", "diagnosed"]],
              on=["game_id", "passer_player_id"], how="left")

def did(d, label):
    t = d.pivot_table(index="band", columns="violent", values="miss_next",
                      aggfunc=["mean", "size"])
    if t.shape != (2, 4):
        print(f"\n--- {label}: insufficient cells ---"); return
    pv, pq = t[("mean", 1)], t[("mean", 0)]
    nv, nq = t[("size", 1)], t[("size", 0)]
    print(f"\n--- {label} ---")
    for b in ("CLOSE", "DECIDED"):
        print(f"  {b:8s} quiet {pq[b]:.4f} (n={int(nq[b])})  violent {pv[b]:.4f} (n={int(nv[b])})"
              f"  excess {pv[b]-pq[b]:+.4f}")
    d_dec = pv["DECIDED"] - pq["DECIDED"]
    d_clo = pv["CLOSE"] - pq["CLOSE"]
    var = sum(t[("mean", v)][b] * (1 - t[("mean", v)][b]) / t[("size", v)][b]
              for v in (0, 1) for b in ("CLOSE", "DECIDED"))
    se = math.sqrt(var)
    z = (d_dec - d_clo) / se
    p = math.erfc(abs(z) / math.sqrt(2))
    print(f"  DiD (excess_DECIDED - excess_CLOSE) = {d_dec-d_clo:+.4f}  z={z:.2f}  p~{p:.4f}")

print("=== E2b: DiD of removal vs leverage, dev 2009-2023 ===")
did(db, "ALL QB dropbacks")
did(db[db["qtr"] <= 3], "quarters 1-3 only")
did(db[db["diagnosed"] == 1], "DIAGNOSED games")
did(db[(db["diagnosed"] == 1) & (db["qtr"] <= 3)], "DIAGNOSED games, quarters 1-3")
