#!/usr/bin/env python3
"""C3: dropback universe and violent-event definition checks (DEV 2009-2023 only).
Usage: SB_CACHE=<scratch parquet> /usr/local/bin/python3 audit/scoreboard_audit/c3_dropbacks.py > out/c3_dropbacks.txt"""
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sb_common import *

p = pbp_cached()
inj = load_inj()
keys = strict_keys(episodes(inj, conc_mask(inj)))
d = add_removal(dropbacks(p))
d["band"] = band(d["wp"])
d["diag"] = [int(k in keys) for k in zip(d.passer_player_id, d.season, d.week)]
base = did(d[(d.diag == 1)], cluster="game_id")
print("=== C3: dropback universe & violent definition (DEV) ===")
print("baseline S4:", fmt(base))

qd = p[p.qb_dropback == 1]
print(f"\nqb_dropback==1 rows {len(qd):,}; with passer_player_id {qd.passer_player_id.notna().sum():,}; "
      f"without {qd.passer_player_id.isna().sum():,}")
print("  play_type of qb_dropback rows WITHOUT passer id:", qd[qd.passer_player_id.isna()].play_type.value_counts().to_dict())
print("  qb_scramble among rows without passer id:", int(qd[qd.passer_player_id.isna()].qb_scramble.sum()),
      "| scrambles with passer id:", int(qd[qd.passer_player_id.notna()].qb_scramble.sum()))
print("  -> scrambles are NOT in the dropback universe (paper Sec. 2 says the 339,347 dropbacks include scrambles).")
print("  play_type of the analysed universe:", d.play_type.value_counts().to_dict())
print(f"  spikes in universe: {int(d.qb_spike.sum())} | kneels: {int(d.qb_kneel.sum())} | two-point tries: "
      f"{int(d.two_point_attempt.sum())} | aborted plays: {int(d.aborted_play.fillna(0).sum())}")
np_ = d[d.play_type == "no_play"]
print(f"  no_play rows in universe: {len(np_):,}; sack==1 among them: {int(np_.sack.sum())}; violent among them: "
      f"{int(np_.violent.sum())}; with def rough penalty: {int(np_.rough_def.sum())}")
print(f"  two-point tries: wp NaN {int(d[d.two_point_attempt == 1].wp.isna().sum())} of {int(d.two_point_attempt.sum())}")

# --- violent definition
pen_txt = d.penalty_type.fillna("").str.contains(VIOL_PEN, case=False)
desc_rtp = d.desc.fillna("").str.contains(r"Roughing the Passer|Unnecessary Roughness|Lowering the Head", case=False)
print("\n-- violent definition --")
print(f"  sacks {int(d.sack.sum()):,}; violent {int(d.violent.sum()):,}; violent non-sack (flagged hit) "
      f"{int(((d.violent == 1) & (d.sack == 0)).sum()):,}")
print(f"  def rough/UR/LTH penalty (penalty_type, on defteam): {int(d.rough_def.sum()):,}; of which qb_hit==1: "
      f"{int(((d.rough_def == 1) & (d.qb_hit == 1)).sum()):,}; qb_hit==0 (NOT counted violent unless sack): "
      f"{int(((d.rough_def == 1) & (d.qb_hit == 0) & (d.sack == 0)).sum()):,}")
rtp_only = d.penalty_type.fillna("").str.contains("Roughing the Passer", case=False) & (d.penalty_team == d.defteam)
print(f"  Roughing-the-Passer on defense: {int(rtp_only.sum()):,}; with qb_hit==1 {int((rtp_only & (d.qb_hit == 1)).sum()):,}")
print(f"  desc mentions such a foul but penalty_type does not (multi-penalty plays): {int((desc_rtp & ~pen_txt).sum()):,}")
print(f"  'Unnecessary Roughness' on defense with qb_hit==1 counted violent: "
      f"{int((d.penalty_type.fillna('').str.contains('Unnecessary Roughness') & (d.penalty_team == d.defteam) & (d.qb_hit == 1)).sum())}")
dd = d[d.diag == 1]
print(f"  diagnosed games: violent {int(dd.violent.sum())} (sacks {int(dd.sack.sum())}, flagged hits "
      f"{int(((dd.violent == 1) & (dd.sack == 0)).sum())}); def-rough plays w/o qb_hit "
      f"{int(((dd.rough_def == 1) & (dd.qb_hit == 0) & (dd.sack == 0)).sum())}; desc-only rough fouls "
      f"{int(((desc_rtp & ~pen_txt).loc[dd.index]).sum())}")

# --- variants and their S4 effect
def s4(dx, label):
    dx = add_removal(dx)
    dx["band"] = band(dx["wp"])
    dx["diag"] = [int(k in keys) for k in zip(dx.passer_player_id, dx.season, dx.week)]
    r = did(dx[dx.diag == 1], cluster="game_id")
    print(f"  [{label}] {fmt(r)}")
    return r

print("\n-- S4 under dropback/violent variants --")
rows = []
dv = dropbacks(p)
rows.append(("baseline", s4(dv.copy(), "baseline")))
x = dropbacks(p); x["violent"] = ((x.sack == 1) | (x.rough_def == 1)).astype(int)
rows.append(("violent = sack OR def rough foul (no qb_hit requirement; matches paper text)",
             s4(x, "violent = sack OR def rough foul (no qb_hit requirement; matches paper text)")))
x = dropbacks(p); dr = x.desc.fillna("").str.contains(r"Roughing the Passer|Unnecessary Roughness|Lowering the Head", case=False)
x["violent"] = ((x.sack == 1) | ((x.qb_hit == 1) & (x.rough_def | dr).astype(bool))).astype(int)
rows.append(("rough foul read from desc too", s4(x, "rough foul also read from desc (multi-penalty plays)")))
x = dropbacks(p, drop_noplay=True)
rows.append(("drop no_play rows", s4(x, "drop penalty-nullified (no_play) dropbacks")))
x = dropbacks(p); x = x[(x.qb_spike != 1)]
rows.append(("drop spikes", s4(x, "drop spikes")))
x = dropbacks(p); x = x[(x.two_point_attempt != 1)]
rows.append(("drop 2pt tries", s4(x, "drop two-point tries")))
# include scrambles as dropbacks of the scrambler
x = p[p.qb_dropback == 1].copy()
sc = x.passer_player_id.isna() & (x.qb_scramble == 1)
x.loc[sc, "passer_player_id"] = x.loc[sc, "rusher_player_id"]
x = dropbacks(x)
rows.append(("scrambles included (rusher id)", s4(x, "scrambles included as dropbacks (scrambler = rusher id)")))
pd.DataFrame([dict(variant=a, did=r["did"], p_indep=r["p_indep"], p_cl=r["p_cl"], **{f"n_{c}": r["n"][c] for c in r["n"]},
                   **{f"k_{c}": r["k"][c] for c in r["k"]}) for a, r in rows]).to_csv(
    os.path.join(OUT, "c3_dropback_variants_s4.csv"), index=False)

# --- passer identity: non-QB passers, multiple ids per name / names per id in a game
print("\n-- passer identity --")
g = d.groupby(["game_id", "posteam"])
multi = d.groupby(["game_id", "posteam", "passer_player_name"]).passer_player_id.nunique()
print(f"  (game, team, passer name) with >1 passer id: {int((multi > 1).sum())}")
multi2 = d.groupby(["game_id", "passer_player_id"]).passer_player_name.nunique()
print(f"  (game, passer id) with >1 name spelling: {int((multi2 > 1).sum())}")
# passers with very few career dropbacks (trick-play passers)
career = d.groupby("passer_player_id").size()
trick = set(career[career <= 5].index)
print(f"  passers with <=5 dev dropbacks (likely non-QB trick passers): {len(trick)}; their dropbacks {int(d.passer_player_id.isin(trick).sum())}")
print("\nsaved out/c3_dropback_variants_s4.csv")
