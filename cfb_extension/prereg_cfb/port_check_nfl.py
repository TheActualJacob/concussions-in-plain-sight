#!/usr/bin/env python3
"""port_check_nfl.py — verify the verbatim-copied e1/e2b reproduce the NFL DEV-WINDOW values in NOTES.md
(E1 DIAG-STAY -0.333, n=35; diagnosed DiD +0.155, p~0.054). Seasons <= 2023 ONLY: the sealed 2024-25
seasons are never touched (prereg commitment #3)."""
import os
import pandas as pd
from stats_frozen import e1, e2b

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
db = pd.read_parquet(os.path.join(ROOT, "tables", "qb_dropbacks.parquet")); db = db[db.season <= 2023]
g = pd.read_parquet(os.path.join(ROOT, "tables", "qb_games.parquet")); g = g[g.season <= 2023].copy()
ep = pd.read_parquet(os.path.join(ROOT, "tables", "conc_episodes.parquet")); ep = ep[(ep.season <= 2023) & (ep.position == "QB")]
strict = set((r.gsis_id, r.season, r.start_week - 1) for r in ep.itertuples())
g["diag"] = [int((p, s, w) in strict) for p, s, w in zip(g.passer_player_id, g.season, g.week)]
assert db.season.max() <= 2023 and g.season.max() <= 2023
r1, r4, r4n = e1(db, g), e2b(db, g, diag_only=True), e2b(db, g, diag_only=False, q13=True)
print(f"NFL dev 2009-2023 | diagnosed QB-games {int(g.diag.sum())}")
print(f"E1 DIAG-STAY {r1['diff']:+.4f} n_diag={r1['n_diag']} z={r1['z']:.2f}   (NOTES: -0.333, n=35, z=-3.15)")
print(f"Diagnosed DiD {r4['did']:+.4f} z={r4['z']:.2f} p={r4['p']:.3f} cells={r4['cells']}   (NOTES: +0.155, p=0.054)")
print(f"All-games Q1-3 DiD {r4n['did']:+.4f} p={r4n['p']:.3f}")
