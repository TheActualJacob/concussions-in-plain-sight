#!/usr/bin/env python3
"""A10 (extra): leave-one-diagnosed-game-out influence on S3 and S4 (DEV), plus
dropping 2023_08 Ridder (news: listing was a game-day concussion-evaluation
designation; team said he was not in protocol -> possible false-positive label)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

db, g, qb_ep = load_tables()
dk = sorted(set(zip(g.loc[g.diag == 1, "game_id"], g.loc[g.diag == 1, "passer_player_id"])))
lab_all = {(a, b): ("DIAG" if (a, b) in set(dk) else "STAY") for a, b in zip(g.game_id, g.passer_player_id)}
res = e1_deltas(db, lab_all)
d2 = removal_frame(db, k=2); d2["band"] = band((d2["wp"] - 0.5).abs())
d2 = d2[d2.band != "MID"]
d2["key"] = list(zip(d2.game_id, d2.passer_player_id))
dd = d2[d2.key.isin(set(dk))]

def s3_without(drop):
    r = res[~res.set_index(["game_id", "qb"]).index.isin(drop)]
    return diff_test(r, "DIAG")
def s4_without(drop):
    return did_cells(dd[~dd.key.isin(drop)])

base3, base4 = s3_without([]), s4_without([])
rows = []
for k in dk:
    a, b = s3_without([k]), s4_without([k])
    rows.append(dict(game_id=k[0], qb=k[1], s3=a["diff"], s3_p=a["p"], s4=b["did"], s4_p=b["p"]))
J = pd.DataFrame(rows)
J.to_csv(os.path.join(OUT, "a10_jackknife_dev.csv"), index=False)
print("=== A10: leave-one-diagnosed-game-out (DEV) ===")
print(f"S3 base {base3['diff']:+.4f} p {base3['p']:.4f} | LOO range [{J.s3.min():+.4f}, {J.s3.max():+.4f}] | max LOO p {J.s3_p.max():.4f}")
print(f"S4 base {base4['did']:+.4f} p {base4['p']:.4f} | LOO range [{J.s4.min():+.4f}, {J.s4.max():+.4f}] | max LOO p {J.s4_p.max():.4f}")
print("\nmost influential games for S4 (largest drop when removed):")
nm = g.drop_duplicates(["game_id", "passer_player_id"]).set_index(["game_id", "passer_player_id"])["passer_player_name"]
J["name"] = [nm.get((a, b), "") for a, b in zip(J.game_id, J.qb)]
print(J.sort_values("s4").head(5)[["game_id", "name", "s4", "s4_p"]].to_string(index=False))
# drop the top-k most influential S4 games cumulatively
order = J.sort_values("s4").apply(lambda r: (r.game_id, r.qb), axis=1).tolist()
for k in (1, 2, 3):
    r = s4_without(order[:k])
    print(f"  S4 dropping top-{k} influential games: {r['did']:+.4f} p {r['p']:.4f}")
rid = [k for k in dk if k[0] == "2023_08_ATL_TEN"]
a, b = s3_without(rid), s4_without(rid)
print(f"\ndrop Ridder 2023_08 (possible false positive): S3 {a['diff']:+.4f} p {a['p']:.4f} (n={a['n']}) | S4 {b['did']:+.4f} p {b['p']:.4f}")
