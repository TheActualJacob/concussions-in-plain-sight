#!/usr/bin/env python3
"""A1b: does the re-fetched raw data reproduce the frozen tables/ for DEV?
nflverse re-publishes pbp files (e.g. 2020 updated 2026-08-26, after the freeze),
so raw-based audit checks may drift slightly from tables/. Quantify it."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

db, g, qb_ep = load_tables()
COLS = ["game_id", "season", "week", "play_id", "posteam", "defteam", "qb_dropback", "passer_player_id",
        "sack", "qb_hit", "penalty_type", "penalty_team", "qb_epa", "wp"]
pbp = load_raw_pbp(COLS)
raw = pbp[(pbp["qb_dropback"] == 1) & pbp["passer_player_id"].notna()].copy()
vp = raw["penalty_type"].fillna("").str.contains("Roughing the Passer|Unnecessary Roughness|Lowering the Head", case=False)
raw["violent"] = ((raw["sack"] == 1) | ((raw["qb_hit"] == 1) & vp & (raw["penalty_team"] == raw["defteam"]))).astype(int)

a = db.groupby("season").agg(tab_db=("play_id", "size"), tab_viol=("violent", "sum"))
b = raw.groupby("season").agg(raw_db=("play_id", "size"), raw_viol=("violent", "sum"))
t = a.join(b); t["d_db"] = t.raw_db - t.tab_db; t["d_viol"] = t.raw_viol - t.tab_viol
print("== dropbacks / violent events: frozen tables vs re-fetched raw (DEV) ==")
print(t.to_string())
k1 = set(zip(db.game_id, db.play_id)); k2 = set(zip(raw.game_id, raw.play_id))
print(f"\nplays in tables not in raw: {len(k1-k2)};  in raw not in tables: {len(k2-k1)}")
m = db.merge(raw[["game_id", "play_id", "passer_player_id", "qb_epa", "wp", "violent"]],
             on=["game_id", "play_id"], suffixes=("", "_raw"))
print(f"matched plays: {len(m)}; passer id differs: {(m.passer_player_id != m.passer_player_id_raw).sum()}; "
      f"violent differs: {(m.violent != m.violent_raw).sum()}; "
      f"|qb_epa diff|>1e-6: {((m.qb_epa - m.qb_epa_raw).abs() > 1e-6).sum()}; "
      f"|wp diff|>1e-6: {((m.wp - m.wp_raw).abs() > 1e-6).sum()}")
inj = load_raw_injuries()
mm = (inj["report_primary_injury"].str.contains("oncussion", na=False)
      | inj["report_secondary_injury"].str.contains("oncussion", na=False)
      | inj["practice_primary_injury"].str.contains("oncussion", na=False))
print(f"\nraw concussion listings (DEV): {mm.sum()}; QB listings: {(mm & (inj.position=='QB')).sum()}")
c = inj[mm].sort_values(["gsis_id", "season", "week"]).copy()
c["gap"] = c.groupby(["gsis_id", "season"])["week"].diff().fillna(99)
c["eid"] = (c["gap"] > 2).cumsum()
e = c.groupby("eid").agg(gsis_id=("gsis_id", "first"), season=("season", "first"),
                         start_week=("week", "first"), position=("position", "first"))
print(f"episodes from raw: {len(e)} (tables: {len(pd.read_parquet(os.path.join(TAB,'conc_episodes.parquet')).query('season<=2023'))}); "
      f"QB episodes raw {int((e.position=='QB').sum())} vs tables {len(qb_ep)}")
print(f"diagnosed QB-games (tables, strict): {int(g.diag.sum())}")
