"""SA6 - S4 seen from the injury play (DEV 2009-2023 ONLY). Exploratory, case-level, small n.

Uses the hand codes in sa1 (credited row = injury play, earlier violent injury play with delayed removal, etc.) to
decompose the violent-cell removal rate V = f x rho, where
  f   = share of violent dropbacks in the cell that are an identified injury play
  rho = share of those violent injury plays followed by removal (a) within the next 2 dropbacks (frozen outcome)
        or (b) by the end of the same drive.
Also tallies, by game state AT THE INJURY PLAY, all identified injury plays in diagnosed games: exits in the S4 cells
(sa1 codes) plus the 9 tier-A finisher injury plays from explore_injuryplay/out/evidence.csv (read-only; only
game_id/play_id are used, nothing with names is written).
Usage: /usr/local/bin/python3 audit/scoreboard_adversarial/sa6_injury_anchored.py
"""
import os, sys, warnings
from math import comb
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import sa_common as S
from sa1_removal_anatomy import CODES

p, db = S.build()
assert p.season.max() <= 2023 and db.season.max() <= 2023
d = S.s4_frame(db); dd = d[d.diag == 1].copy()
L = []
# identify violent injury plays: CRED_V removal rows + the earlier violent dropback for EARLY_V rows
r = dd[dd.miss == 1].copy(); r["code"] = r.game_id.map(lambda g: CODES[g][0])
inj_rows = list(r[(r.code == "CRED_V")].index)
drive_end_removal = {i: True for i in inj_rows}
for _, e in r[r.code == "EARLY_V"].iterrows():
    cand = dd[(dd.game_id == e.game_id) & (dd.passer_player_id == e.passer_player_id) & (dd.violent == 1)
              & (dd.play_id < e.play_id) & (dd.band == e.band)]
    i = cand.index[-1]; inj_rows.append(i)
    drive_end_removal[i] = bool(dd.loc[i, "fixed_drive"] == e.fixed_drive)
inj = dd.loc[inj_rows].copy()
inj["removed_2db"] = inj.miss
inj["removed_by_drive_end"] = [int(drive_end_removal[i]) for i in inj.index]
for b in ("CLOSE", "DECIDED"):
    nv = int(((dd.band == b) & (dd.violent == 1)).sum()); x = inj[inj.band == b]
    L.append(f"{b}: violent dropbacks {nv}; identified violent injury plays {len(x)} (f = {len(x)/nv:.3f}); "
             f"removed within 2 dropbacks {int(x.removed_2db.sum())}/{len(x)}; gone by end of drive {int(x.removed_by_drive_end.sum())}/{len(x)}")
L.append("(DECIDED excludes the 2023 ATL game, whose injury play is unidentified; counting its credited sack would give f = 7/31.)")
def fisher_one(a1, n1, a2, n2):
    K = a1 + a2; N = n1 + n2
    h = lambda x: comb(n1, x) * comb(n2, K - x) / comb(N, K)
    return sum(h(x) for x in range(a1, min(K, n1) + 1))
L.append(f"one-sided Fisher, removed within 2 dropbacks, DECIDED 6/6 vs CLOSE 5/10: p = {fisher_one(6,6,5,10):.3f}")
L.append(f"one-sided Fisher, gone by end of drive, DECIDED 6/6 vs CLOSE 8/10: p = {fisher_one(6,6,8,10):.3f}")
inj[["game_id", "play_id", "band", "violent", "removed_2db", "removed_by_drive_end"]].sort_values(["band", "game_id"]).to_csv(
    os.path.join(S.OUT, "sa6_violent_injury_plays.csv"), index=False)

# crude injury-anchored tally including finishers (state at the injury play)
ev = pd.read_csv(os.path.join(S.ROOT, "explore_injuryplay", "out", "evidence.csv"), usecols=["game_id", "tier", "candidate_play_ids"])
ev = ev[ev.tier == "A"].copy()
ev["play_id"] = ev.candidate_play_ids.astype(str).str.split(r"[;, ]").str[0].astype(float)
fin = ev.merge(p[["game_id", "play_id", "wp", "qtr", "game_seconds_remaining"]], on=["game_id", "play_id"], how="left")
lv = (fin.wp - 0.5).abs(); fin["band"] = np.where(lv <= 0.2, "CLOSE", np.where(lv > 0.35, "DECIDED", "MID"))
fin["final_snap"] = fin.game_id.isin(["2010_10_CAR_TB"])  # injured on team's final snap: no removal possible
L.append("\nTier-A finisher injury plays (never removed), state at the injury play:")
L.append(fin[["game_id", "qtr", "game_seconds_remaining", "wp", "band", "final_snap"]].round(3).to_string(index=False))
fin[["game_id", "play_id", "qtr", "game_seconds_remaining", "wp", "band", "final_snap"]].to_csv(os.path.join(S.OUT, "sa6_finisher_injury_states.csv"), index=False)
open(os.path.join(S.OUT, "sa6_injury_anchored.txt"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
