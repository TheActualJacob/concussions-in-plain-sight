#!/usr/bin/env python3
"""e2_select.py — compute the candidates table from e1 aggregates and apply RULE.md mechanically.
Inputs: out/e1_agg_by_season.csv, out/e1_pg_counts_dev.csv, out/e1_overlap.csv (aggregates, DEV only).
Outputs: out/candidates.csv, out/selection.csv, out/overlap_jaccard.csv, out/e2_select.txt (via tee).
No outcome, no band."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ecommon import *

A = pd.read_csv(os.path.join(OUT, "e1_agg_by_season.csv"))
C = pd.read_csv(os.path.join(OUT, "e1_pg_counts_dev.csv")).set_index("group")
FAMILY = lambda c: {"O": "offence ball handler", "D": "defender", "L": "offensive line", "S": "special teams",
                    "T": "text"}[c[0]]
CIRC = {"T_HEADWORD": "CIRCULAR: flag partly defined by injury/head words in desc (injury notes)"}
POSTHOC = set()   # none added after RULE.md
G_ALL = ["SKILL", "FRONT", "DB", "OL", "ST"]

tot = A[A.qtr == "all"].drop(columns=["season", "qtr"]).groupby(["sample", "group"]).sum()
qt = A[A.qtr != "all"].drop(columns=["season"]).groupby(["sample", "group", "qtr"]).sum()
rows = []
for g in G_ALL:
    cands = [c for c in tot.columns if c != "n" and tot.loc[("REG", g), c] == tot.loc[("REG", g), c]
             and not pd.isna(tot.loc[("INJ", g), c])]
    cands = [c for c in A.columns if c not in ("season", "sample", "group", "qtr", "n")
             and A[(A.group == g) & (A.qtr == "all")][c].notna().any()]
    nI, nR = tot.loc[("INJ", g), "n"], tot.loc[("REG", g), "n"]
    nD = tot.loc[("INJ_DIAG", g), "n"]
    nH = tot.loc[("INJ_HEAD", g), "n"] if ("INJ_HEAD", g) in tot.index else 0
    nDR = tot.loc[("DREG", g), "n"]
    pgR = C.loc[g, "dev_reg_pg"] if g in C.index else C.dev_reg_pg.sum()
    pgD = C.loc[g, "dev_diag_reg_pg"] if g in C.index else C.dev_diag_reg_pg.sum()
    for c in cands:
        kI = tot.loc[("INJ", g), c]; kR = tot.loc[("REG", g), c]; kD = tot.loc[("INJ_DIAG", g), c]
        kH = tot.loc[("INJ_HEAD", g), c] if nH else np.nan
        kDR = tot.loc[("DREG", g), c]
        Y1 = kI / nI; Y2 = kR / nR
        lo, hi = wilson(kI, nI)
        r = dict(group=g, code=c, family=FAMILY(c), circular=c in CIRC, posthoc=c in POSTHOC,
                 n_inj=int(nI), k_inj=int(kI), Y1_inj_sens=Y1, Y1_lo=lo, Y1_hi=hi,
                 n_reg_plays=int(nR), Y2_flag_share=Y2, lift=Y1 / Y2 if Y2 > 0 else np.nan, J=Y1 - Y2,
                 n_inj_diag=int(nD), Y3_diag_sens=kD / nD if nD else np.nan,
                 n_inj_head=int(nH), Y4_head_sens=kH / nH if nH else np.nan,
                 C2_per_reg_pg=kR / pgR, C1_per_diag_reg_pg=kDR / pgD, dev_diag_reg_pg=int(pgD),
                 dev_diag_reg_flagged=int(kDR), dev_diag_reg_side_plays=int(nDR),
                 flag_share_diag_reg=kDR / nDR if nDR else np.nan)
        for q in (1, 2, 3, 4, 5):
            k = qt.loc[("DREG", g, str(q)), c] if ("DREG", g, str(q)) in qt.index else 0
            r[f"dreg_q{q if q < 5 else 'OT'}_share"] = k / kDR if kDR else np.nan
        rows.append(r)
T = pd.DataFrame(rows)

# ---------------- RULE.md, applied mechanically ----------------
T["E1_noncircular"] = ~T.circular
T["E2_available"] = True                 # every candidate uses pbp + participation fields present 2016-2023
T["E3_share_le_25"] = T.Y2_flag_share <= 0.25
T["E4_lift_ge_2"] = T.lift >= 2.0
T["E5_n_inj_ge_50"] = T.n_inj >= 50
T["eligible"] = T[["E1_noncircular", "E2_available", "E3_share_le_25", "E4_lift_ge_2", "E5_n_inj_ge_50"]].all(axis=1) & ~T.posthoc
T["E6_floor"] = (T.Y1_inj_sens >= 0.10) & (T.dev_diag_reg_flagged >= 30)       # RULE.md amendment v1.1
T["eligible_v11"] = T.eligible & T.E6_floor
sel = []
for rule, ecol in (("v1 as written", "eligible"), ("v1.1 amended (E6)", "eligible_v11")):
  for g in ["SKILL", "FRONT", "DB", "OL"]:
      e = T[(T.group == g) & T[ecol]].copy()
      if not len(e):
          sel.append(dict(rule=rule, group=g, role="PRIMARY", code="NONE (no candidate passes the eligibility criteria)"))
          continue
      e = e.sort_values(["J"], ascending=False)
      best = e.J.max()
      tie = e[e.J >= best - 0.010].sort_values(["Y2_flag_share", "code"])
      prim = tie.iloc[0]
      sel.append(dict(rule=rule, group=g, role="PRIMARY", code=prim.code, J=prim.J, Y1=prim.Y1_inj_sens, Y2=prim.Y2_flag_share,
                      tied_with=";".join(tie.code.iloc[1:])))
      e2 = e[(e.code != prim.code) & (e.Y2_flag_share <= 0.10)].sort_values(["J", "Y2_flag_share"], ascending=[False, True])
      if len(e2):
          s = e2.iloc[0]
          sel.append(dict(rule=rule, group=g, role="SECONDARY-1 (narrow, Y2<=0.10)", code=s.code, J=s.J, Y1=s.Y1_inj_sens,
                          Y2=s.Y2_flag_share))
      vp = {"SKILL": "O_VP", "FRONT": "D_VP", "DB": "D_VP"}.get(g)
      if vp:
          s = T[(T.group == g) & (T.code == vp)].iloc[0]
          sel.append(dict(rule=rule, group=g, role="SECONDARY-2 (old V_P, fixed)", code=vp, J=s.J, Y1=s.Y1_inj_sens,
                          Y2=s.Y2_flag_share))
      # RULE.md Y3 disclosure check
      best3 = e.Y3_diag_sens.max()
      if prim.Y3_diag_sens < best3 - 0.15:
          sel.append(dict(rule=rule, group=g, role="NOTE", code=f"primary Y3 {prim.Y3_diag_sens:.2f} is >0.15 below best eligible Y3 {best3:.2f}"))
S = pd.DataFrame(sel)
T["selected_as_v1"] = T.apply(lambda r: ";".join(S[(S.rule == "v1 as written") & (S.group == r.group) & (S.code == r.code)].role), axis=1)
T["selected_as"] = T.apply(lambda r: ";".join(S[(S.rule == "v1.1 amended (E6)") & (S.group == r.group) & (S.code == r.code)].role), axis=1)
T["rank_J_within_group"] = T.groupby("group").J.rank(ascending=False, method="min").astype(int)
T = T.sort_values(["group", "rank_J_within_group"])
num = T.select_dtypes(float).columns
T[num] = T[num].round(4)
T.to_csv(os.path.join(OUT, "candidates.csv"), index=False)
S.round(4).to_csv(os.path.join(OUT, "selection.csv"), index=False)

pd.set_option("display.width", 250)
show = ["code", "Y1_inj_sens", "Y2_flag_share", "lift", "J", "Y3_diag_sens", "n_inj_diag", "Y4_head_sens", "n_inj_head",
        "C1_per_diag_reg_pg", "dev_diag_reg_flagged", "C2_per_reg_pg", "eligible", "eligible_v11", "selected_as_v1", "selected_as"]
for g in G_ALL:
    x = T[T.group == g]
    print(f"\n=== {g}: n injury plays {x.n_inj.iloc[0]}, diag {x.n_inj_diag.iloc[0]}, head {x.n_inj_head.iloc[0]}, "
          f"regular side plays {x.n_reg_plays.iloc[0]:,}, DEV diag regular pg {x.dev_diag_reg_pg.iloc[0]} ===")
    print(x[show].to_string(index=False))
print("\nSELECTION\n", S.round(3).to_string(index=False))

# ---------------- overlap (Jaccard on regular side plays and on injury plays) ----------------
O = pd.read_csv(os.path.join(OUT, "e1_overlap.csv"))
O["jaccard"] = O.n_ab / (O.n_a + O.n_b - O.n_ab).replace(0, np.nan)
O["share_a_in_b"] = O.n_ab / O.n_a.replace(0, np.nan)
O.round(4).to_csv(os.path.join(OUT, "overlap_jaccard.csv"), index=False)
