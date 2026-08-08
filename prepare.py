#!/usr/bin/env python3
"""
prepare.py — FIXED data preparation for "Concussions in Plain Sight".

DO NOT EDIT after 2026-08-07 harness freeze. Experiments read the tables this
script writes; they never touch raw data directly.

Windows:
  DEV window:    2009–2023 (all experimentation happens here)
  SEALED window: 2024–2025 (never built unless UNSEAL_FINAL=I_UNDERSTAND;
                 one pre-registered run only, per program.md)

Outputs (in tables/):
  qb_dropbacks.parquet   one row per QB dropback (pass attempt or sack),
                         with EPA, hit flags, penalty flags, WP, game context
  conc_episodes.parquet  deduplicated concussion episodes, all positions
  qb_games.parquet       one row per QB-game with dropback/hit/exit summary

Key definitions (frozen):
  dropback        = qb_dropback==1 play with an identified QB id
  violent event   = sack, OR qb_hit play with a roughing-the-passer /
                    unnecessary-roughness / lowering-the-head penalty on defense
  concussion episode = consecutive concussion-flagged weekly listings for a
                    player-season, collapsed (gap > 2 weeks starts new episode)
  diagnosed game  = QB-game in week G where that QB has an episode starting in
                    week G or G+1 of the same season
  exited          = QB's last dropback occurs >=2 team dropbacks before the
                    team's final dropback of the game (backup took over)
"""
import os, sys, glob
import pandas as pd
import numpy as np
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "data_raw", "nflverse")
TAB = os.path.join(HERE, "tables")
DEV_SEASONS = list(range(2009, 2024))
SEALED_SEASONS = [2024, 2025]

seasons = list(DEV_SEASONS)
if os.environ.get("UNSEAL_FINAL") == "I_UNDERSTAND":
    print("!! LOCKBOX UNSEALED — building sealed seasons 2024-2025 !!")
    seasons += SEALED_SEASONS

os.makedirs(RAW, exist_ok=True)

def fetch(kind, year):
    fn = os.path.join(RAW, f"{'pbp' if kind=='pbp' else 'injuries'}_{year}.parquet")
    if os.path.exists(fn):
        return fn
    url = (f"https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{year}.parquet"
           if kind == "pbp" else
           f"https://github.com/nflverse/nflverse-data/releases/download/injuries/injuries_{year}.parquet")
    print(f"  downloading {kind} {year}")
    urllib.request.urlretrieve(url, fn)
    return fn

# ---------------- injuries -> episodes ----------------
inj = pd.concat([pd.read_parquet(fetch("inj", y)) for y in seasons])
m = (inj["report_primary_injury"].str.contains("oncussion", na=False)
     | inj["report_secondary_injury"].str.contains("oncussion", na=False)
     | inj["practice_primary_injury"].str.contains("oncussion", na=False))
conc = inj[m].sort_values(["gsis_id", "season", "week"]).copy()
conc["gap"] = conc.groupby(["gsis_id", "season"])["week"].diff().fillna(99)
conc["episode_id"] = (conc["gap"] > 2).cumsum()
ep = (conc.groupby("episode_id")
      .agg(gsis_id=("gsis_id", "first"), season=("season", "first"),
           start_week=("week", "first"), end_week=("week", "max"),
           position=("position", "first"), full_name=("full_name", "first"),
           team=("team", "first"), n_weeks=("week", "nunique"),
           first_report_status=("report_status", "first")))
ep.to_parquet(os.path.join(TAB, "conc_episodes.parquet"))
print(f"episodes: {len(ep)} ({(ep['position']=='QB').sum()} QB) across seasons {min(seasons)}-{max(seasons)}")

# ---------------- pbp -> qb dropbacks ----------------
COLS = ["game_id", "season", "week", "game_date", "home_team", "away_team", "posteam",
        "defteam", "play_id", "qtr", "quarter_seconds_remaining", "game_seconds_remaining",
        "score_differential", "wp", "vegas_wp", "qb_dropback", "pass_attempt", "sack",
        "qb_hit", "qb_scramble", "epa", "qb_epa", "cpoe", "passer_player_id",
        "passer_player_name", "penalty", "penalty_type", "penalty_team", "desc"]
frames = []
for y in seasons:
    df = pd.read_parquet(fetch("pbp", y), columns=COLS)
    frames.append(df)
pbp = pd.concat(frames, ignore_index=True)

db = pbp[(pbp["qb_dropback"] == 1) & pbp["passer_player_id"].notna()].copy()
viol_pen = db["penalty_type"].fillna("").str.contains(
    "Roughing the Passer|Unnecessary Roughness|Lowering the Head", case=False)
pen_on_def = db["penalty_team"] == db["defteam"]
db["violent"] = ((db["sack"] == 1) | ((db["qb_hit"] == 1) & viol_pen & pen_on_def)).astype(int)
db["hit_any"] = ((db["qb_hit"] == 1) | (db["sack"] == 1)).astype(int)
db["rough_pen"] = (viol_pen & pen_on_def).astype(int)
db = db.sort_values(["game_id", "play_id"])
db["team_db_idx"] = db.groupby(["game_id", "posteam"]).cumcount()
db["qb_db_idx"] = db.groupby(["game_id", "passer_player_id"]).cumcount()
db.to_parquet(os.path.join(TAB, "qb_dropbacks.parquet"))
print(f"dropbacks: {len(db)}  (hits {int(db['hit_any'].sum())}, violent {int(db['violent'].sum())}, rough-pen {int(db['rough_pen'].sum())})")

# ---------------- qb-game summary ----------------
g = (db.groupby(["game_id", "season", "week", "posteam", "passer_player_id", "passer_player_name"])
     .agg(n_db=("play_id", "size"), n_hit=("hit_any", "sum"), n_violent=("violent", "sum"),
          n_rough=("rough_pen", "sum"), epa_db=("qb_epa", "mean"),
          first_db=("team_db_idx", "min"), last_db=("team_db_idx", "max"))
     .reset_index())
team_last = db.groupby(["game_id", "posteam"])["team_db_idx"].max().rename("team_last_db")
g = g.merge(team_last, on=["game_id", "posteam"])
g["exited"] = (g["team_last_db"] - g["last_db"] >= 2).astype(int)

qb_ep = ep[ep["position"] == "QB"][["gsis_id", "season", "start_week"]].copy()
qb_ep["diag"] = 1
for off in (0, 1):  # episode starting week G or G+1 attributes to game week G
    g = g.merge(qb_ep.assign(week=qb_ep["start_week"] - off)[["gsis_id", "season", "week", "diag"]]
                .rename(columns={"diag": f"diag_off{off}"}),
                left_on=["passer_player_id", "season", "week"],
                right_on=["gsis_id", "season", "week"], how="left").drop(columns="gsis_id")
g["diagnosed"] = (g[["diag_off0", "diag_off1"]].fillna(0).max(axis=1)).astype(int)
g = g.drop(columns=["diag_off0", "diag_off1"])
g.to_parquet(os.path.join(TAB, "qb_games.parquet"))
print(f"qb-games: {len(g)}  (diagnosed {int(g['diagnosed'].sum())}, exited {int(g['exited'].sum())})")
print("prepare.py done.")
