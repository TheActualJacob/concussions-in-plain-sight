#!/usr/bin/env python3
"""
cfb_prepare.py — build the CFB analysis tables in the exact layout prereg/final_run.py expects.

Downloads any missing sportsdataverse espn_cfb_pbp seasons into cache/raw/, then writes:
  cache/cfb_dropbacks.parquet  one row per FBS QB dropback: game_id, season, posteam, passer_player_id,
                               qb_db_idx, team_db_idx, violent, qb_epa, wp, qtr, has_injury_text
  cache/cfb_games.parquet      one row per FBS QB-game: game_id, season, passer_player_id, name, exited,
                               diag_broad, diag_strict, lower_body (labels joined from the Opus run)

Definitions (ported from the NFL spec):
  dropback  = pass attempt or sack with an identified passer, FBS team (>=8 games in season)
  violent   = sack, OR Roughing the Passer, OR Unnecessary Roughness / Targeting assessed on the defense
              (Targeting is CFB's analog of the NFL's Lowering-the-Head foul)
  qb_epa    = ESPN/cfbfastR play EPA for the offense; wp = possession team's win probability before the play
  exited    = QB's last dropback >= 2 team dropbacks before the team's final dropback
  diag      = Opus label (prompt v2) for that starter QB-game, timing this_game or unclear
"""
import os, re, glob, urllib.request
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache"); RAW = os.path.join(CACHE, "raw"); os.makedirs(RAW, exist_ok=True)
SEASONS = range(2014, 2026)
LABELS = os.path.join(CACHE, "cfb_labels_scored_cfb_v2_claude-opus-5-5.parquet")
LOWER = re.compile(r"ankle|knee|\bleg\b|foot|feet|hamstring|\bhip\b|toe|calf|achilles|quad|groin|thigh|shin|\bACL\b|\bMCL\b", re.I)
COLS = ["season", "game_id", "game_play_number", "pos_team_id", "pass_attempt", "sack", "passer_player_id",
        "passer_player_name", "EPA", "wp_before", "period", "penalty_detail", "penalty_side", "text"]

for y in SEASONS:
    fn = os.path.join(RAW, f"play_by_play_{y}.parquet")
    if not os.path.exists(fn):
        print(f"  downloading {y}")
        urllib.request.urlretrieve(
            f"https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_cfb_pbp/play_by_play_{y}.parquet", fn)

dbs = []
for y in SEASONS:
    df = pd.read_parquet(os.path.join(RAW, f"play_by_play_{y}.parquet"), columns=COLS).sort_values(["game_id", "game_play_number"])
    ng = df.groupby("pos_team_id").game_id.nunique()
    db = df[((df.pass_attempt == True) | (df.sack == True)) & df.passer_player_id.notna() & df.pos_team_id.isin(ng[ng >= 8].index)].copy()
    db["passer_player_id"] = db.passer_player_id.astype("int64")
    # ESPN occasionally credits a QB's play to the opposing team; keep only his majority team's dropbacks
    main = (db.groupby(["game_id", "passer_player_id", "pos_team_id"]).size().rename("n").reset_index()
              .sort_values("n").drop_duplicates(["game_id", "passer_player_id"], keep="last"))
    db = db.merge(main[["game_id", "passer_player_id", "pos_team_id"]], on=["game_id", "passer_player_id", "pos_team_id"])
    db = db.sort_values(["game_id", "game_play_number"])
    db["violent"] = ((db.sack == True) | db.penalty_detail.eq("Roughing the Passer") |
                     (db.penalty_detail.isin(["Unnecessary Roughness", "Targeting"]) & db.penalty_side.eq("def"))).astype(int)
    db["team_db_idx"] = db.groupby(["game_id", "pos_team_id"]).cumcount()
    db["qb_db_idx"] = db.groupby(["game_id", "passer_player_id"]).cumcount()
    db["has_injury_text"] = db.text.str.contains("injur", case=False, na=False)
    dbs.append(db.rename(columns={"pos_team_id": "posteam", "EPA": "qb_epa", "wp_before": "wp", "period": "qtr"}))
db = pd.concat(dbs, ignore_index=True)[["game_id", "season", "posteam", "passer_player_id", "passer_player_name", "qb_db_idx",
                                         "team_db_idx", "violent", "qb_epa", "wp", "qtr", "has_injury_text"]]
db = db[db.qb_epa.notna() & db.wp.notna()]
db.to_parquet(os.path.join(CACHE, "cfb_dropbacks.parquet"))

# QB-games (all QBs, starters and backups) with exit flag; labels exist for starters only (others = 0)
t_last = db.groupby(["game_id", "posteam"]).team_db_idx.max().rename("team_last")
g = db.groupby(["game_id", "season", "posteam", "passer_player_id"]).agg(
    name=("passer_player_name", "first"), last_db=("team_db_idx", "max"), n_db=("qb_db_idx", "size")).reset_index()
g = g.join(t_last, on=["game_id", "posteam"])
g["exited"] = (g.last_db <= g.team_last - 2).astype(int)
lab = pd.read_parquet(LABELS)
lab["lower_body"] = (lab.label.eq("other_injury") & lab.timing.isin(["this_game", "unclear"]) &
                     lab.evidence_quote.fillna("").str.contains(LOWER))
lab = lab.drop(columns=["posteam"]).rename(columns={"pos_team_id": "posteam", "pid": "passer_player_id"})[
    ["game_id", "posteam", "passer_player_id", "broad", "strict", "lower_body"]]
g = g.merge(lab, on=["game_id", "posteam", "passer_player_id"], how="left")
for c, new in [("broad", "diag_broad"), ("strict", "diag_strict"), ("lower_body", "lower_body")]:
    g[new] = g[c].fillna(False).astype(int)
g = g.drop(columns=["broad", "strict"])
g.to_parquet(os.path.join(CACHE, "cfb_games.parquet"))
print(f"dropbacks: {len(db):,} | violent: {int(db.violent.sum()):,} ({db.violent.mean():.1%}) | mean qb_epa {db.qb_epa.mean():+.3f}")
print(f"QB-games: {len(g):,} | diag_broad {int(g.diag_broad.sum())} | diag_strict {int(g.diag_strict.sum())} | lower_body {int(g.lower_body.sum())}")
print(db.groupby("season").agg(dropbacks=("qb_epa", "size"), violent_rate=("violent", "mean")).round(3).to_string())
