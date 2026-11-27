#!/usr/bin/env python3
"""x4_cfb_stats.py — EXPLORATORY Part A, CFB 2014-2025 (PRESPEC §3, C0-C6). Frozen e1/e2b/e1_season_fe/e2b_ddd."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xcommon import *

verify_frozen_copies()
rows = []
def rec(sid, variant, r, kind="e1", note=""):
    if kind == "e1":
        rows.append(dict(league="CFB", id=sid, variant=variant, est=r["diff"], n=r["n_diag"], z=r["z"], p=r["p"], note=note))
        print(f"{sid:5s} {variant:52s} {fmt_e1(r)} {note}", flush=True)
    else:
        cells = r.get("cells", {})
        n = cells.get(("CLOSE", 1), np.nan), cells.get(("DECIDED", 1), np.nan)
        rows.append(dict(league="CFB", id=sid, variant=variant, est=r["did"], n=f"viol C/D {n[0]}/{n[1]}", z=r["z"], p=r["p"],
                         note=note or str(cells)))
        print(f"{sid:5s} {variant:52s} {fmt_did(r)} {note}", flush=True)

# ---------------- C0: pipeline check on the frozen inputs (read-only) ----------------
fdb = pd.read_parquet(os.path.join(CFBCACHE, "cfb_dropbacks.parquet"))
fg = pd.read_parquet(os.path.join(CFBCACHE, "cfb_games.parquet"))
print("=== C0 pipeline check (frozen CFB inputs) ===")
o = e1(fdb, with_diag(fg, "diag_broad")); rec("C0", "C3 broad frozen", o)
assert abs(o["diff"] - 0.0833) < 5e-4 and o["n_diag"] == 61, "frozen C3 not reproduced"
rec("C0", "C3 strict frozen", e1(fdb, with_diag(fg, "diag_strict")))
rec("C0", "C3-FE broad frozen", e1_season_fe(fdb, with_diag(fg, "diag_broad")))
rec("C0", "C3-NEG frozen", e1(fdb, with_diag(fg[fg.diag_broad == 0], "lower_body")))
o4 = e2b(fdb, with_diag(fg, "diag_broad"), diag_only=True); rec("C0", "C4 broad frozen", o4, "did")
assert abs(o4["did"] - 0.0490) < 5e-4, "frozen C4 not reproduced"
rec("C0", "C4 strict frozen", e2b(fdb, with_diag(fg, "diag_strict"), diag_only=True), "did")
r = e2b_ddd(fdb, with_diag(fg, "diag_broad")); rec("C0", "C4-DDD broad frozen", dict(r, cells={}), "did", note=f"undiag DiD {r['base']:+.4f}")
rec("C0", "C4-NULL Q1-3 frozen", e2b(fdb, with_diag(fg, "diag_broad"), diag_only=False, q13=True), "did")

# ---------------- all-plays frames ----------------
perf = pd.read_parquet(os.path.join(FRAMES, "cfb_perf.parquet"))
rem = pd.read_parquet(os.path.join(FRAMES, "cfb_rem.parquet"))
g = pd.read_parquet(os.path.join(FRAMES, "cfb_g.parquet"))
r0 = e1(set_violent(perf[~perf.is_run], "violent_frozen"), with_diag(g, "diag_broad"))
assert abs(r0["diff"] - o["diff"]) < 1e-9 and r0["n_diag"] == o["n_diag"], (r0, o)
print(f"rebuilt dropback-only frame reproduces frozen C3 exactly: {r0['diff']:+.4f}")
assert_minside_equivalence(set_violent(perf, "violent_P"), with_diag(g, "diag_broad"))
gb, gs = with_diag(g, "diag_broad"), with_diag(g, "diag_strict")

print("\n=== C1 C3 all plays ===")
for v in ("P", "S1", "S2"):
    f = set_violent(perf, f"violent_{v}")
    rec("C1", f"C3 broad all-plays violent={v}", e1(f, gb))
    rec("C1", f"C3 strict all-plays violent={v}", e1(f, gs))
    if v == "P":
        rec("C1", "C3-FE broad all-plays violent=P", e1_season_fe(f, gb))

print("\n=== C1c components, broad (all-plays P anchor) ===")
fP = set_violent(perf, "violent_P")
for comp, mask in (("pass", ~fP.is_run), ("run", fP.is_run)):
    cf = component_frame(fP, mask)
    rec("C1c", f"C3 broad {comp} component min3", e1(cf, gb))
    rec("C1c", f"C3 broad {comp} component min1", e1_minside(cf, gb, 1))

print("\n=== C2 C3-NEG all plays P ===")
rec("C2", "C3-NEG LOWER-STAY all-plays P", e1(fP, with_diag(g[g.diag_broad == 0], "lower_body")))

print("\n=== C3x/C4x/C5 removal (all-snaps frame) ===")
for v in ("P", "S1", "S2"):
    rv = set_violent(rem, f"violent_{v}")
    rec("C3x", f"C4 broad diag DiD all-snaps violent={v}", e2b(rv, gb, diag_only=True), "did")
    if v == "P":
        rec("C3x", "C4 strict diag DiD all-snaps violent=P", e2b(rv, gs, diag_only=True), "did")
    r = e2b_ddd(rv, gb); rec("C4x", f"C4-DDD broad all-snaps violent={v}", dict(r, cells={}), "did", note=f"undiag DiD {r['base']:+.4f}")
    rec("C5", f"C4-NULL Q1-3 all-snaps violent={v}", e2b(rv, gb, diag_only=False, q13=True), "did")

print("\n=== C6 descriptives ===")
for tier in ("diag_broad", "diag_strict"):
    keys = set(zip(g[g[tier] == 1].game_id, g[g[tier] == 1].passer_player_id))
    sub = perf[[k in keys for k in zip(perf.game_id, perf.passer_player_id)]]
    cnt = {c: int((sub.groupby(["game_id", "passer_player_id"])[c].max() == 1).sum())
           for c in ("violent_frozen", "violent_P", "violent_S1", "violent_S2")}
    fp = sub[sub.violent_P == 1].sort_values("qb_db_idx").drop_duplicates(["game_id", "passer_player_id"])
    f1 = sub[sub.violent_S1 == 1].sort_values("qb_db_idx").drop_duplicates(["game_id", "passer_player_id"])
    gg = g[g[tier] == 1]
    print(f"  [{tier}] labeled QB-games {len(keys)} | with >=1 violent event frozen/P/S1/S2: "
          f"{cnt['violent_frozen']}/{cnt['violent_P']}/{cnt['violent_S1']}/{cnt['violent_S2']} | "
          f"first P event is a QB rush: {int(fp.is_run.sum())}/{len(fp)}; first S1 event is a QB rush: {int(f1.is_run.sum())}/{len(f1)}")
    print(f"     QB plays in labeled games: {len(sub):,}, runs {int(sub.is_run.sum()):,} ({sub.is_run.mean():.1%}); league run share {perf.is_run.mean():.1%}")
    print(f"     finished share: frozen exit {int((gg.exited == 0).sum())}/{len(gg)} | all-snap exit {int((gg.exited_all == 0).sum())}/{len(gg)}")
    rows.append(dict(league="CFB", id="C6", variant=f"{tier} games with violent event frozen/P/S1/S2", est=np.nan,
                     n=f"{cnt['violent_frozen']}/{cnt['violent_P']}/{cnt['violent_S1']}/{cnt['violent_S2']} of {len(keys)}",
                     z=np.nan, p=np.nan,
                     note=f"finished frozen {int((gg.exited == 0).sum())} vs all-snap {int((gg.exited_all == 0).sum())}; "
                          f"first P event rush {int(fp.is_run.sum())}/{len(fp)}; first S1 event rush {int(f1.is_run.sum())}/{len(f1)}"))
pd.DataFrame(rows).to_csv(os.path.join(OUT, "x4_cfb_stats.csv"), index=False)
print("\nsaved out/x4_cfb_stats.csv")
