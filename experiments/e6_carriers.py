#!/usr/bin/env python3
"""E6: non-QB extension — ball carriers (RB/WR/TE) on touches.

Builds a touch table from raw pbp (leg-2 addendum table, logged in NOTES):
touch = rush attempt or completed reception. Exit proxy = no further touch
while the team runs >=5 more scrimmage plays.

Analyses:
  1. descriptive: diagnosed carrier-games -> finished-game share (analogue
     of the 41/109 QB headline)
  2. leverage DiD on exit-after-touch, violent touches (defensive
     UR/lowering-head/horse-collar/blindside penalty) vs quiet, in diagnosed
     vs all games
"""
import os, math, glob
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(HERE, "data_raw", "nflverse")
TOUCH_TAB = os.path.join(HERE, "tables", "touches.parquet")

if not os.path.exists(TOUCH_TAB):
    COLS = ["game_id", "season", "week", "posteam", "defteam", "play_id", "qtr", "wp",
            "rusher_player_id", "receiver_player_id", "complete_pass", "rush_attempt",
            "penalty", "penalty_type", "penalty_team", "desc", "play_type"]
    frames = []
    for y in range(2009, 2024):
        frames.append(pd.read_parquet(os.path.join(RAW, f"pbp_{y}.parquet"), columns=COLS))
    pbp = pd.concat(frames, ignore_index=True)
    scrim = pbp[pbp["play_type"].isin(["run", "pass"])].copy()
    scrim = scrim.sort_values(["game_id", "posteam", "play_id"])
    scrim["team_play_idx"] = scrim.groupby(["game_id", "posteam"]).cumcount()
    team_last = scrim.groupby(["game_id", "posteam"])["team_play_idx"].max().rename("team_last")
    scrim = scrim.merge(team_last, on=["game_id", "posteam"])
    is_rush = (scrim["rush_attempt"] == 1) & scrim["rusher_player_id"].notna()
    is_catch = (scrim["complete_pass"] == 1) & scrim["receiver_player_id"].notna()
    t = scrim[is_rush | is_catch].copy()
    t["carrier"] = np.where(t["rush_attempt"] == 1, t["rusher_player_id"], t["receiver_player_id"])
    viol = t["penalty_type"].fillna("").str.contains(
        "Unnecessary Roughness|Lowering the Head|Horse Collar|Blindside", case=False)
    t["violent"] = (viol & (t["penalty_team"] == t["defteam"])).astype(int)
    t.to_parquet(TOUCH_TAB)
t = pd.read_parquet(TOUCH_TAB)

ep = pd.read_parquet(os.path.join(HERE, "tables", "conc_episodes.parquet"))
cep = ep[ep["position"].isin(["RB", "WR", "TE"])]
diag_keys = set()
for _, r in cep.iterrows():
    for off in (0, 1):
        diag_keys.add((r["gsis_id"], r["season"], r["start_week"] - off))

t = t.sort_values(["game_id", "carrier", "play_id"])
t["touch_idx"] = t.groupby(["game_id", "carrier"]).cumcount()
last_touch = t.groupby(["game_id", "carrier"]).agg(
    last_pos=("team_play_idx", "max"), team_last=("team_last", "max"),
    season=("season", "first"), week=("week", "first"), n_touch=("play_id", "size")).reset_index()
last_touch["exited"] = (last_touch["team_last"] - last_touch["last_pos"] >= 5).astype(int)
last_touch["diagnosed"] = [int((c, s, w) in diag_keys) for c, s, w in
                           zip(last_touch["carrier"], last_touch["season"], last_touch["week"])]

dg = last_touch[(last_touch["diagnosed"] == 1) & (last_touch["n_touch"] >= 2)]
print("=== E6: ball carriers (RB/WR/TE), dev 2009-2023 ===")
print(f"diagnosed carrier-games (>=2 touches): {len(dg)}")
print(f"finished game (exit proxy = 0): {int((dg['exited']==0).sum())} "
      f"({(dg['exited']==0).mean():.1%})")

# leverage DiD on per-touch exit
t = t.merge(last_touch[["game_id", "carrier", "diagnosed"]], on=["game_id", "carrier"])
t["is_last"] = (t.groupby(["game_id", "carrier"])["touch_idx"].transform("max") == t["touch_idx"])
t["exit_after"] = (t["is_last"] & ((t["team_last"] - t["team_play_idx"]) >= 5)).astype(int)
t = t[(t["team_last"] - t["team_play_idx"]) >= 5]  # room to observe an exit
lev = (t["wp"] - 0.5).abs()
t["band"] = np.where(lev <= 0.20, "CLOSE", np.where(lev > 0.35, "DECIDED", "MID"))
t = t[t["band"] != "MID"]

def did(d, label):
    out = {}
    for b in ("CLOSE", "DECIDED"):
        for v in (0, 1):
            dd = d[(d["band"] == b) & (d["violent"] == v)]
            out[(b, v)] = (dd["exit_after"].mean(), len(dd))
    print(f"\n--- {label} ---")
    for b in ("CLOSE", "DECIDED"):
        q, vv = out[(b, 0)], out[(b, 1)]
        print(f"  {b:8s} quiet {q[0]:.4f} (n={q[1]})  violent {vv[0]:.4f} (n={vv[1]})"
              f"  excess {vv[0]-q[0]:+.4f}")
    dd = (out[("DECIDED", 1)][0] - out[("DECIDED", 0)][0]) - (out[("CLOSE", 1)][0] - out[("CLOSE", 0)][0])
    var = sum(p * (1 - p) / n for p, n in out.values() if n > 0)
    z = dd / math.sqrt(var)
    print(f"  DiD = {dd:+.4f}  z={z:.2f}  p~{math.erfc(abs(z)/math.sqrt(2)):.4f}")

did(t, "ALL carrier touches")
did(t[t["qtr"] <= 3], "quarters 1-3")
did(t[t["diagnosed"] == 1], "DIAGNOSED carrier-games")
did(t[(t["diagnosed"] == 1) & (t["qtr"] <= 3)], "DIAGNOSED, quarters 1-3")
