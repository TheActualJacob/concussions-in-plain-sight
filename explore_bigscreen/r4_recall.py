#!/usr/bin/env python3
"""R4: recall of each label set against the independent news enumeration (CONFIRMED same-game QB concussions,
out/m1_enum_matched.csv), and whether each one missing from (m) is the team's season-final game. DEV 2009-2023 ONLY.
Labels and identity fields only; no outcome is computed. No names written.
Usage: /usr/local/bin/python3 -W ignore explore_bigscreen/r4_recall.py > explore_bigscreen/out/r4_recall.txt
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r0_common as rc  # noqa: E402
import pandas as pd  # noqa: E402

B = rc.build(extra_cols=(), with_removal=False)
C, S = B["C"], B["S"]
rc.hc.assert_dev(C.p)
p = C.p
last = {}
for t in ("home_team", "away_team"):
    for (team, s), w in p.groupby([t, "season"]).week.max().items():
        last[(team, s)] = max(last.get((team, s), 0), int(w))
m1 = pd.read_csv(os.path.join(rc.OUT, "m1_enum_matched.csv"))
c = m1[(m1.confidence == "CONFIRMED") & m1.game_id.notna()]
print(f"=== R4: CONFIRMED same-game QB concussions in the independent news enumeration: {len(c)} ===")
for s in ("a", "b_fixes", "m", "d", "d_fix"):
    n_in = sum(B["game_key"].get((g, q)) in S[s] for g, q in zip(c.game_id, c.gsis_id))
    print(f"{rc.LBL[s]:45s} contains {n_in} of {len(c)}")
print("\nCONFIRMED enumerated concussions not in (m):")
miss = c[[B["game_key"].get((g, q)) not in S["m"] for g, q in zip(c.game_id, c.gsis_id)]]
for r in miss.itertuples():
    k = B["game_key"].get((r.game_id, r.gsis_id))
    if k is None:
        print(f"  {r.game_id}: no QB-game key (the QB had no dropback with an identified passer id)")
        continue
    team = C.game_of(k)[1]
    print(f"  {r.game_id} {team}: week {k[2]}, team's last game week {last[(team, k[1])]}, "
          f"season-final {k[2] == last[(team, k[1])]}")
