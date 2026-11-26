#!/usr/bin/env python3
"""A5 (Task 3): S3 event study and lower-body negative control, DEV, with scrambles.
Universes:
  U0  prereg dropbacks (tables/; scrambles absent because passer_player_id is NA)
  U1  + scrambles (rusher_player_id when qb_scramble==1) count toward EPA
  U2  U1 + a scramble with a defensive roughing/UR/lowering-head penalty is violent
Groups: DIAG = strict W-1 concussion; LOWER = lower-body episode (not DIAG);
STAY = everything else (as in prereg/final_run.py, STAY = not strict-diagnosed).
LOWER is shown under strict W-1 attribution (matches S3) and under the W/W-1
attribution used in experiments/e3_power.py (the README's p = 0.47 number).
Limitation: QB slides / hits on scrambles without a flag are not identifiable."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

db, g, qb_ep = load_tables()
strict = strict_set(qb_ep)
low_s, low_b = lower_body_sets()
pbp = load_raw_pbp(RAWCOLS)
u1 = dropbacks_with_scrambles(pbp, scramble_violent=False)
u2 = dropbacks_with_scrambles(pbp, scramble_violent=True)
print(f"scrambles added: {int((u1.qb_scramble==1).sum())}; scramble plays newly violent in U2: "
      f"{int(u2.violent.sum() - u1.violent.sum())}")

def labels_for(frame, qb_col, lowset):
    gk = frame.drop_duplicates(["game_id", qb_col])[["game_id", qb_col, "season", "week"]]
    lab = {}
    for r in gk.itertuples(index=False):
        k = (r[1], r[2], r[3])
        lab[(r[0], r[1])] = "DIAG" if k in strict else ("LOWER" if k in lowset else "STAY")
    return lab

rows = []
print("=== A5: S3 with scrambles + lower-body control (DEV 2009-2023) ===")
for uname, frame, qcol in [("U0 prereg dropbacks", db, "passer_player_id"),
                           ("U1 +scrambles (EPA)", u1, "qb"),
                           ("U2 +scrambles (EPA + flagged scramble hits violent)", u2, "qb")]:
    for lname, lset in [("strict W-1", low_s), ("W/W-1 (e3)", low_b)]:
        res = e1_deltas(frame, labels_for(frame, qcol, lset), qb_col=qcol)
        dS = diff_test(res, "DIAG"); lS = diff_test(res, "LOWER"); dl = diff_test(res, "DIAG", "LOWER")
        print(f"\n--- {uname} | LOWER attribution {lname} ---")
        print(res.groupby("group")["delta"].agg(["size", "mean", "sem"]).round(4).to_string())
        print(f"  DIAG-STAY  {dS['diff']:+.4f} (n={dS['n']})  z {dS['z']:.2f}  p {dS['p']:.4f}")
        print(f"  LOWER-STAY {lS['diff']:+.4f} (n={lS['n']})  z {lS['z']:.2f}  p {lS['p']:.4f}")
        print(f"  DIAG-LOWER {dl['diff']:+.4f}               z {dl['z']:.2f}  p {dl['p']:.4f}")
        rows.append(dict(universe=uname, lower_attr=lname, diag_stay=dS["diff"], diag_n=dS["n"], diag_p=dS["p"],
                         lower_stay=lS["diff"], lower_n=lS["n"], lower_p=lS["p"],
                         diag_lower=dl["diff"], diag_lower_p=dl["p"]))
pd.DataFrame(rows).to_csv(os.path.join(OUT, "a5_scrambles_s3_dev.csv"), index=False)
print("\nsaved audit/out/a5_scrambles_s3_dev.csv")
