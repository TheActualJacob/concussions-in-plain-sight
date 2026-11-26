"""SA4 - is the DECIDED state a consequence of the (impaired) QB's own play? DEV 2009-2023 ONLY. Exploratory.

For violent dropbacks in diagnosed games: state at the QB's first dropback and first violent hit, prior violent hits,
and the QB's mean EPA per dropback earlier in the same game; same quantities for undiagnosed QB-games in the same
cells. Then adds prior in-game EPA (and its interaction with violent) to the S4 LPM.
Usage: /usr/local/bin/python3 audit/scoreboard_adversarial/sa4_endogenous_state.py
"""
import os, sys, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import sa_common as S

p, db = S.build()
assert p.season.max() <= 2023 and db.season.max() <= 2023
db = db.sort_values(["game_id", "play_id"]).copy()
g = db.groupby(["game_id", "passer_player_id"])
db["k"] = g.cumcount()
db["prior_viol"] = g.violent.cumsum() - db.violent
db["prior_epa"] = (g.epa.cumsum() - db.epa) / db.k.replace(0, np.nan)
db["wp_first_db"] = g.wp.transform("first")
fv = db[db.violent == 1].groupby(["game_id", "passer_player_id"]).wp.first().rename("wp_first_viol")
db = db.join(fv, on=["game_id", "passer_player_id"])
d = S.s4_frame(db)
d["side"] = np.where(d.band == "CLOSE", "CLOSE", np.where(d.wp < 0.5, "TRAIL", "LEAD"))
L = []
v = d[d.violent == 1].copy()
v["started_close"] = ((v.wp_first_db - 0.5).abs() <= 0.2).astype(int)
v["close_at_first_viol"] = ((v.wp_first_viol - 0.5).abs() <= 0.2).astype(int)
t = v.groupby(["diag", "side", "miss"]).agg(n=("miss", "size"), prior_viol=("prior_viol", "mean"),
                                           prior_epa=("prior_epa", "mean"), started_close=("started_close", "mean"),
                                           close_at_first_viol=("close_at_first_viol", "mean"))
L.append("Violent dropbacks: means by diagnosed x side x removal")
L.append(t.round(3).to_string())
dd = d[d.diag == 1].copy()
dd = dd[dd.prior_epa.notna()]
vv = dd.violent.values.astype(float); de = (dd.band == "DECIDED").values.astype(float)
for lab, extra in [("base (rows with prior EPA)", []), ("+ prior in-game EPA x violent", ["prior_epa"]),
                   ("+ prior EPA + prior violent hits (x violent)", ["prior_epa", "prior_viol"])]:
    cols = [np.ones(len(dd)), vv, de, vv * de]
    for e in extra:
        cols += [dd[e].values, vv * dd[e].values]
    b, se, G = S.cluster_ols(dd.miss.values, np.column_stack(cols), dd.game_id.values)
    L.append(f"LPM {lab}: violent x decided {100*b[3]:+.1f} pp, game-clustered p {S.pval(b[3]/se[3]):.3f}, G {G}")
open(os.path.join(S.OUT, "sa4_endogenous_state.txt"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
