"""SA5 - S4 under a broader 'violent' definition (DEV 2009-2023 ONLY). Exploratory.
The frozen definition (sack, or qb_hit with a defensive RTP/UR/lowering-the-head foul) leaves every unflagged hit in
the 'quiet' baseline. Here violent = any recorded hit on the dropback (sack OR qb_hit OR defensive RTP/UR/LTH foul),
and, separately, unflagged hits are dropped from the quiet baseline.
Usage: /usr/local/bin/python3 audit/scoreboard_adversarial/sa5_violence_definition.py
"""
import os, sys, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import sa_common as S
p, db = S.build()
assert p.season.max() <= 2023 and db.season.max() <= 2023
d = S.s4_frame(db); dd = d[d.diag == 1]
L = []
def rep(lab, x, viol="violent"):
    o = S.did(x, viol=viol); c = S.did_cl(x, viol=viol)
    L.append(f"{lab}: DiD {100*o['did']:+.1f} pp | indep p {o['p']:.3f} | game-clustered p {c[2]:.3f} | cells {o['cells']}")
rep("frozen (sack or flagged hit)", dd)
rep("broad: any recorded hit (sack, qb_hit, or defensive RTP/UR/LTH foul)", dd, viol="anyhit")
rep("frozen violent vs quiet with unflagged hits removed from the baseline", dd[dd.quiet_hit == 0])
rep("unflagged hits only vs no-hit dropbacks (sacks/flagged hits removed)", dd[dd.violent == 0], viol="quiet_hit")
a = d[d.qtr <= 3]
L.append("All QB-games Q1-3 (null check) under the broad definition:")
o = S.did(a, viol="anyhit"); L.append(f"  DiD {100*o['did']:+.2f} pp, p {o['p']:.3f}")
open(os.path.join(S.OUT, "sa5_violence_definition.txt"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
