#!/usr/bin/env python3
"""H4: S3 performance finding under each label set (RULE.md). DEV 2009-2023 ONLY.
Construction = paper/figures/make_fig1.py (= audit/a5 universe U0, strict W-1), rebuilt from RAW pbp because
make_fig1 reads tables/ (which holds sealed rows; not read here):
  dropbacks = qb_dropback==1 & passer_player_id present (prepare.py), violent = sack OR (qb_hit AND defensive
  roughing/UR/lowering-the-head foul); qb_db_idx = order within (game, QB) by play_id.
  Per (game, QB): first violent dropback; need >=3 dropbacks before and >=3 after; delta = mean qb_epa after
  minus before. Groups: DIAG = key in label set; LOWER = lower-body listing next week (audit/common
  lower_body_sets, strict W-1; dev-only raw injuries); STAY = everything else.
  S3 = mean delta DIAG - mean delta STAY, Welch z, two-sided normal p.
A newly confirmed game therefore moves from STAY (or LOWER) into DIAG.
Usage: /usr/local/bin/python3 -W ignore explore_headlabels/h4_s3.py > explore_headlabels/out/h4_s3.txt"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hcommon import *  # noqa: F401,F403
sys.path.insert(0, os.path.join(H_ROOT, "audit"))
import common as acommon  # noqa: E402  (only lower_body_sets(): reads dev raw injuries; load_tables() NOT used)

C = Ctx(extra_cols=["qb_epa"], with_removal=False)
db = C.d.sort_values(["game_id", "play_id"]).copy()
assert_dev(db)
db["qb_db_idx"] = db.groupby(["game_id", "passer_player_id"]).cumcount()
low_strict, _ = acommon.lower_body_sets()
assert all(2009 <= k[1] <= 2023 for k in low_strict)

rows = []
for (gid, qb), plays in db.groupby(["game_id", "passer_player_id"]):
    plays = plays.sort_values("qb_db_idx")
    viol = plays[plays["violent"] == 1]
    if not len(viol):
        continue
    ev = viol.iloc[0]["qb_db_idx"]
    pre = plays[plays["qb_db_idx"] < ev]["qb_epa"]
    post = plays[plays["qb_db_idx"] > ev]["qb_epa"]
    if len(pre) < 3 or len(post) < 3:
        continue
    rows.append(dict(game_id=gid, qb=qb, season=int(plays.season.iloc[0]), week=int(plays.week.iloc[0]),
                     pre=pre.mean(), post=post.mean(), n_pre=len(pre), n_post=len(post),
                     delta=post.mean() - pre.mean()))
base = pd.DataFrame(rows)
assert base.season.between(2009, 2023).all()


def grouped(keys):
    r = base.copy()
    k = list(zip(r.qb, r.season, r.week))
    r["group"] = ["DIAG" if x in keys else ("LOWER" if x in low_strict else "STAY") for x in k]
    return r


def diff(res, a, b):
    xa, xb = res.loc[res.group == a, "delta"].dropna(), res.loc[res.group == b, "delta"].dropna()
    if len(xa) < 2:
        return dict(diff=np.nan, p=np.nan, n=len(xa), n_ref=len(xb))
    dlt = xa.mean() - xb.mean()
    z = dlt / math.sqrt(xa.var() / len(xa) + xb.var() / len(xb))
    return dict(diff=dlt, p=math.erfc(abs(z) / math.sqrt(2)), n=len(xa), n_ref=len(xb), z=z)


print("=== H4: S3 (extra EPA/dropback change after first violent hit, DIAG - STAY) under label sets (DEV) ===")
out = []
for s in SETS:
    res = grouped(C.sets[s])
    for era, sel in (("2009-2023", res.season > 0), ("2009-2012", res.season <= 2012), ("2013-2023", res.season >= 2013)):
        rr = res[sel]
        ds, dl, ll = diff(rr, "DIAG", "STAY"), diff(rr, "DIAG", "LOWER"), diff(rr, "LOWER", "STAY")
        # a8-style comparison: DIAG vs every undiagnosed game (LOWER folded into the reference group)
        r2 = rr.assign(group=np.where(rr.group == "DIAG", "DIAG", "STAY"))
        da = diff(r2, "DIAG", "STAY")
        print(f"[{SET_LABEL[s]} | {era}] DIAG n={ds['n']:3d} | DIAG-STAY {ds['diff']:+.4f} p {ds['p']:.4f} "
              f"(STAY n={ds['n_ref']}) | DIAG-LOWER {dl['diff']:+.4f} p {dl['p']:.4f} | LOWER-STAY {ll['diff']:+.4f} "
              f"p {ll['p']:.4f} | DIAG-allundiag {da['diff']:+.4f} p {da['p']:.4f}")
        out.append(dict(set=s, era=era, n_diag=ds["n"], n_stay=ds["n_ref"], n_lower=int((rr.group == "LOWER").sum()),
                        s3=ds["diff"], p=ds["p"], diag_minus_lower=dl["diff"], p_dl=dl["p"],
                        s3_vs_all_undiag=da["diff"], p_vs_all_undiag=da["p"],
                        mean_delta_diag=rr.loc[rr.group == "DIAG", "delta"].mean(),
                        mean_delta_stay=rr.loc[rr.group == "STAY", "delta"].mean()))
    print()
O = pd.DataFrame(out)
O.to_csv(os.path.join(OUTD, "h4_s3.csv"), index=False)
a = O[(O.set == "a") & (O.era == "2009-2023")].iloc[0]
assert a.n_diag == 35 and round(a.s3, 4) == -0.3339 and round(a.p, 4) == 0.0016, a
assert round(a.diag_minus_lower, 4) == -0.2675 and round(a.s3_vs_all_undiag, 4) == -0.3325
print("reproduction check vs make_fig1 / audit a5 U0 strict (-0.3339, p 0.0016, n 35; DIAG-LOWER -0.2675) "
      "and a8 (-0.3325 vs all undiagnosed): OK")

print("\nThe 15 'Head' QB-games in the S3 frame (eligible = first violent hit with >=3 dropbacks each side):")
res_a = grouped(C.sets["a"])
pg = []
for k in sorted(C.head_add, key=lambda x: (x[1], x[2])):
    gid, team = C.game_of(k)
    r = res_a[(res_a.game_id == gid) & (res_a.qb == k[0])]
    if len(r):
        r = r.iloc[0]
        print(f"  {gid:18s} {C.head_class[k]:22s} group under (a) {r.group:5s} pre {r.pre:+.3f} (n {r.n_pre}) "
              f"post {r.post:+.3f} (n {r.n_post}) delta {r.delta:+.3f}")
        pg.append(dict(game_id=gid, gsis_id=k[0], label_class=C.head_class[k], eligible=1, group_a=r.group,
                       pre=r.pre, post=r.post, n_pre=r.n_pre, n_post=r.n_post, delta=r.delta))
    else:
        print(f"  {gid:18s} {C.head_class[k]:22s} not eligible (no first violent hit with >=3 dropbacks either side)")
        pg.append(dict(game_id=gid, gsis_id=k[0], label_class=C.head_class[k], eligible=0))
pd.DataFrame(pg).to_csv(os.path.join(OUTD, "h4_s3_head_games.csv"), index=False)

# influence of the added games under the primary set (b): drop one added game at a time
print("\nPrimary (b): leave-one-out over the added (newly DIAG) eligible games:")
res_b = grouped(C.sets["b"])
added = [(r.game_id, r.gsis_id) for r in pd.DataFrame(pg).itertuples() if r.eligible == 1 and r.label_class == "CONCUSSION_THIS_GAME"]
loo = []
for gid, q in added:
    rr = res_b[~((res_b.game_id == gid) & (res_b.qb == q))]
    ds = diff(rr, "DIAG", "STAY")
    print(f"  without {gid:18s}: S3 {ds['diff']:+.4f} p {ds['p']:.4f} (DIAG n={ds['n']})")
    loo.append(dict(dropped=gid, s3=ds["diff"], p=ds["p"], n_diag=ds["n"]))
pd.DataFrame(loo).to_csv(os.path.join(OUTD, "h4_s3_loo_added_b.csv"), index=False)
dd = res_b.loc[res_b.group == "DIAG", "delta"]
print(f"  (b) DIAG median delta {dd.median():+.4f} vs STAY median {res_b.loc[res_b.group == 'STAY', 'delta'].median():+.4f}; "
      f"(a) DIAG median {res_a.loc[res_a.group == 'DIAG', 'delta'].median():+.4f} -- medians are descriptive only")
print("\nsaved explore_headlabels/out/h4_s3.csv, h4_s3_head_games.csv, h4_s3_loo_added_b.csv")
