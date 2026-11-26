#!/usr/bin/env python3
"""H2: build the label sets fixed in RULE.md and list every QB-game that differs from the paper labels (a).
DEV 2009-2023 ONLY (sb_common loaders assert season <= 2023; tables/ is never read).
Usage: /usr/local/bin/python3 -W ignore explore_headlabels/h2_labels.py > explore_headlabels/out/h2_labels.txt"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hcommon import *  # noqa: F401,F403

C = Ctx(with_removal=False)
print("=== H2: label sets (DEV 2009-2023) ===")
print(f"pbp seasons {C.p.season.min()}-{C.p.season.max()}; injury seasons {C.inj.season.min()}-{C.inj.season.max()}")
for s in SETS:
    k = C.sets[s]
    print(f"  {SET_LABEL[s]:42s} QB-games {len(k):3d} | 2009-12 {sum(x[1] <= 2012 for x in k):3d} | "
          f"2013-23 {sum(x[1] >= 2013 for x in k):3d}")
print("\n'Head'-listed QB-games (strict W-1) and news class:")
rows = []
for k in sorted(C.head_add, key=lambda x: (x[1], x[2])):
    gid, team = C.game_of(k)
    print(f"  {gid:18s} {team:4s} {k[0]}  {C.head_class[k]}")
for s in SETS:
    for k in C.sets[s]:
        gid, team = C.game_of(k)
        rows.append(dict(set=s, game_id=gid, team=team, gsis_id=k[0], season=k[1], week=k[2],
                         source=("head_" + C.head_class[k]) if k in C.head_add else
                                ("bye_W-2" if k in C.fix_added else "oncussion")))
print("\nfix: keys dropped from (a) by the evaluation-only fix:",
      [C.game_of(k)[0] for k in sorted(C.fix_dropped)])
print("fix: keys added by the bye-week W-2 attribution:", [C.game_of(k)[0] for k in sorted(C.fix_added)])
out = pd.DataFrame(rows).sort_values(["set", "season", "week", "game_id"])
out.to_csv(os.path.join(OUTD, "h2_label_sets.csv"), index=False)
print("\nsaved explore_headlabels/out/h2_label_sets.csv")
