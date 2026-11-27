#!/usr/bin/env python3
"""x2_nfl_stats.py — EXPLORATORY Part A, NFL 2009-2023 (PRESPEC §3, N0-N6). Frozen e1/e2b, inputs changed only."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xcommon import *

verify_frozen_copies()
rows = []
def rec(sid, variant, r, kind="e1", note=""):
    if kind == "e1":
        rows.append(dict(league="NFL", id=sid, variant=variant, est=r["diff"], n=r["n_diag"], z=r["z"], p=r["p"], note=note))
        print(f"{sid:8s} {variant:48s} {fmt_e1(r)} {note}")
    else:
        cells = r.get("cells", {})
        n = cells.get(("CLOSE", 1), np.nan), cells.get(("DECIDED", 1), np.nan)
        rows.append(dict(league="NFL", id=sid, variant=variant, est=r["did"], n=f"viol C/D {n[0]}/{n[1]}", z=r["z"], p=r["p"],
                         note=note or str(cells)))
        print(f"{sid:8s} {variant:48s} {fmt_did(r)} {note}")

# ---------------- N0: pipeline check on the frozen pass-only tables ----------------
db = nfl_guard(pd.read_parquet(os.path.join(TAB, "qb_dropbacks.parquet")))
fg = nfl_guard(pd.read_parquet(os.path.join(TAB, "qb_games.parquet")))
strict, low = nfl_strict_set(), lower_body_strict_set()
fg["diag"] = [int(k in strict) for k in zip(fg.passer_player_id, fg.season, fg.week)]
fg["lower"] = [int((k in low) and (k not in strict)) for k in zip(fg.passer_player_id, fg.season, fg.week)]
print("=== N0 pipeline check (frozen tables, 2009-2023) ===")
o_s3 = e1(db, fg); rec("N0", "S3 frozen pass-only", o_s3)
o_s4 = e2b(db, fg, diag_only=True); rec("N0", "S4 diag DiD frozen", o_s4, "did")
o_nl = e2b(db, fg, diag_only=False, q13=True); rec("N0", "S4-null Q1-3 frozen", o_nl, "did")
assert abs(o_s3["diff"] - (-0.3325)) < 5e-4 and o_s3["n_diag"] == 35, "frozen S3 not reproduced"
assert abs(o_s4["did"] - 0.1548) < 5e-4, "frozen S4 not reproduced"
o_low = e1(db, with_diag(fg[fg.diag == 0], "lower")); rec("N0", "lower-body LOWER-STAY frozen (strict W-1)", o_low)
o_dl = e1(db, fg[(fg.diag == 1) | (fg.lower == 1)]); rec("N0", "DIAG-LOWER frozen (strict W-1)", o_dl)
o_ddd = e2b_ddd(db, fg); rec("N0", "DDD diag-undiag frozen", dict(o_ddd, cells={}), "did", note=f"undiag DiD {o_ddd['base']:+.4f}")

# ---------------- all-plays frames ----------------
perf = pd.read_parquet(os.path.join(FRAMES, "nfl_perf.parquet"))
rem = pd.read_parquet(os.path.join(FRAMES, "nfl_rem.parquet"))
g = pd.read_parquet(os.path.join(FRAMES, "nfl_g.parquet"))
assert perf.season.max() <= 2023 and rem.season.max() <= 2023
# rebuilt dropback-only frame reproduces the frozen numbers exactly
dbr = set_violent(perf[~perf.is_run], "violent_frozen")
r0 = e1(dbr, g); assert abs(r0["diff"] - o_s3["diff"]) < 1e-9 and r0["n_diag"] == o_s3["n_diag"], (r0, o_s3)
print(f"rebuilt dropback-only frame reproduces frozen S3 exactly: {r0['diff']:+.4f}")
assert_minside_equivalence(set_violent(perf, "violent_P"), g)

print("\n=== N1 S3 all plays ===")
res = {}
for v in ("P", "S1", "S2"):
    res[v] = e1(set_violent(perf, f"violent_{v}"), g)
    rec("N1", f"S3 all-plays violent={v}", res[v])

print("\n=== N1c components (all-plays P anchor) ===")
fP = set_violent(perf, "violent_P")
for comp, mask in (("pass", ~fP.is_run), ("run", fP.is_run)):
    cf = component_frame(fP, mask)
    rec("N1c", f"S3 {comp} component min3", e1(cf, g))
    rec("N1c", f"S3 {comp} component min1", e1_minside(cf, g, 1))

print("\n=== N2 lower-body control (all plays P, strict W-1) ===")
rec("N2", "LOWER-STAY all-plays P", e1(fP, with_diag(g[g.diag == 0], "lower")))
rec("N2", "DIAG-LOWER all-plays P", e1(fP, g[(g.diag == 1) | (g.lower == 1)]))

print("\n=== N3/N4/N5 removal (all-snaps frame) ===")
for v in ("P", "S1", "S2"):
    rv = set_violent(rem, f"violent_{v}")
    rec("N3", f"S4 diag DiD all-snaps violent={v}", e2b(rv, g, diag_only=True), "did")
    rec("N4", f"S4-null Q1-3 all-snaps violent={v}", e2b(rv, g, diag_only=False, q13=True), "did")
r5 = e2b_ddd(set_violent(rem, "violent_P"), g)
rec("N5", "DDD diag-undiag all-snaps P", dict(r5, cells={}), "did", note=f"undiag DiD {r5['base']:+.4f}")

print("\n=== N6 descriptives ===")
dkeys = set(zip(g[g.diag == 1].game_id, g[g.diag == 1].passer_player_id))
pd_ = perf[[k in dkeys for k in zip(perf.game_id, perf.passer_player_id)]]
desc = {}
for c in ("violent_frozen", "violent_P", "violent_S1", "violent_S2"):
    n = int((pd_.groupby(["game_id", "passer_player_id"])[c].max() == 1).sum())
    desc[c] = n
    print(f"  diagnosed QB-games with >=1 violent event [{c}]: {n}/{len(dkeys)}")
fdk = set(zip(fg[fg.diag == 1].game_id, fg[fg.diag == 1].passer_player_id))
nf = int(db[[k in fdk for k in zip(db.game_id, db.passer_player_id)]].groupby(["game_id", "passer_player_id"]).violent.max().sum())
print(f"  (frozen tables: {nf}/{len(fdk)} diagnosed QB-games have a violent dropback)")
pd_["first_P_is_run"] = False
fp = pd_[pd_.violent_P == 1].sort_values("qb_db_idx").drop_duplicates(["game_id", "passer_player_id"])
print(f"  diagnosed games whose first P-violent event is a QB run: {int(fp.is_run.sum())}/{len(fp)}")
print(f"  diagnosed-game QB plays: {len(pd_):,} of which runs {int(pd_.is_run.sum()):,} ({pd_.is_run.mean():.1%}); "
      f"league-wide run share {perf.is_run.mean():.1%}")
a4 = pd.read_csv(os.path.join(ROOT, "audit", "out", "a4_exit_allsnaps_dev.csv"))
print(f"  finished share (reused audit a4 exited_v2, all identifiable snaps): {int((a4.exited_v2 == 0).sum())}/{len(a4)}")
rows.append(dict(league="NFL", id="N6", variant="diag games with violent event frozen/P/S1/S2",
                 est=np.nan, n=f"{desc['violent_frozen']}/{desc['violent_P']}/{desc['violent_S1']}/{desc['violent_S2']} of {len(dkeys)}",
                 z=np.nan, p=np.nan, note=f"first P event is run: {int(fp.is_run.sum())}/{len(fp)}"))
pd.DataFrame(rows).to_csv(os.path.join(OUT, "x2_nfl_stats.csv"), index=False)
print("\nsaved out/x2_nfl_stats.csv")
