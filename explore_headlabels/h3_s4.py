#!/usr/bin/env python3
"""H3: S4 scoreboard difference-in-differences under each label set (RULE.md), full dev window and by era.
Definitions are audit/scoreboard_audit/sb_common.py unchanged (dropbacks, violent, removal k=2, bands
CLOSE |wp-.5|<=.20 / DECIDED >.35, DiD with independent-binomial and CR1-clustered p). DEV 2009-2023 ONLY.
Usage: /usr/local/bin/python3 -W ignore explore_headlabels/h3_s4.py > explore_headlabels/out/h3_s4.txt"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hcommon import *  # noqa: F401,F403

C = Ctx()
d = C.d
CELLS = ["DECIDED-V", "DECIDED-Q", "CLOSE-V", "CLOSE-Q"]


def sub(keys):
    return d[[k in keys for k in zip(d.passer_player_id, d.season, d.week)]]


def run(x):
    r = sb.did(x, cluster="game_id")
    rq = sb.did(x, cluster="passer_player_id")
    nq = x[["game_id", "passer_player_id"]].drop_duplicates().shape[0]
    return r, rq, nq


print("=== H3: S4 under head-label sets (DEV 2009-2023) ===")
rows = []
for s in SETS:
    x = sub(C.sets[s])
    for era, sel in (("2009-2023", x.season > 0), ("2009-2012", x.season <= 2012), ("2013-2023", x.season >= 2013)):
        r, rq, nq = run(x[sel])
        print(f"[{SET_LABEL[s]} | {era}] QB-games {nq}: {sb.fmt(r)} | QB-cl p {rq['p_cl']:.3f}")
        rows.append(dict(set=s, era=era, qb_games=nq, did=r["did"], p_indep=r["p_indep"], p_game=r["p_cl"],
                         G_game=r["G"], p_qb=rq["p_cl"],
                         **{f"n_{c}": r["n"][c] for c in CELLS}, **{f"k_{c}": r["k"][c] for c in CELLS}))
    print()
R = pd.DataFrame(rows)
R.to_csv(os.path.join(OUTD, "h3_s4.csv"), index=False)

# reproduction checks against audit/scoreboard_audit/REPORT.md (M1 table)
chk = R[R.era == "2009-2023"].set_index("set")
assert round(100 * chk.loc["a", "did"], 1) == 15.5 and round(chk.loc["a", "p_game"], 3) == 0.037
assert round(100 * chk.loc["head_all", "did"], 1) == 9.5 and round(chk.loc["head_all", "p_game"], 3) == 0.176
assert round(100 * chk.loc["head_all_fixes", "did"], 1) == 6.1 and round(chk.loc["head_all_fixes", "p_game"], 3) == 0.348
print("reproduction checks vs audit REPORT (a = +15.5/0.037; all-Head = +9.5/0.176; all-Head+fixes = +6.1/0.348): OK")

# per-game contribution of the 15 'Head' games (computed only now, after RULE.md was written)
print("\nPer-game S4 rows of the 15 'Head' QB-games (analysable rows only, miss>=0, bands CLOSE/DECIDED):")
pg = []
for k in sorted(C.head_add, key=lambda x: (x[1], x[2])):
    gid, team = C.game_of(k)
    x = sub({k})
    x = x[(x.miss >= 0) & x.band.isin(["CLOSE", "DECIDED"])]
    cell = {c: (int(((x.band == c.split("-")[0]) & (x.violent == (1 if c.endswith("V") else 0))).sum()),
                int(x[(x.band == c.split("-")[0]) & (x.violent == (1 if c.endswith("V") else 0))].miss.sum()))
            for c in CELLS}
    print(f"  {gid:18s} {C.head_class[k]:22s} " + "  ".join(f"{c}:{n}/{m}" for c, (n, m) in cell.items()))
    pg.append(dict(game_id=gid, team=team, gsis_id=k[0], label_class=C.head_class[k],
                   **{f"n_{c}": cell[c][0] for c in CELLS}, **{f"k_{c}": cell[c][1] for c in CELLS}))
pd.DataFrame(pg).to_csv(os.path.join(OUTD, "h3_s4_head_games.csv"), index=False)
print("\nsaved explore_headlabels/out/h3_s4.csv, h3_s4_head_games.csv")
