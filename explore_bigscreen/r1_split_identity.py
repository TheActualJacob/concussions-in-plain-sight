#!/usr/bin/env python3
"""R1: enumerate repeat-concussion splits across all DEV QB episodes. IDENTITY FIELDS ONLY (RULE_S3_ROBUSTNESS.md).

Reads injury listing rows and dropback presence (who dropped back in which game). Computes nothing about win
probability, violent hits, removal, EPA or finishing. No names written.
Usage: /usr/local/bin/python3 -W ignore explore_bigscreen/r1_split_identity.py > explore_bigscreen/out/r1_split_identity.txt
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r0_common as rc  # noqa: E402

B = rc.build(extra_cols=(), with_removal=False)
C, S = B["C"], B["S"]
inj = C.inj
rc.hc.assert_dev(inj)

print("=== R1: repeat-concussion splits (gap-2 pairs with a QB dropback in the week between), DEV 2009-2023 ===")
print(f"split keys, frozen 'oncussion' pattern (pre-registered fields, eval-only listing removed): {len(B['sp_o'])}")
print(f"split keys, 'Head' pattern (all four fields, eval-only listing removed): {len(B['sp_h'])}")
print(f"Head-only split keys: {len(B['head_only'])}")
print(f"split keys added to (m): {len(B['split_add'])}\n")
cols = ["week", "team", "position", "report_primary_injury", "report_secondary_injury", "report_status",
        "practice_primary_injury", "practice_secondary_injury", "practice_status"]
for k in sorted(set(B["sp_o"]) | set(B["sp_h"]), key=lambda x: (x[1], x[2])):
    gid, team = C.game_of(k)
    info = B["sp_o"].get(k) or B["sp_h"].get(k)
    src = "oncussion" if k in B["sp_o"] else "Head-only"
    print(f"{gid:18s} {team:4s} gsis {k[0]} | source {src} | listings wk {info['prev_listing_week']} and "
          f"wk {info['new_listing_week']}, none in wk {k[2]} (QB dropped back in wk {k[2]}) | "
          f"in (b+fixes) {k in S['b_fixes']} | in (d) {k in S['d']} | added to (m) {k in B['split_add']}")
    rows = inj[(inj.gsis_id == k[0]) & (inj.season == k[1]) & inj.week.between(info["prev_listing_week"] - 2,
                                                                                   info["new_listing_week"] + 1)]
    print(rows[cols].sort_values("week").to_string(index=False))
    print()
print({s: len(v) for s, v in S.items()})
print("(d+split) == (d):", S["d_split"] == S["d"])
print("(m) - (b+fixes):", sorted(C.game_of(k)[0] for k in S["m"] - S["b_fixes"]))
print("(d) - (m):", sorted(C.game_of(k)[0] for k in S["d"] - S["m"]))
print("(m) - (d):", sorted(C.game_of(k)[0] for k in S["m"] - S["d"]))

# every gap-2 pair in QB concussion listings (either pattern), and why it was or was not split -- identity only
print("\nAll gap-2 pairs in QB concussion listings (Head pattern, all fields, eval-only removed):")
import numpy as np  # noqa: E402
m = rc.sb.conc_mask(inj, rc.sb.FIELDS_ALL, rc.hc.HEAD_PAT)
m &= ~np.logical_or.reduce([inj[f].fillna("").str.lower().eq(rc.hc.EVAL_TXT).values for f in rc.sb.FIELDS_ALL])
c = inj.loc[m & (inj.position == "QB"), ["gsis_id", "season", "week", "team"]]
teamweeks = C.teamweeks
n = 0
for (pid, s), x in c.groupby(["gsis_id", "season"]):
    wks = sorted(set(x.week.astype(int)))
    for w0, w1 in zip(wks[:-1], wks[1:]):
        if w1 - w0 != 2:
            continue
        n += 1
        team = x[x.week == w1].team.iloc[0]
        played = (team, int(s), w1 - 1) in teamweeks
        k = (pid, int(s), w1 - 1)
        why = ("SPLIT (QB dropped back in week between)" if k in C.qbg else
               ("team bye in week between" if not played else "team played, QB had no dropback"))
        print(f"  gsis {pid} {s} team {team}: listed wk {w0} and wk {w1} -> {why}")
print(f"gap-2 pairs: {n}")
