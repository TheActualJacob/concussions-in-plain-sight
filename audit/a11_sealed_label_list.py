#!/usr/bin/env python3
"""A11 (Task 2, sealed exception): LIST the 10 sealed (2024-25) diagnosed QB-games
with the labels the official sealed run already produced (exited, per-game mention
via the prereg regex), so they can be hand-checked against news reports.
Approved by the user in chat 2026-11-01. Computes NO statistic and builds nothing
new: reads tables/ as frozen by the sealed run, applies the prereg strict-W-1
lookup and prereg mention() exactly as prereg/final_run.py does, and prints rows."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import TAB, OUT, PAT
import pandas as pd

SEALED = [2024, 2025]
g = pd.read_parquet(os.path.join(TAB, "qb_games.parquet"))
ep = pd.read_parquet(os.path.join(TAB, "conc_episodes.parquet"))
db = pd.read_parquet(os.path.join(TAB, "qb_dropbacks.parquet"))
q = ep[ep["position"] == "QB"]
strict = set((r.gsis_id, r.season, r.start_week - 1) for r in q.itertuples())
g = g[g.season.isin(SEALED)].copy()
g["diag"] = [int(k in strict) for k in zip(g.passer_player_id, g.season, g.week)]
d = g[g.diag == 1].drop_duplicates(["game_id", "passer_player_id"]).sort_values(["season", "week"])
nm = q.drop_duplicates(["gsis_id", "season"]).set_index(["gsis_id", "season"])["full_name"]
rows = []
for gi in d.itertuples():
    plays = db[(db.game_id == gi.game_id) & (db.passer_player_id == gi.passer_player_id)]
    ment = any(m.group(3).strip().lower() == str(gi.passer_player_name).lower()
               for s in plays["desc"].fillna("") for m in PAT.finditer(s))
    rows.append(dict(season=gi.season, week=gi.week, game_id=gi.game_id, team=gi.posteam,
                     qb=gi.passer_player_name, full_name=nm.get((gi.passer_player_id, gi.season), ""),
                     n_db=gi.n_db, exited_v1=gi.exited, mention_v1=int(ment)))
r = pd.DataFrame(rows)
r.to_csv(os.path.join(OUT, "sealed_labels_for_handcheck.csv"), index=False)
print(r.to_string(index=False))
print(f"\n{len(r)} games; finished (exited_v1==0): {int((r.exited_v1==0).sum())}; mention_v1: {int(r.mention_v1.sum())}")
