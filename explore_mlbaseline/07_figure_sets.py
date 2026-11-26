#!/usr/bin/env python3
"""07 (added 2026-11-19 for paper Figure 1; no new specification). DEV 2009-2023 ONLY.

The primary statistic P of PRESPEC.md (post-hit mean residual, DIAG - STAY, Welch) for the five label sets that
paper Figure 1 shows: (a), (b) = (a) + the 14 news-confirmed "Head" games, (b+fixes), (m), (d-fix). Label set (b)
was not one of the four reported sets in 04_estimates.py; its games were excluded from model training like every
other label set (PRESPEC.md section 3), so the same cross-fitted predictions apply.
Reads only the cached out/ files. Writes out/07_figure_sets.csv and prints the same rows.
Usage: /usr/local/bin/python3 -W ignore explore_mlbaseline/07_figure_sets.py > explore_mlbaseline/out/07_figure_sets.log
"""
import pandas as pd

import mlcommon as mc

db, fr, S, low, excl = mc.load_cached()
js = mc.load_json("sets.json")
S = dict(S)
S["b"] = mc.list_to_keys(js["ctx_sets"]["b"])
pr = pd.read_parquet(mc.os.path.join(mc.OUT, "preds.parquet"))
mc.assert_dev(pr)
assert (pr.game_id.values == db.game_id.values).all() and (pr.play_id.values == db.play_id.values).all()
db = db.assign(res=db.qb_epa.values - pr.pred_primary.values, qb=db.passer_player_id.values)
F = fr[fr.in_primary][["game_id", "qb", "season", "week", "anchor_idx"]]
assert len(F) == 5720
R = db.merge(F[["game_id", "qb", "anchor_idx"]], on=["game_id", "qb"], how="inner")
y = R[R.qb_db_idx > R.anchor_idx].groupby(["game_id", "qb"]).res.mean().rename("y").reset_index()
f = F.merge(y, on=["game_id", "qb"])
main = pd.read_csv(mc.os.path.join(mc.OUT, "04_main.csv")).set_index("set")
rows = []
for s in ["a", "b", "b_fixes", "m", "d_fix"]:
    grp = mc.groups_for(f, S[s], low)
    w = mc.welch(f[grp == "DIAG"].y, f[grp == "STAY"].y)
    if s in main.index:                                   # must reproduce 04_main.csv exactly
        assert abs(w["est"] - main.loc[s, "P_est"]) < 1e-9 and abs(w["se"] - main.loc[s, "P_se"]) < 1e-9, s
    rows.append(dict(set=s, n_labelled=len(S[s]), n_diag=w["n_a"], n_stay=w["n_b"], est=w["est"], se=w["se"],
                     lo=w["lo"], hi=w["hi"], p=w["p"]))
    print(f"{s:8s} labelled {len(S[s]):3d} | in frame {w['n_a']:2d} vs {w['n_b']} | P {w['est']:+.4f} "
          f"(95% CI {w['lo']:+.4f} to {w['hi']:+.4f}; p {w['p']:.6f})")
pd.DataFrame(rows).to_csv(mc.os.path.join(mc.OUT, "07_figure_sets.csv"), index=False)
print("reproduces 04_main.csv for a, b_fixes, m, d_fix: OK")
