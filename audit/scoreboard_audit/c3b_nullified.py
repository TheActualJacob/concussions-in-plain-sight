#!/usr/bin/env python3
"""C3b: penalty-nullified dropbacks (play_type == 'no_play'), DEV 2009-2023 only.
In nflverse, a pass or sack wiped out by an accepted penalty has play_type 'no_play' and qb_dropback == 0, so it
is outside the frozen dropback universe. Most roughing-the-passer fouls on incomplete passes are enforced as
'No Play'. This script counts them and recomputes S4 with nullified pass/sack snaps added back (passer = nflfastR
passer_id), under two violent rules.
Usage: SB_CACHE=<scratch parquet> /usr/local/bin/python3 audit/scoreboard_audit/c3b_nullified.py > out/c3b_nullified.txt"""
import os, sys, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sb_common import *

p = pbp_cached()
inj = load_inj()
keys = strict_keys(episodes(inj, conc_mask(inj)))
print("=== C3b: penalty-nullified dropbacks (DEV) ===")
NP = p[(p.play_type == "no_play") & p.passer_id.notna() & p.desc.fillna("").str.contains(r" pass | sacked ", regex=True)].copy()
pen = NP.penalty_type.fillna("").str.contains(VIOL_PEN, case=False) & (NP.penalty_team == NP.defteam)
rtp = NP.penalty_type.fillna("").str.contains("Roughing the Passer", case=False) & (NP.penalty_team == NP.defteam)
desc_rtp = NP.desc.fillna("").str.contains("Roughing the Passer", case=False)
sk = NP.desc.fillna("").str.contains(" sacked ")
print(f"nullified pass/sack snaps with an identified passer: {len(NP):,}")
print(f"  of which nullified sacks: {int(sk.sum()):,}; defensive RTP/UR/LTH foul (penalty_type): {int(pen.sum()):,} "
      f"(RTP {int(rtp.sum()):,}; RTP anywhere in desc {int(desc_rtp.sum()):,})")
d0 = dropbacks(p)
in_rtp = d0.penalty_type.fillna("").str.contains("Roughing the Passer", case=False) & (d0.penalty_team == d0.defteam)
print(f"for comparison, RTP fouls inside the frozen universe: {int(in_rtp.sum()):,} (counted violent only if qb_hit==1: "
      f"{int((in_rtp & (d0.qb_hit == 1)).sum()):,})")
print(f"  -> share of all RTP-flagged dropback snaps that the frozen universe never sees: "
      f"{rtp.sum() / (rtp.sum() + in_rtp.sum()):.1%}")

# check passer_id format agrees with passer_player_id where both exist
both = p[p.passer_id.notna() & p.passer_player_id.notna()]
print(f"passer_id == passer_player_id where both present: {(both.passer_id == both.passer_player_id).mean():.4f}")

# diagnosed games: how many nullified violent snaps by the diagnosed QB, and do they precede removals?
NP["passer_player_id"] = NP["passer_id"]
NP["diag"] = [int(k in keys) for k in zip(NP.passer_player_id, NP.season, NP.week)]
nd = NP[NP.diag == 1]
print(f"\ndiagnosed QBs' nullified snaps: {len(nd)}; nullified sacks {int(nd.desc.str.contains(' sacked ').sum())}; "
      f"with def RTP/UR/LTH foul {int((nd.penalty_type.fillna('').str.contains(VIOL_PEN, case=False) & (nd.penalty_team == nd.defteam)).sum())}")


def build(rule):
    x = NP.drop(columns=["diag"]).copy()
    x["qb_dropback"] = 1
    base = p[(p.qb_dropback == 1) & p.passer_player_id.notna()]
    u = pd.concat([base, x], ignore_index=True)
    u = u.sort_values(["game_id", "play_id"]).reset_index(drop=True)
    pen_ = u.penalty_type.fillna("").str.contains(VIOL_PEN, case=False) & (u.penalty_team == u.defteam)
    rtp_ = u.penalty_type.fillna("").str.contains("Roughing the Passer", case=False) & (u.penalty_team == u.defteam)
    nul = u.play_type == "no_play"
    sack_ = (u.sack == 1) | (nul & u.desc.fillna("").str.contains(" sacked "))
    if rule == "rtp_only":      # nullified snaps violent only if sacked or RTP (a foul that is by definition on the QB)
        v = sack_ | ((u.qb_hit == 1) & pen_) | (nul & rtp_)
    else:                       # nullified snaps violent if sacked or any RTP/UR/LTH defensive foul
        v = sack_ | ((u.qb_hit == 1) & pen_) | (nul & pen_)
    u["violent"] = v.astype(int)
    u = add_removal(u)
    u["band"] = band(u["wp"])
    u["diag"] = [int(k in keys) for k in zip(u.passer_player_id, u.season, u.week)]
    return u


rows = []
base = add_removal(dropbacks(p)); base["band"] = band(base.wp)
base["diag"] = [int(k in keys) for k in zip(base.passer_player_id, base.season, base.week)]
r = did(base[base.diag == 1], cluster="game_id"); print("\nbaseline S4:", fmt(r)); rows.append(("baseline", r))
for rule, lab in [("rtp_only", "add nullified snaps; violent += nullified sacks & nullified RTP"),
                  ("all", "add nullified snaps; violent += nullified sacks & nullified RTP/UR/LTH")]:
    u = build(rule)
    r = did(u[u.diag == 1], cluster="game_id")
    print(f"[{lab}] {fmt(r)}")
    rows.append((lab, r))
    ra = did(u[u.qtr <= 3], cluster="game_id")
    print(f"    all-QB Q1-3 check under same rule: {fmt(ra)}")
# keep frozen universe but re-label: a dropback is 'violent' if the QB's NEXT snap was a nullified violent snap? (no)
pd.DataFrame([dict(variant=a, did=r["did"], p_indep=r["p_indep"], p_cl=r["p_cl"], **{f"n_{c}": r["n"][c] for c in r["n"]},
                   **{f"k_{c}": r["k"][c] for c in r["k"]}) for a, r in rows]).to_csv(os.path.join(OUT, "c3b_nullified_s4.csv"), index=False)
print("saved out/c3b_nullified_s4.csv")
