#!/usr/bin/env python3
"""A0: first-pass label audit, DEV window (2009-2023) only. Read-only on tables/.
Usage: python3 audit/a0_label_audit_dev.py tables audit/out/finished_games_dev.csv"""
import re, sys, pandas as pd, numpy as np
T = sys.argv[1]
DEV = range(2009, 2024)
db = pd.read_parquet(f"{T}/qb_dropbacks.parquet"); db = db[db.season.isin(DEV)]
g  = pd.read_parquet(f"{T}/qb_games.parquet");     g  = g[g.season.isin(DEV)]
ep = pd.read_parquet(f"{T}/conc_episodes.parquet"); ep = ep[ep.season.isin(DEV)]
qep = ep[ep.position == "QB"]

print("== 1. Week alignment (max week per season) ==")
print(pd.DataFrame({"pbp": db.groupby("season").week.max(), "inj_ep": ep.groupby("season").start_week.max()}).T.to_string())

print("\n== 2. QB concussion episodes -> strict W-1 game match ==")
games = set(zip(g.passer_player_id, g.season, g.week))
cat = []
for _, r in qep.iterrows():
    k = (r.gsis_id, r.season, r.start_week)
    if (k[0], k[1], k[2]-1) in games: cat.append("matched W-1")
    elif (k[0], k[1], k[2]-2) in games: cat.append("game at W-2 (bye?)")
    elif k in games: cat.append("played SAME week as first listing")
    elif r.start_week == 1: cat.append("week-1 listing (preseason/camp)")
    else: cat.append("no nearby dropback game")
qep = qep.assign(cat=cat)
print(qep.cat.value_counts().to_string())

print("\n== 3. Injury-note regex coverage (dropback desc only) ==")
PAT = re.compile(r"([A-Z]{2,3})-(\d+)-([A-Z]\.[A-Za-z'\-\. ]+?) was injured")
inj = db[db.desc.fillna("").str.contains("injured", case=False)]
hit = inj.desc.apply(lambda s: bool(PAT.search(s)))
print(f"dropbacks w/ 'injured' in desc: {len(inj)}; regex matches: {hit.sum()} ({hit.mean():.1%})")
print("by season, share matched:"); print(inj.assign(h=hit).groupby("season").h.mean().round(2).to_string())
print("examples NOT matched:")
for s in inj[~hit].desc.head(6): print("  ", s[:200])

print("\n== 4. Violent-event components by season ==")
print(db.groupby("season")[["sack","rough_pen","violent"]].sum().T.to_string())
print("penalty types caught:", db[db.rough_pen==1].penalty_type.value_counts().to_dict())

print("\n== 5. Non-QB passers (trick plays) in qb_games ==")
small = g[g.n_db <= 2]
print(f"qb-games with <=2 dropbacks: {len(small)} of {len(g)}; exited among them: {small.exited.mean():.0%}")

print("\n== 6. Diagnosed 'finished' games for manual review ==")
diag = set(zip(qep.gsis_id, qep.season, qep.start_week - 1))
g["diag"] = [int(k in diag) for k in zip(g.passer_player_id, g.season, g.week)]
d = g[g.diag == 1]
print(f"diagnosed QB-games (dev): {len(d)}, finished: {(d.exited==0).sum()}")
# gap between QB's last dropback and team's last, for finished games
fin = d[d.exited == 0][["season","week","game_id","passer_player_name","n_db","n_violent","last_db","team_last_db"]]
print(fin.sort_values(["season","week"]).to_string(index=False))
fin.to_csv(sys.argv[2], index=False)
