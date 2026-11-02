#!/usr/bin/env python3
"""e3_power.py — projected exposure counts (DEV, SEALED) and an outcome-free SE / MDE for the revised A4.

Inputs (all counts):
  out/candidates.csv (DEV flagged counts, quarter shares), out/e4_label_counts.csv (diagnosed regulars and their side
  plays, DEV and SEALED; counts of players and plays only).
  Published PLAY COUNTS of the pooled A4 cells in analysis/RESULTS_DEV.md table 2.3 (CLOSE_Q 3,389; CLOSE_V 21;
  DEC_Q 1,243; DEC_V 5), used only as (i) the share of a diagnosed regular's side plays that survive censoring and
  the MID-band drop, and (ii) the DECIDED share of the surviving plays. No miss rate from RESULTS_DEV is used.
SE model: independent-binomial cell DiD (e2b form), var = sum_c p_c(1-p_c)/n_c, with ASSUMED removal probabilities
(scenarios, not estimates) and a clustering design effect. MDE(80% power, two-sided 5%) = 2.80 x SE."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ecommon import *

T = pd.read_csv(os.path.join(OUT, "candidates.csv"))
L = pd.read_csv(os.path.join(OUT, "e4_label_counts.csv")).set_index(["split", "group"])
REC = {"SKILL": "O_INVOLVED", "FRONT": "D_TKL_VP", "DB": "D_INVOLVED"}       # PRIMARY per RULE.md (+ amendment: OL none)
SEC1 = {"SKILL": "O_CARRY_TKL", "FRONT": "D_TKL", "DB": "D_TKL_VP"}
OLD = {"SKILL": "O_VP", "FRONT": "D_VP", "DB": "D_VP"}
PUB = dict(CLOSE_Q=3389, CLOSE_V=21, DEC_Q=1243, DEC_V=5)                    # RESULTS_DEV 2.3, play counts only
n_kept = sum(PUB.values())
dec_share = (PUB["DEC_Q"] + PUB["DEC_V"]) / n_kept

rows = []
for name, d in (("old V_P", OLD), ("recommended primary", REC), ("secondary-1 (narrow)", SEC1)):
    for g in G3 + ["POOLED-3"]:
        gs = G3 if g == "POOLED-3" else [g]
        x = pd.concat([T[(T.group == gg) & (T.code == d[gg])] for gg in gs])
        k_dev = x.dev_diag_reg_flagged.sum()
        pg_dev = sum(L.loc[("DEV", gg), "diag_regular_strict"] for gg in gs)
        pg_sea = sum(L.loc[("SEALED", gg), "diag_regular_strict"] for gg in gs)
        sp_dev = x.dev_diag_reg_side_plays.sum()
        sp_sea = sum(L.loc[("SEALED", gg), "diag_regular_side_plays"] for gg in gs)
        # SEALED projection: DEV per-player-game rate by group x SEALED diagnosed regulars (no SEALED flag computed)
        k_sea = sum(float(T[(T.group == gg) & (T.code == d[gg])].C1_per_diag_reg_pg.iloc[0]) *
                    L.loc[("SEALED", gg), "diagnosed_regular" if False else "diag_regular_strict"] for gg in gs)
        n_inj = x.n_inj.sum()
        y1 = (x.Y1_inj_sens * x.n_inj).sum() / n_inj
        y2 = (x.Y2_flag_share * x.n_reg_plays).sum() / x.n_reg_plays.sum()
        q = {f"q{c}": (x[f"dreg_q{c}_share"] * x.dev_diag_reg_flagged).sum() / k_dev if k_dev else np.nan
             for c in ["1", "2", "3", "4", "OT"]}
        rows.append(dict(definition=name, group=g, codes="/".join(d[gg] for gg in gs), Y1_inj_sens=y1, Y2_flag_share=y2,
                         dev_diag_reg_pg=pg_dev, dev_flagged=int(k_dev), dev_per_pg=k_dev / pg_dev,
                         dev_side_plays=int(sp_dev), sealed_diag_reg_pg=pg_sea, sealed_side_plays=int(sp_sea),
                         sealed_flagged_projected=k_sea, **q))
P = pd.DataFrame(rows)
# retained share of side plays (published A4 cell totals / DEV diagnosed-regular POOLED-3 side plays)
sp_pool = P[(P.definition == "recommended primary") & (P.group == "POOLED-3")].dev_side_plays.iloc[0]
r_keep = n_kept / sp_pool
P["dev_flagged_in_A4_cells"] = P.dev_flagged * r_keep
P["dev_flagged_DECIDED"] = P.dev_flagged_in_A4_cells * dec_share
P["sealed_flagged_in_A4_cells"] = P.sealed_flagged_projected * r_keep
P["sealed_flagged_DECIDED"] = P.sealed_flagged_in_A4_cells * dec_share
print(f"retained share of diagnosed-regular side plays in published A4 cells: {n_kept}/{sp_pool} = {r_keep:.3f}; "
      f"DECIDED share of retained: {dec_share:.3f}")
print("check: old V_P projected in A4 cells vs published 26 violent plays (21 CLOSE + 5 DECIDED):",
      round(float(P[(P.definition == 'old V_P') & (P.group == 'POOLED-3')].dev_flagged_in_A4_cells.iloc[0]), 1))


def se_did(nV, nQ, pV, pQ, deff=1.0, dshare=dec_share):
    """e2b independent SE of (DEC-CLOSE)x(V-Q) under assumed equal rates across bands; times sqrt(design effect)."""
    nVd, nVc = nV * dshare, nV * (1 - dshare)
    nQd, nQc = nQ * dshare, nQ * (1 - dshare)
    var = pV * (1 - pV) * (1 / nVd + 1 / nVc) + pQ * (1 - pQ) * (1 / nQd + 1 / nQc)
    return math.sqrt(var * deff)


S = []
for _, r in P[P.group == "POOLED-3"].iterrows():
    for sample, nV_all, nplays in (("DEV", r.dev_flagged_in_A4_cells, r.dev_side_plays * r_keep),
                                   ("SEALED", r.sealed_flagged_in_A4_cells, r.sealed_side_plays * r_keep),
                                   ("DEV+SEALED", r.dev_flagged_in_A4_cells + r.sealed_flagged_in_A4_cells,
                                    (r.dev_side_plays + r.sealed_side_plays) * r_keep)):
        nQ = nplays - nV_all
        for pV in (0.05, 0.10, 0.20, 0.50):
            for deff in (1.0, 1.5):
                se = se_did(nV_all, nQ, pV, 0.03, deff)
                S.append(dict(definition=r.definition, sample=sample, violent_plays_in_cells=round(nV_all, 1),
                              violent_DECIDED=round(nV_all * dec_share, 1), assumed_p_violent=pV,
                              assumed_p_quiet=0.03, design_effect=deff, SE=se, MDE80=2.80 * se))
S = pd.DataFrame(S)
P.round(4).to_csv(os.path.join(OUT, "e3_projection.csv"), index=False)
S.round(4).to_csv(os.path.join(OUT, "e3_power.csv"), index=False)
pd.set_option("display.width", 250)
print(P.round(3).to_string(index=False))
print(S[(S.design_effect == 1.5) | (S.assumed_p_violent == 0.10)].round(3).to_string(index=False))
