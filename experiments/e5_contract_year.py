#!/usr/bin/env python3
"""E5: does staying in after violent hits respond to contract status?

Contract year = final season of the player's active contract (OTC via
nflverse; active contract for season S = latest year_signed <= S covering S).
Prediction if players/teams respond to individual stakes: lower removal
probability after violent events in contract years, beyond the quiet-snap
baseline.
"""
import os, math
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db = pd.read_parquet(os.path.join(HERE, "tables", "qb_dropbacks.parquet"))
g = pd.read_parquet(os.path.join(HERE, "tables", "qb_games.parquet"))
c = pd.read_parquet(os.path.join(HERE, "data_raw", "nflverse", "contracts.parquet"))

c = c[c["gsis_id"].notna() & c["years"].notna() & (c["years"] > 0)].copy()
c["final_year"] = c["year_signed"] + c["years"] - 1

def contract_year_flag(pid, season):
    rows = ctr.get(pid)
    if rows is None:
        return np.nan
    active = [r for r in rows if r[0] <= season <= r[1]]
    if not active:
        return np.nan
    a = max(active, key=lambda r: r[0])  # latest signing covering S
    return float(season == a[1])

ctr = {}
for pid, grp in c.groupby("gsis_id"):
    ctr[pid] = list(zip(grp["year_signed"], grp["final_year"]))

# event table as in E2b
db = db.sort_values(["game_id", "posteam", "team_db_idx"]).copy()
grp = db.groupby(["game_id", "posteam"])["passer_player_id"]
db["next1"], db["next2"] = grp.shift(-1), grp.shift(-2)
db = db[db["next2"].notna()].copy()
db["miss_next"] = ((db["passer_player_id"] != db["next1"])
                   & (db["passer_player_id"] != db["next2"])).astype(int)
lev = (db["wp"] - 0.5).abs()
db["band"] = np.where(lev <= 0.20, "CLOSE", np.where(lev > 0.35, "DECIDED", "MID"))
db = db[db["band"] != "MID"]

pairs = db[["passer_player_id", "season"]].drop_duplicates()
pairs["cy"] = [contract_year_flag(p, s) for p, s in zip(pairs["passer_player_id"], pairs["season"])]
db = db.merge(pairs, on=["passer_player_id", "season"], how="left")
known = db[db["cy"].notna()].copy()
print(f"=== E5: contract-year (dev; QB-seasons with contract match: "
      f"{pairs['cy'].notna().mean():.1%} of {len(pairs)}) ===")

def cell(d):
    return d["miss_next"].mean(), len(d)

for band in ("CLOSE", "DECIDED"):
    print(f"\n--- band {band} ---")
    rates = {}
    for cy in (0.0, 1.0):
        for v in (0, 1):
            r, n = cell(known[(known["band"] == band) & (known["cy"] == cy) & (known["violent"] == v)])
            rates[(cy, v)] = (r, n)
            print(f"  cy={int(cy)} violent={v}: miss_next={r:.4f} (n={n})")
    exc0 = rates[(0.0, 1)][0] - rates[(0.0, 0)][0]
    exc1 = rates[(1.0, 1)][0] - rates[(1.0, 0)][0]
    var = sum(rates[k][0] * (1 - rates[k][0]) / rates[k][1] for k in rates)
    z = (exc1 - exc0) / math.sqrt(var)
    print(f"  excess removal: non-CY {exc0:+.4f}  CY {exc1:+.4f}  "
          f"DiD(CY - nonCY) {exc1-exc0:+.4f}  z={z:.2f}  p~{math.erfc(abs(z)/math.sqrt(2)):.4f}")

# diagnosed games: finished-game share by contract year
qg = g.merge(pairs, on=["passer_player_id", "season"], how="left")
dqg = qg[(qg["diagnosed"] == 1) & qg["cy"].notna()]
print("\n--- diagnosed QB-games: finished-game share by contract year ---")
t = dqg.groupby("cy").agg(n=("exited", "size"), finished_share=("exited", lambda x: 1 - x.mean()))
print(t.round(3).to_string())
