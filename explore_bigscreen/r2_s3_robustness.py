#!/usr/bin/env python3
"""R2: S3 robustness checks R0-R4 (RULE_S3_ROBUSTNESS.md) for label sets (a), (b+fixes), (m), (d). DEV 2009-2023 ONLY.

S3 frame = explore_headlabels/h4_s3.py = b1_recompute.py: dropbacks (qb_dropback==1, passer id), violent = sack or
(qb_hit & defensive RTP/UR/LTH foul); per (game, QB) anchor = FIRST violent dropback (excluded); need >= k dropbacks
before and after (k=3 frozen; k=5 for R4); delta = mean qb_epa after - before. Groups DIAG / LOWER / STAY.
  R0 base Welch z | R1 leave-one-DIAG-game-out | R2 median difference (bootstrap CI, rank-sum p) |
  R3 deltas winsorized at the frame's 1st/99th percentiles | R4 windows >= 5 dropbacks each side.
Usage: /usr/local/bin/python3 -W ignore explore_bigscreen/r2_s3_robustness.py > explore_bigscreen/out/r2_s3_robustness.txt
Writes out/r2_s3_robustness.csv, out/r2_s3_diag_games.csv (game_id, gsis_id, set membership, delta; no names).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r0_common as rc  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import mannwhitneyu  # noqa: E402

sys.path.insert(0, os.path.join(rc.ROOT, "audit"))
import common as acommon  # noqa: E402  (lower_body_sets() only: dev raw injuries; load_tables() NOT used)

B = rc.build(extra_cols=("qb_epa",), with_removal=False)
C, S = B["C"], B["S"]
SETS = ["a", "b_fixes", "m", "d", "d_fix"]
db = C.d.sort_values(["game_id", "play_id"]).copy()
rc.hc.assert_dev(db)
db["qb_db_idx"] = db.groupby(["game_id", "passer_player_id"]).cumcount()
low_strict, _ = acommon.lower_body_sets()
assert all(2009 <= k[1] <= 2023 for k in low_strict)

rows = []
for (gid, qb), plays in db.groupby(["game_id", "passer_player_id"]):
    viol = plays[plays.violent == 1]
    if not len(viol):
        continue
    ev = viol.iloc[0].qb_db_idx
    pre, post = plays[plays.qb_db_idx < ev].qb_epa, plays[plays.qb_db_idx > ev].qb_epa
    if len(pre) < 3 or len(post) < 3:
        continue
    rows.append(dict(game_id=gid, qb=qb, season=int(plays.season.iloc[0]), week=int(plays.week.iloc[0]),
                     n_pre=len(pre), n_post=len(post), pre=pre.mean(), post=post.mean(),
                     delta=post.mean() - pre.mean()))
base = pd.DataFrame(rows)
assert base.season.between(2009, 2023).all()
P1, P99 = np.nanpercentile(base.delta, [1, 99])
base["delta_w"] = base.delta.clip(P1, P99)
print(f"S3 frame: {len(base)} QB-games with a first violent hit and >=3 dropbacks each side; "
      f"{int(((base.n_pre >= 5) & (base.n_post >= 5)).sum())} with >=5 each side")
print(f"winsorization cut-offs (1st/99th percentile of all {base.delta.notna().sum()} deltas): {P1:+.3f} / {P99:+.3f}\n")


def groups(r, ks):
    k = list(zip(r.qb, r.season, r.week))
    return np.array(["DIAG" if x in ks else ("LOWER" if x in low_strict else "STAY") for x in k])


def welch(xa, xb):
    xa, xb = pd.Series(xa).dropna(), pd.Series(xb).dropna()
    dl = xa.mean() - xb.mean()
    z = dl / math.sqrt(xa.var() / len(xa) + xb.var() / len(xb))
    return dl, math.erfc(abs(z) / math.sqrt(2)), len(xa), len(xb)


def boot_median_diff(xa, xb, reps=10_000, seed=20261105, chunk=500):
    rng = np.random.default_rng(seed)
    xa, xb = np.asarray(pd.Series(xa).dropna()), np.asarray(pd.Series(xb).dropna())
    out = []
    for _ in range(reps // chunk):
        ma = np.median(xa[rng.integers(0, len(xa), (chunk, len(xa)))], axis=1)
        mb = np.median(xb[rng.integers(0, len(xb), (chunk, len(xb)))], axis=1)
        out.append(ma - mb)
    out = np.concatenate(out)
    return np.percentile(out, [2.5, 97.5])


R = []
diag_rows = []
for s in SETS:
    ks = S[s]
    g = groups(base, ks)
    r = base.assign(group=g)
    D, ST, LO = r[r.group == "DIAG"], r[r.group == "STAY"], r[r.group == "LOWER"]
    print(f"===== {rc.LBL[s]} | {len(ks)} diagnosed QB-games, {len(D)} in the S3 frame =====")
    # R0
    e, p, na, nb = welch(D.delta, ST.delta)
    el, pl, _, nl = welch(D.delta, LO.delta)
    se0 = math.sqrt(D.delta.var() / len(D.delta.dropna()) + ST.delta.var() / len(ST.delta.dropna()))
    print(f"R0 base            DIAG-STAY {e:+.3f} (p {p:.4f}; 95% CI {e - 1.96 * se0:+.3f} to {e + 1.96 * se0:+.3f}; "
          f"n {na} vs {nb}) | DIAG-LOWER {el:+.3f} (p {pl:.3f}; LOWER n {nl})")
    R.append(dict(set=s, check="R0 base", est=e, p=p, n_diag=na, vs_lower=el, p_lower=pl))
    for era, sel in (("2009-2012", r.season <= 2012), ("2013-2023", r.season >= 2013)):
        rr = r[sel]
        e2, p2, n2, _ = welch(rr[rr.group == "DIAG"].delta, rr[rr.group == "STAY"].delta)
        e3, p3, _, _ = welch(rr[rr.group == "DIAG"].delta, rr[rr.group == "LOWER"].delta)
        print(f"R0 era {era}    DIAG-STAY {e2:+.3f} (p {p2:.4f}; n {n2}) | DIAG-LOWER {e3:+.3f} (p {p3:.3f})")
        R.append(dict(set=s, check=f"R0 era {era}", est=e2, p=p2, n_diag=n2, vs_lower=e3, p_lower=p3))
    # R1 leave one DIAG game out
    loo = []
    for i in D.index:
        Dx = D.drop(i)
        e1, p1, _, _ = welch(Dx.delta, ST.delta)
        e1l, p1l, _, _ = welch(Dx.delta, LO.delta)
        loo.append((e1, p1, e1l, p1l, D.loc[i, "game_id"]))
    L = pd.DataFrame(loo, columns=["est", "p", "vs_lower", "p_lower", "dropped"])
    lo, hi = L.loc[L.est.idxmin()], L.loc[L.est.idxmax()]
    print(f"R1 leave-one-out   DIAG-STAY range {L.est.min():+.3f} to {L.est.max():+.3f}; largest p {L.p.max():.4f} | "
          f"DIAG-LOWER range {L.vs_lower.min():+.3f} to {L.vs_lower.max():+.3f}, largest p {L.p_lower.max():.3f}")
    print(f"                   most negative without {lo.dropped} ({lo.est:+.3f}, p {lo.p:.4f}); "
          f"least negative without {hi.dropped} ({hi.est:+.3f}, p {hi.p:.4f})")
    R.append(dict(set=s, check="R1 LOGO min", est=L.est.min(), p=L.loc[L.est.idxmin(), "p"], n_diag=na - 1,
                  vs_lower=L.vs_lower.min(), p_lower=np.nan, note=f"without {lo.dropped}"))
    R.append(dict(set=s, check="R1 LOGO max", est=L.est.max(), p=L.p.max(), n_diag=na - 1,
                  vs_lower=L.vs_lower.max(), p_lower=L.p_lower.max(), note=f"without {hi.dropped}; p = largest p"))
    # R2 median
    md = D.delta.median() - ST.delta.median()
    ci = boot_median_diff(D.delta, ST.delta)
    pu = mannwhitneyu(D.delta.dropna(), ST.delta.dropna(), alternative="two-sided").pvalue
    mdl = D.delta.median() - LO.delta.median()
    cil = boot_median_diff(D.delta, LO.delta)
    pul = mannwhitneyu(D.delta.dropna(), LO.delta.dropna(), alternative="two-sided").pvalue
    print(f"R2 median diff     DIAG-STAY {md:+.3f} (95% CI {ci[0]:+.3f} to {ci[1]:+.3f}; rank-sum p {pu:.4f}) | "
          f"DIAG-LOWER {mdl:+.3f} (CI {cil[0]:+.3f} to {cil[1]:+.3f}; p {pul:.3f}) "
          f"[medians: DIAG {D.delta.median():+.3f}, STAY {ST.delta.median():+.3f}, LOWER {LO.delta.median():+.3f}]")
    R.append(dict(set=s, check="R2 median", est=md, p=pu, n_diag=na, ci_lo=ci[0], ci_hi=ci[1], vs_lower=mdl,
                  p_lower=pul))
    # R3 winsorized
    e, p, _, _ = welch(D.delta_w, ST.delta_w)
    el, pl, _, _ = welch(D.delta_w, LO.delta_w)
    nclip = int(((D.delta < P1) | (D.delta > P99)).sum())
    print(f"R3 winsorized      DIAG-STAY {e:+.3f} (p {p:.4f}) | DIAG-LOWER {el:+.3f} (p {pl:.3f}) "
          f"[{nclip} DIAG deltas clipped]")
    R.append(dict(set=s, check="R3 winsorized 1/99", est=e, p=p, n_diag=na, vs_lower=el, p_lower=pl,
                  note=f"{nclip} DIAG deltas clipped"))
    # R4 window >= 5
    r5 = r[(r.n_pre >= 5) & (r.n_post >= 5)]
    e, p, n5, _ = welch(r5[r5.group == "DIAG"].delta, r5[r5.group == "STAY"].delta)
    el, pl, _, nl5 = welch(r5[r5.group == "DIAG"].delta, r5[r5.group == "LOWER"].delta)
    print(f"R4 windows >=5     DIAG-STAY {e:+.3f} (p {p:.4f}; n {n5}) | DIAG-LOWER {el:+.3f} (p {pl:.3f}; LOWER n {nl5})\n")
    R.append(dict(set=s, check="R4 window>=5", est=e, p=p, n_diag=n5, vs_lower=el, p_lower=pl))
    for x in D.itertuples():
        diag_rows.append(dict(set=s, game_id=x.game_id, gsis_id=x.qb, season=x.season, n_pre=x.n_pre,
                              n_post=x.n_post, pre=x.pre, post=x.post, delta=x.delta))

pd.DataFrame(R).to_csv(os.path.join(rc.OUT, "r2_s3_robustness.csv"), index=False)
DG = pd.DataFrame(diag_rows)
DG.to_csv(os.path.join(rc.OUT, "r2_s3_diag_games.csv"), index=False)

# reproduction checks against b1_s3.csv
b1 = pd.read_csv(os.path.join(rc.OUT, "b1_s3.csv")).set_index(["set", "era"])
RR = pd.DataFrame(R).set_index(["set", "check"])
for s in ("a", "b_fixes", "d"):
    assert abs(RR.loc[(s, "R0 base"), "est"] - b1.loc[(s, "2009-2023"), "s3"]) < 1e-9, s
    assert abs(RR.loc[(s, "R0 era 2013-2023"), "est"] - b1.loc[(s, "2013-2023"), "s3"]) < 1e-9, s
print("reproduction check vs b1_s3.csv for (a), (b+fixes), (d), all years and 2013-2023: OK")

# decomposition (not one of the four checks): which added games are in the S3 frame, and what they contribute
print("\n--- Decomposition of the moves between label sets (descriptive; not one of R1-R4) ---")
for s_from, s_to in (("a", "b_fixes"), ("b_fixes", "m"), ("m", "d")):
    add = S[s_to] - S[s_from]
    drop = S[s_from] - S[s_to]
    print(f"{rc.LBL[s_from]} -> {rc.LBL[s_to]}: +{len(add)} / -{len(drop)} QB-games")
    for k in sorted(add | drop, key=lambda x: (x[1], x[2])):
        gid, team = C.game_of(k)
        x = base[(base.game_id == gid) & (base.qb == k[0])]
        sign = "+" if k in add else "-"
        if len(x):
            x = x.iloc[0]
            print(f"   {sign} {gid:18s} {team:4s} in frame: pre {x.pre:+.3f} (n {x.n_pre}) post {x.post:+.3f} "
                  f"(n {x.n_post}) delta {x.delta:+.3f}")
        else:
            print(f"   {sign} {gid:18s} {team:4s} not in the S3 frame")
det = [k for k in S["m"] - S["b_fixes"]]
assert len(det) == 1
d_wo = S["d"] - set(det)
g = groups(base, d_wo)
r = base.assign(group=g)
e, p, n, _ = welch(r[r.group == "DIAG"].delta, r[r.group == "STAY"].delta)
print(f"(d) without 2023_13_DET_NO, i.e. (b+fixes) + the 6 season-final games: DIAG-STAY {e:+.3f} (p {p:.4f}, n {n})")
