#!/usr/bin/env python3
"""H1: identify the QB (gsis_id + team) behind each of the 15 QB-games that a 'Head'/'Headache' injury-report
listing adds to the strict W-1 labels (audit/scoreboard_audit REPORT.md, finding M1). DEV 2009-2023 ONLY.

Outputs ONLY identity + injury-report listing information (no band, violent-hit, removal, EPA or finishing data),
so the news check in step 1 stays blind to each game's contribution to the outcomes.

Reuses audit/scoreboard_audit/sb_common.py (dev-only loaders that assert season <= 2023). Does not read tables/.
Usage: /usr/local/bin/python3 explore_headlabels/h1_identify.py > explore_headlabels/out/h1_identify.txt
"""
import os, sys
H_DIR = os.path.dirname(os.path.abspath(__file__))
H_ROOT = os.path.dirname(H_DIR)
sys.path.insert(0, os.path.join(H_ROOT, "audit", "scoreboard_audit"))
from sb_common import *  # noqa: E402,F403  (dev-only loaders; NB defines its own HERE/ROOT/OUT -> not used)

OUTD = os.path.join(H_DIR, "out")
assert OUTD.endswith("explore_headlabels/out")
os.makedirs(OUTD, exist_ok=True)
HEAD_PAT = r"oncussion|^Head$|^Headaches?$"

p = load_pbp(["game_id", "season", "week", "posteam", "home_team", "away_team", "qb_dropback",
              "passer_player_id", "passer_player_name"])
assert_dev(p)
inj = load_inj()
assert_dev(inj)

k0 = strict_keys(episodes(inj, conc_mask(inj)))
kh = strict_keys(episodes(inj, conc_mask(inj, FIELDS_ALL, HEAD_PAT)))
d = p[(p.qb_dropback == 1) & p.passer_player_id.notna()]
qbg = (d.groupby(["passer_player_id", "season", "week"])
        .agg(game_id=("game_id", "first"), posteam=("posteam", "first"),
             name=("passer_player_name", lambda s: s.mode().iloc[0]))
        .reset_index())
qbg_keys = set(zip(qbg.passer_player_id, qbg.season, qbg.week))
add = sorted((kh - k0) & qbg_keys)
rem = sorted((k0 - kh) & qbg_keys)
print(f"=== H1: QB-games added by 'Head' listings (DEV) === added {len(add)}, removed {len(rem)}")
assert len(rem) == 0

rows = []
for (pid, s, w) in add:
    g = qbg[(qbg.passer_player_id == pid) & (qbg.season == s) & (qbg.week == w)].iloc[0]
    opp = [t for t in g.game_id.split("_")[2:] if t != g.posteam]
    li = inj[(inj.gsis_id == pid) & (inj.season == s) & (inj.week.between(w - 1, w + 3))].sort_values("week")
    lst = []
    for r in li.itertuples():
        lst.append(f"wk{r.week} {r.team} {r.position} status={r.report_status} rep1={r.report_primary_injury} "
                   f"rep2={r.report_secondary_injury} pr1={r.practice_primary_injury} "
                   f"pr2={r.practice_secondary_injury} practice={r.practice_status}")
    rows.append(dict(game_id=g.game_id, season=int(s), week=int(w), team=g.posteam, opponent="|".join(opp),
                     gsis_id=pid, passer_name=g["name"], listing_week=int(w) + 1, listings=" || ".join(lst)))
    print(f"\n{g.game_id}  gsis {pid}  team {g.posteam}  name {g['name']}  (listing week {w + 1})")
    for x in lst:
        print("   ", x)

out = pd.DataFrame(rows)
out.to_csv(os.path.join(OUTD, "h1_head_qbgames.csv"), index=False)
print(f"\nsaved {os.path.relpath(os.path.join(OUTD, 'h1_head_qbgames.csv'), H_ROOT)}")
