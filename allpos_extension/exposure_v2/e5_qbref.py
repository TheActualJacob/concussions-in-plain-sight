#!/usr/bin/env python3
"""e5_qbref.py — benchmark: the same yardsticks (Y1 injury-play sensitivity, Y2 flagged share) for the QB study's
frozen exposure (QB sacked or hit as passer), on DEV games 2016-2023. Starter QB-games = part_started & offense.
Purpose: show how broad the exposure was in the QB study whose S4 the extension generalises. Outcome-free."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ecommon import *

dev, _ = load_split()
pg = load_pg(dev)
st = set(zip(pg.game_id[pg.part_started & (pg.part_side == "O")], pg.gsis_id[pg.part_started & (pg.part_side == "O")]))
k1 = n1 = k2 = n2 = 0
for y in SEASONS:
    pp = read_pp(y, ["position", "side", "is_st", "is_passer", "sacked_qb", "passer_hit", "inj_mention",
                     "inj_mention_jersey"], dev)
    pp = pp[(pp.position == "QB") & (pp.side == "O") & ~pp.is_st.fillna(False).astype(bool)]
    v = (pp.sacked_qb.fillna(False) | pp.passer_hit.fillna(False)).astype(bool)
    inj = (pp.inj_mention.fillna(False) | pp.inj_mention_jersey.fillna(False)).astype(bool)
    s = np.array([k in st for k in zip(pp.game_id, pp.gsis_id)])
    k1 += int((v & inj).sum()); n1 += int(inj.sum())
    k2 += int((v & s).sum()); n2 += int(s.sum())
r = dict(code="QB frozen violent (sacked or hit as passer)", n_inj=n1, Y1_inj_sens=k1 / n1, Y1_ci=wilson(k1, n1),
         n_starter_plays=n2, Y2_flag_share=k2 / n2, lift=(k1 / n1) / (k2 / n2), J=k1 / n1 - k2 / n2)
print(r)
pd.DataFrame([r]).round(4).to_csv(os.path.join(OUT, "e5_qbref.csv"), index=False)
