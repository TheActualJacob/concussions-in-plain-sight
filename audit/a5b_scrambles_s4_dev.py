#!/usr/bin/env python3
"""A5b (Task 3 extension): S4 removal DiD on DEV diagnosed games when the dropback
universe includes scrambles (U1) and flagged scramble hits count as violent (U2).
Scramble omission affects S4's 'miss' outcome too (a scramble is an unseen QB snap)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

db, g, qb_ep = load_tables()
strict = strict_set(qb_ep)
pbp = load_raw_pbp(RAWCOLS)
print("=== A5b: S4 with scrambles (DEV diagnosed) ===")
rows = []
for uname, frame in [("U0 prereg", db),
                     ("U1 +scrambles", dropbacks_with_scrambles(pbp, False).assign(passer_player_id=lambda x: x["qb"])),
                     ("U2 +scrambles, flagged scramble hits violent", dropbacks_with_scrambles(pbp, True).assign(passer_player_id=lambda x: x["qb"]))]:
    d2 = removal_frame(frame, k=2)
    d2["band"] = band((d2["wp"] - 0.5).abs())
    d2 = d2[[k in strict for k in zip(d2.passer_player_id, d2.season, d2.week)]]
    for q in ("all", "Q1-3"):
        x = d2[d2.qtr <= 3] if q == "Q1-3" else d2
        x = x[x.band != "MID"]
        r = did_cells(x)
        v = x.violent.values; de = (x.band == "DECIDED").astype(int).values
        b, se, G = cluster_ols(x.miss.values, np.column_stack([np.ones(len(x)), v, de, v * de]), x.game_id.values)
        print(f"  {uname:45s} {q:5s} DiD {r['did']:+.4f}  p_indep {r['p']:.4f}  p_cluster {pval(b[3]/se[3]):.4f}  cells {r['cells']}")
        rows.append(dict(universe=uname, quarters=q, did=r["did"], p_indep=r["p"], p_cl=pval(b[3] / se[3])))
pd.DataFrame(rows).to_csv(os.path.join(OUT, "a5b_scrambles_s4_dev.csv"), index=False)
