#!/usr/bin/env python3
"""A7 (Task 5): lower-body placebo for removal. Run the S4 DiD (prereg definitions)
on DEV QB-games attributed to a lower-body injury episode (e3 LOW regex) instead
of a concussion. If removal shows the same stakes-dependence after injuries in
general, the S4 finding is about injury, not concussion specifically."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

db, g, qb_ep = load_tables()
strict = strict_set(qb_ep)
low_s, low_b = lower_body_sets()
d2 = removal_frame(db, k=2)
d2["band"] = band((d2["wp"] - 0.5).abs())
key3 = list(zip(d2.passer_player_id, d2.season, d2.week))
d2["conc"] = [int(k in strict) for k in key3]
rows = []
print("=== A7: S4 DiD in lower-body-injury QB-games (DEV 2009-2023) ===")
for lname, lset in [("LOWER strict W-1", low_s), ("LOWER W/W-1", low_b), ("CONCUSSION strict W-1 (S4, ref)", strict)]:
    d2["grp"] = [int(k in lset) for k in key3]
    sub = d2[(d2.grp == 1) & ((d2.conc == 0) | lname.startswith("CONC"))]
    for q in ("all", "Q1-3"):
        x = sub[sub.qtr <= 3] if q == "Q1-3" else sub
        x = x[x.band != "MID"]
        r = did_cells(x)
        v = x.violent.values; de = (x.band == "DECIDED").astype(int).values
        b, se, G = cluster_ols(x.miss.values, np.column_stack([np.ones(len(x)), v, de, v * de]), x.game_id.values)
        nqb = x.drop_duplicates(["game_id", "passer_player_id"]).shape[0]
        print(f"\n--- {lname}, {q} ---  QB-games {nqb}")
        print(f"  cells {r['cells']}")
        print("  rates " + ", ".join(f"{k}={v_:.3f}" for k, v_ in r["rates"].items()))
        print(f"  DiD {r['did']:+.4f}  p_indep {r['p']:.4f} | clustered se {se[3]:.4f} p {pval(b[3]/se[3]):.4f}")
        rows.append(dict(group=lname, quarters=q, qb_games=nqb, did=r["did"], p_indep=r["p"],
                         se_cl=se[3], p_cl=pval(b[3] / se[3]), n_viol_decided=r["cells"][("DECIDED", 1)],
                         n_viol_close=r["cells"][("CLOSE", 1)]))
pd.DataFrame(rows).to_csv(os.path.join(OUT, "a7_lowerbody_removal_dev.csv"), index=False)
print("\nsaved audit/out/a7_lowerbody_removal_dev.csv")

# direct test: is the stakes-dependence larger after concussion than after lower-body injury?
# triple interaction miss ~ violent*decided*conc on concussion + lower-body (strict) QB-games
print("\n--- DDD: concussion vs lower-body (strict W-1), clustered by game ---")
d2["low"] = [int(k in low_s) for k in key3]
for q in ("all", "Q1-3"):
    x = d2[((d2.conc == 1) | (d2.low == 1)) & (d2.band != "MID")]
    x = x[x.qtr <= 3] if q == "Q1-3" else x
    v = x.violent.values; de = (x.band == "DECIDED").astype(int).values; c = x.conc.values
    X = np.column_stack([np.ones(len(x)), v, de, c, v * de, v * c, de * c, v * de * c])
    b, se, G = cluster_ols(x.miss.values, X, x.game_id.values)
    print(f"  {q}: DDD (conc - lower) {b[7]:+.4f}  se {se[7]:.4f}  p {pval(b[7]/se[7]):.4f}  (G={G})")
    rows.append(dict(group="DDD concussion - lower(strict)", quarters=q, qb_games=np.nan, did=b[7], p_indep=np.nan,
                     se_cl=se[7], p_cl=pval(b[7] / se[7]), n_viol_decided=np.nan, n_viol_close=np.nan))
pd.DataFrame(rows).to_csv(os.path.join(OUT, "a7_lowerbody_removal_dev.csv"), index=False)
