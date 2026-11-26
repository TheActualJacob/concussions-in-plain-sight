#!/usr/bin/env python3
"""A8 (Task 6): bye-week attribution. Strict rule: episode first listed in week W ->
the QB's game in W-1. Extension: if the QB has no game in W-1 AND his team had no
game in W-1 (bye, checked against the play-by-play schedule), the QB's game in W-2
counts. Re-runs S1, S2 (v1 method), S3, S4 on DEV with the extended attribution."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

db, g, qb_ep = load_tables()
strict = strict_set(qb_ep)
games = set(zip(g.passer_player_id, g.season, g.week))
team_wk = set(zip(db.posteam, db.season, db.week))
qb_team = g.drop_duplicates(["passer_player_id", "season", "week"]).set_index(["passer_player_id", "season", "week"])["posteam"]
added = []
for r in qb_ep.itertuples():
    k1 = (r.gsis_id, r.season, r.start_week - 1)
    k2 = (r.gsis_id, r.season, r.start_week - 2)
    if k1 in games or k2 not in games:
        continue
    team = qb_team.loc[k2]
    if (team, r.season, r.start_week - 1) not in team_wk:
        added.append(k2)
ext = strict | set(added)
print("=== A8: bye-week attribution extension (DEV 2009-2023) ===")
print(f"episodes gaining a W-2 game via a team bye in W-1: {len(added)}")
for k in added:
    row = g[(g.passer_player_id == k[0]) & (g.season == k[1]) & (g.week == k[2])].iloc[0]
    print(f"  {row.game_id} {row.passer_player_name} n_db={row.n_db} exited_v1={row.exited}")

def run(dset, label):
    gg = g.copy()
    gg["diag"] = [int(k in dset) for k in zip(gg.passer_player_id, gg.season, gg.week)]
    d = gg[gg.diag == 1].drop_duplicates(["game_id", "passer_player_id"])
    fin = int((d.exited == 0).sum())
    nm = 0
    for gi in d.itertuples():
        plays = db[(db.game_id == gi.game_id) & (db.passer_player_id == gi.passer_player_id)]
        if not any(m.group(3).strip().lower() == str(gi.passer_player_name).lower()
                   for s in plays["desc"].fillna("") for m in PAT.finditer(s)):
            nm += 1
    lab = {(a, b): ("DIAG" if c else "STAY") for a, b, c in zip(gg.game_id, gg.passer_player_id, gg.diag)}
    s3 = diff_test(e1_deltas(db, lab), "DIAG")
    dk = set(zip(d.game_id, d.passer_player_id))
    d2 = removal_frame(db, k=2); d2["band"] = band((d2["wp"] - 0.5).abs())
    x = d2[[k in dk for k in zip(d2.game_id, d2.passer_player_id)]]
    x = x[x.band != "MID"]
    s4 = did_cells(x)
    v = x.violent.values; de = (x.band == "DECIDED").astype(int).values
    b, se, G = cluster_ols(x.miss.values, np.column_stack([np.ones(len(x)), v, de, v * de]), x.game_id.values)
    print(f"\n--- {label} ---")
    print(f"  S1 diagnosed {len(d)} | finished {fin} ({fin/len(d):.1%})")
    print(f"  S2 (v1 method) no mention {nm}/{len(d)} ({nm/len(d):.1%})")
    print(f"  S3 DIAG-STAY {s3['diff']:+.4f} (n={s3['n']}) p {s3['p']:.4f}")
    print(f"  S4 DiD {s4['did']:+.4f} p_indep {s4['p']:.4f} | clustered p {pval(b[3]/se[3]):.4f}")
    return dict(spec=label, n_diag=len(d), finished=fin, s2_nomention=nm, s3=s3["diff"], s3_n=s3["n"], s3_p=s3["p"],
                s4=s4["did"], s4_p=s4["p"], s4_p_cl=pval(b[3] / se[3]))

out = [run(strict, "strict W-1 (prereg)"), run(ext, "strict + bye-week W-2")]
pd.DataFrame(out).to_csv(os.path.join(OUT, "a8_bye_attribution_dev.csv"), index=False)
print("\nsaved audit/out/a8_bye_attribution_dev.csv")
