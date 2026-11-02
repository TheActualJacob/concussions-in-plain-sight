#!/usr/bin/env python3
"""a3_checks.py — PRESPEC §7 pipeline checks, run BEFORE any non-QB statistic is computed or read.
 1. QB reference: same DiD/CR1 code on QB dropbacks of 2016-2023 DEV games, frozen miss (next 2 team dropbacks) and
    frozen violent; must be positive (direction only).
 2. Cell-aggregated CR1 == row-level audit cluster_ols, and interaction == cell DiD (2x2 and 2x2x2), on DEV frames.
    (Every fit in a4_stats.py also asserts interaction == cell DiD.)
 3. Counts: a1_split.py.
 4. miss sequence logic hand-check on 5 random undiagnosed regular DEV player-games: an independent naive
    re-implementation from the raw tables + full printed sequences -> out/a3_miss_handcheck.txt (git-ignored)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acommon import *

tee(os.path.join(OUT, "a3_checks.txt"))
dev, sea = load_split()
ok = True

# ---------- 1. QB reference ----------
db = pd.read_parquet(os.path.join(ROOT, "tables", "qb_dropbacks.parquet"),
                     columns=["game_id", "season", "week", "posteam", "team_db_idx", "passer_player_id", "wp", "qtr",
                              "violent"], filters=[("season", ">=", 2016), ("season", "<=", 2023)])
db = guard(db, 2016)
db = db[db.game_id.isin(dev)]
assert_dev(db.game_id, dev)
ep = pd.read_parquet(os.path.join(TAB, "injury_episodes.parquet"),
                     columns=["spec", "category", "gsis_id", "position", "season", "attr_week_strict"])
ep = ep[(ep.spec == "anyfield") & (ep.category == "HEAD") & (ep.position == "QB") & ep.season.between(2016, 2023)]
strict = set(zip(ep.gsis_id, ep.season, ep.attr_week_strict))
d2 = db.sort_values(["game_id", "posteam", "team_db_idx"]).copy()          # frozen e2b construction
grp = d2.groupby(["game_id", "posteam"])["passer_player_id"]
d2["next1"], d2["next2"] = grp.shift(-1), grp.shift(-2)
d2 = d2[d2["next2"].notna()]
d2["miss"] = ((d2.passer_player_id != d2.next1) & (d2.passer_player_id != d2.next2)).astype(int)
lev = (d2.wp - 0.5).abs()
d2["b"] = np.where(lev <= 0.20, 0, np.where(lev > 0.35, 1, 2))
d2 = d2[d2.b != 2]
d2["diag"] = [int(k in strict) for k in zip(d2.passer_player_id, d2.season, d2.week)]
x = d2[d2.diag == 1]
r = did_cells(x.b.values, x.violent.values, x.miss.values)
cell = x.b.values * 2 + x.violent.values
bt, se, G = cr1_cells(cell, x.miss.values, x.game_id.values, D2)
assert abs(bt[3] - r["did"]) < 1e-9
ng = x.drop_duplicates(["game_id", "passer_player_id"]).shape[0]
print(f"[1] QB reference (2016-23 DEV, diagnosed QB-games {ng}): DiD {r['did']:+.4f}  p_ind {r['p']:.4f}  "
      f"CR1-game {bt[3]:+.4f} se {se[3]:.4f} p {pval(bt[3] / se[3]):.4f} G={G}  cells {r['cells']}")
print(f"    -> {'PASS' if r['did'] > 0 else 'FAIL'} (positive direction required)")
ok &= r["did"] > 0
qref = dict(did=r["did"], p_ind=r["p"], se_cl=se[3], p_cl=pval(bt[3] / se[3]), n_games=ng, G=G)
save_json(qref, "qb_reference.json")

# ---------- 2. CR1 cell-aggregation == row-level cluster_ols ----------
fr = pd.read_parquet(os.path.join(CACHE, "frame_2019.parquet"))
pg = pd.read_parquet(os.path.join(CACHE, "pg_dev.parquet"))
fr = fr.merge(pg[["pgid", "gsis_id", "conc", "grp"]], on="pgid")
fr = fr[(fr.miss >= 0) & (fr.bcode < 2) & fr.grp.isin(G3)]
rng = np.random.default_rng(1)
sub = fr[fr.game_id.isin(rng.choice(fr.game_id.unique(), 40, replace=False))]
b_, v_, y_, h_ = sub.bcode.values, sub.vp.values, sub.miss.values, rng.integers(0, 2, sub.pgid.max() + 1)[sub.pgid.values]
for nm, cl in (("game", sub.game_id.values), ("player", sub.gsis_id.values)):
    X2 = np.column_stack([np.ones(len(sub)), v_, b_, v_ * b_])
    br, sr, _ = cluster_ols(y_, X2, cl)
    bc, sc, _ = cr1_cells(b_ * 2 + v_, y_, cl, D2)
    X3 = np.column_stack([np.ones(len(sub)), v_, b_, h_, v_ * b_, v_ * h_, b_ * h_, v_ * b_ * h_])
    br3, sr3, _ = cluster_ols(y_, X3, cl)
    bc3, sc3, _ = cr1_cells(h_ * 4 + b_ * 2 + v_, y_, cl, D3)
    r2 = did_cells(b_, v_, y_)
    r3 = did_cells(b_[h_ == 1], v_[h_ == 1], y_[h_ == 1])["did"] - did_cells(b_[h_ == 0], v_[h_ == 0], y_[h_ == 0])["did"]
    e = max(np.abs(br - bc).max(), np.abs(sr - sc).max(), np.abs(br3 - bc3).max(), np.abs(sr3 - sc3).max(),
            abs(bc[3] - r2["did"]), abs(bc3[7] - r3))
    print(f"[2] CR1 cells vs rows ({nm} clusters, {len(sub):,} rows): max abs diff {e:.2e}; interaction {bc[3]:+.4f} = "
          f"cell DiD {r2['did']:+.4f}; 3-way {bc3[7]:+.4f} = DDD {r3:+.4f} -> {'PASS' if e < 1e-9 else 'FAIL'}")
    ok &= e < 1e-9

# ---------- 4. hand-check of 5 random undiagnosed regular player-games ----------
pgu = pg[pg.uninj & pg.in_part & pg.part_side.isin(["O", "D"]) & ~pg.dq & pg.grp.isin(G4)]
pgu = pgu[is_regular(pgu)]
pick = pgu.sample(5, random_state=SEED)
lines = []
for r_ in pick.itertuples():
    y = int(r_.season)
    tp = pd.read_parquet(os.path.join(TAB, "team_plays.parquet"), filters=[("season", "==", y)],
                         columns=["game_id", "play_id", "team", "unit", "is_st", "has_part", "side_idx", "fixed_drive",
                                  "qtr", "wp", "play_type"])
    tp = tp[(tp.game_id.astype(str) == r_.game_id) & (tp.team.astype(str) == r_.team)]
    s = tp[(tp.unit.astype(str) == r_.part_side) & ~tp.is_st.astype(bool) & tp.has_part.astype(bool)].sort_values("side_idx")
    on = pd.read_parquet(os.path.join(TAB, "player_plays.parquet"), filters=[("season", "==", y)],
                         columns=["game_id", "play_id", "gsis_id", "side", "is_st"])
    on = on[(on.game_id.astype(str) == r_.game_id) & (on.gsis_id.astype(str) == r_.gsis_id)]
    onset = set(on.play_id)
    pids, drv = list(s.play_id), list(s.fixed_drive)
    naive = {}
    for i, p in enumerate(pids):                      # naive loop, independent of a2_frames' vectorised logic
        if p not in onset:
            continue
        j = i + 1
        while j < len(pids) and drv[j] == drv[i]:
            j += 1
        if j >= len(pids):
            naive[p] = -1; continue
        d_next = drv[j]
        k = j
        while k < len(pids) and drv[k] == d_next:
            k += 1
        naive[p] = int(all(q not in onset for q in pids[i + 1:k]))
    fr_y = pd.read_parquet(os.path.join(CACHE, f"frame_{y}.parquet"))
    got = dict(zip(fr_y.loc[fr_y.pgid == r_.pgid, "play_id"], fr_y.loc[fr_y.pgid == r_.pgid, "miss"]))
    agree = got == naive
    ok &= agree
    lines.append(f"\n=== player-game pgid {r_.pgid} ({r_.game_id}, team {r_.team}, side {r_.part_side}, group {r_.grp}, "
                 f"prior-4 share {r_.share4:.2f}) — a2 vs naive agree on {len(naive)} plays: {agree}")
    lines.append("pos  play_id  drive  qtr  wp     play_type  on_field  miss(a2)  miss(naive)")
    for i, (p, dr, q, w, pt) in enumerate(zip(s.play_id, s.fixed_drive, s.qtr, s.wp, s.play_type)):
        lines.append(f"{i:3d}  {p:7d}  {dr:5d}  {q:3d}  {w:.3f}  {str(pt):9s}  {'X' if p in onset else '.':8s}  "
                     f"{str(got.get(p, '')):8s}  {str(naive.get(p, ''))}")
    print(f"[4] hand-check pgid {r_.pgid}: {len(naive)} on-field plays, misses {sum(v == 1 for v in naive.values())}, "
          f"censored {sum(v == -1 for v in naive.values())}, a2 == naive: {agree}")
with open(os.path.join(OUT, "a3_miss_handcheck.txt"), "w") as f:
    f.write("Hand-check of the miss sequence logic (git-ignored; ids only, no names)\n" + "\n".join(lines) + "\n")
print(f"\nALL PIPELINE CHECKS {'PASS' if ok else 'FAIL'}")
save_json(dict(ok=bool(ok)), "checks_ok.json")
