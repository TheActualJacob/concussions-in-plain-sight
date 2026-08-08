#!/usr/bin/env python3
"""E2: does the removal decision after a violent QB hit respond to game leverage?

Universe: violent events (sack or penalty-flagged hit) on QB dropbacks,
dev window, where the team has >=2 subsequent dropbacks (no end-of-game
truncation).

Outcomes:
  miss_next  QB is not the passer on either of the team's next 2 dropbacks
  exit_after QB takes no further dropbacks in the game

Leverage at event (win probability wp):
  CLOSE   |wp-0.5| <= 0.20   (game in the balance -> incentive to keep QB in)
  DECIDED |wp-0.5| >  0.35   (game effectively over -> removal is cheap)
  (middle band dropped)

If removal decisions are medical only, CLOSE and DECIDED rates should match
within hit-severity class. A gap is the incentive signature.
"""
import os, math
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db = pd.read_parquet(os.path.join(HERE, "tables", "qb_dropbacks.parquet"))
g = pd.read_parquet(os.path.join(HERE, "tables", "qb_games.parquet"))
db = db.sort_values(["game_id", "posteam", "team_db_idx"])

# passer of each team dropback, for "who took the next snaps"
seq = db[["game_id", "posteam", "team_db_idx", "passer_player_id"]].copy()
nxt = {}
for (gid, team), grp in seq.groupby(["game_id", "posteam"]):
    ids = grp.sort_values("team_db_idx")["passer_player_id"].tolist()
    nxt[(gid, team)] = ids

events = db[db["violent"] == 1].copy()
rows = []
for _, ev in events.iterrows():
    ids = nxt[(ev["game_id"], ev["posteam"])]
    i = int(ev["team_db_idx"])
    if i + 2 >= len(ids):
        continue  # <2 subsequent team dropbacks
    later = ids[i + 1:]
    miss_next = int(ev["passer_player_id"] not in ids[i + 1:i + 3])
    exit_after = int(ev["passer_player_id"] not in later)
    wp = ev["wp"]
    if pd.isna(wp):
        continue
    lev = abs(wp - 0.5)
    band = "CLOSE" if lev <= 0.20 else ("DECIDED" if lev > 0.35 else None)
    if band is None:
        continue
    rows.append(dict(game_id=ev["game_id"], qb=ev["passer_player_id"],
                     season=ev["season"], qtr=ev["qtr"], band=band,
                     sack=int(ev["sack"]), rough=int(ev["rough_pen"]),
                     miss_next=miss_next, exit_after=exit_after))
ev = pd.DataFrame(rows)
ev = ev.merge(g[["game_id", "passer_player_id", "diagnosed"]],
              left_on=["game_id", "qb"], right_on=["game_id", "passer_player_id"], how="left")

def rate_table(d, label):
    t = d.groupby("band").agg(n=("miss_next", "size"),
                              miss_next=("miss_next", "mean"),
                              exit_after=("exit_after", "mean"))
    print(f"\n--- {label} ---")
    print(t.round(4).to_string())
    if {"CLOSE", "DECIDED"} <= set(t.index):
        for col in ("miss_next", "exit_after"):
            p1, n1 = t.loc["CLOSE", col], t.loc["CLOSE", "n"]
            p2, n2 = t.loc["DECIDED", col], t.loc["DECIDED", "n"]
            se = math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
            z = (p2 - p1) / se if se > 0 else float("nan")
            p = math.erfc(abs(z) / math.sqrt(2))
            print(f"  {col}: DECIDED - CLOSE = {p2-p1:+.4f}  z={z:.2f}  p~{p:.4f}")

print("=== E2: removal after violent QB events vs leverage, dev 2009-2023 ===")
print(f"events analyzed: {len(ev)}")
rate_table(ev, "ALL violent events")
rate_table(ev[ev["rough"] == 1], "roughing/UR-penalty hits (violent tail)")
rate_table(ev[ev["diagnosed"] == 1], "events in DIAGNOSED games")
rate_table(ev[ev["qtr"] <= 3], "quarters 1-3 only (less garbage-time contamination)")

# headline counts
qg = g[g["diagnosed"] == 1]
print(f"\nDiagnosed QB-games (dev): {len(qg)} | finished game (no exit): {int((qg['exited']==0).sum())}"
      f" | exited mid-game: {int((qg['exited']==1).sum())}")
ev.to_csv(os.path.join(HERE, "results", "e2_events.csv"), index=False)
print("saved results/e2_events.csv")
