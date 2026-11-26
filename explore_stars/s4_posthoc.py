#!/usr/bin/env python3
"""s4_posthoc.py — POST-HOC checks of the Design 2 star result (not in PLAN.md; written after s2_stats.py showed a
positive star triple difference in Design 2 only). None of this feeds the verdict.
  (a) exits counted per player-game; (b) star-label permutation among at-risk concussed player-games;
  (c) window W = 3 / 8 minutes; (d) leave-one-season-out; (e) unsplit full-sample event-study DiD;
  (f) RD-style relative-time trend control.
Run: /opt/homebrew/bin/python3 -I explore_stars/s4_posthoc.py"""
import sys, os, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scommon
from scommon import *
from stcommon_cr1 import pval, cr1_cells, cluster_ols, D2

t0 = time.time()
sys.stdout = Tee(os.path.join(OUT, "s4_log.txt"))
pg, fr, seq, base = load_base()
st = pd.read_parquet(os.path.join(OUT, "s1_pg_stars.parquet"))
assert (st.pgid.values == pg.pgid.values).all()
S = st.star_c.fillna(False).astype(bool).values
D = base & pg.conc.values.astype(bool)
U = base & pg.uninj.values.astype(bool)
P = fr.pgid.values; Y_ = fr.miss.values.astype(np.int64)
cl_game = pd.factorize(pg.game_id)[0]
D8 = np.array([[1, h, x, h * x, s, s * h, s * x, s * h * x] for s in (0, 1) for x in (0, 1) for h in (0, 1)], float)
fwd = pd.read_csv(os.path.join(OUT, "s1_forward_events.csv")); fwd["game_id"] = fwd.game_id.astype(str)
plc = pd.read_csv(os.path.join(OUT, "s1_placebo_events.csv")); plc["game_id"] = plc.game_id.astype(str)


def rows_w(ev, w):
    old = scommon.W
    scommon.W = w
    try:
        return scommon.window_rows(fr, (D | U)[P], ev)
    finally:
        scommon.W = old


def triple(idx, per, s=S, cl=None):
    p = P[idx]; y = Y_[idx]; h = D[p].astype(np.int64); ss = s[p].astype(np.int64); x = per.astype(np.int64)
    beta, se, G = cr1_cells(ss * 4 + x * 2 + h, y, cl_game[p] if cl is None else cl, D8)
    return beta, se


idx, per = rows_w(fwd, 300.0)
p = P[idx]; y = Y_[idx]
beta, se = triple(idx, per)
print(f"primary D2 triple {beta[7]:+.4f} (se {se[7]:.4f}); star DiD {beta[3] + beta[7]:+.4f}")

# (a) exits per player-game
print("\n(a) exits (miss = 1 rows) per at-risk concussed player-game")
for nm, sm in (("star", S), ("non-star", ~S)):
    m = (D & sm)[p]
    pgs = np.unique(p[m])
    e_pre = np.unique(p[m & (per == 0) & (y == 1)]); e_post = np.unique(p[m & (per == 1) & (y == 1)])
    print(f"  {nm}: at-risk pg {len(pgs)}; pg with an exit row pre {len(e_pre)}, post {len(e_post)}; "
          f"distinct games with a post exit {len(np.unique(pg.game_id.values[e_post]))}")

# (b) star-label permutation among at-risk concussed player-games (uninjured labels fixed)
B, rng = 5000, np.random.default_rng(20261102)
conc_pgs = np.unique(p[D[p]])
star_c = S[conc_pgs]
h = D[p].astype(np.int64); x = per.astype(np.int64)
# fast statistic: cell means
def tri_from(sv):
    ss = sv[p].astype(np.int64)
    cell = ss * 4 + x * 2 + h
    n = np.bincount(cell, minlength=8); r = np.bincount(cell, weights=y, minlength=8) / n
    did = lambda o: (r[o + 3] - r[o + 2]) - (r[o + 1] - r[o + 0])
    return did(4) - did(0)
obs = tri_from(S)
null = np.empty(B)
for b_ in range(B):
    sv = S.copy()
    sv[conc_pgs] = rng.permutation(star_c)
    null[b_] = tri_from(sv)
pp_ = (1 + np.sum(np.abs(null - null.mean()) >= abs(obs - null.mean()))) / (B + 1)
print(f"\n(b) star-label permutation ({B} draws, seed 20261102; {star_c.sum()} star of {len(conc_pgs)} at-risk concussed pg): "
      f"obs {obs:+.4f}, null mean {null.mean():+.4f}, null 95% [{np.percentile(null, 2.5):+.4f}, {np.percentile(null, 97.5):+.4f}], "
      f"two-sided p {pp_:.4f}; one-sided P(null >= obs) {(1 + np.sum(null >= obs)) / (B + 1):.4f}")

# (c) window sensitivity
print("\n(c) window sensitivity (forward crossing / placebo), triple and star-only DiD, CR1 game")
WROWS = []
for w in (180.0, 300.0, 480.0):
    for evn, ev in (("forward", fwd), ("placebo", plc)):
        i2, p2 = rows_w(ev, w)
        b2, s2 = triple(i2, p2)
        pS = P[i2]; sm = S[pS]
        bS, sS, _ = cr1_cells(p2[sm] * 2 + D[pS][sm].astype(np.int64), Y_[i2][sm], cl_game[pS][sm], D2)
        WROWS.append(dict(W_min=w / 60, events=evn, triple=b2[7], triple_se=s2[7], triple_p=pval(b2[7] / s2[7]),
                          star=bS[3], star_se=sS[3], star_p=pval(bS[3] / sS[3])))
        print(f"  W={w / 60:.0f} {evn:8s} triple {100 * b2[7]:+.2f} pp (p {pval(b2[7] / s2[7]):.3f}); star {100 * bS[3]:+.2f} pp (p {pval(bS[3] / sS[3]):.3f})")
pd.DataFrame(WROWS).to_csv(os.path.join(OUT, "s4_window.csv"), index=False)

# (d) leave-one-season-out
print("\n(d) leave-one-season-out, primary D2 triple (pp)")
seas = pg.season.values[p]
lo = []
for yr in SEASONS:
    k = seas != yr
    b3, s3, _ = cr1_cells(S[p[k]].astype(np.int64) * 4 + x[k] * 2 + h[k], y[k], cl_game[p[k]], D8)
    lo.append((yr, b3[7], pval(b3[7] / s3[7])))
print("  " + "; ".join(f"-{yr}: {100 * b:+.2f} (p {q:.3f})" for yr, b, q in lo))

# (e) unsplit full-sample event-study DiD (concussed - uninjured)
bF, sF, _ = cr1_cells(x * 2 + h, y, cl_game[p], D2)
print(f"\n(e) unsplit event-study DiD (all concussed regulars): {100 * bF[3]:+.2f} pp [{100 * (bF[3] - 1.96 * sF[3]):+.2f}, "
      f"{100 * (bF[3] + 1.96 * sF[3]):+.2f}], p {pval(bF[3] / sF[3]):.3f}")

# (f) RD-style trend: within each star stratum, miss ~ h + post + h:post + r + h:r ; triple = difference of h:post
ev = fwd.set_index("game_id")
r_rel = (fr.t.values[idx] - ev.t_e.reindex(fr.game_id.values[idx]).values) / 60.0
ss = S[p].astype(float)
X = []
for sv in (1 - ss, ss):
    X += [sv, sv * h, sv * x, sv * h * x, sv * r_rel, sv * h * r_rel]
X = np.column_stack(X)
bt, st_, G = cluster_ols(y, X, cl_game[p])

# variance of the difference needs the covariance: recompute it
XtX_inv = np.linalg.inv(X.T @ X); u = y - X @ bt
cl = pd.factorize(cl_game[p])[0]; Gc = cl.max() + 1
Sm = np.zeros((Gc, X.shape[1])); np.add.at(Sm, cl, X * u[:, None])
V = (Gc / (Gc - 1)) * ((len(y) - 1) / (len(y) - X.shape[1])) * XtX_inv @ (Sm.T @ Sm) @ XtX_inv
cvec = np.zeros(X.shape[1]); cvec[9] = 1; cvec[3] = -1
est = cvec @ bt; sev = np.sqrt(cvec @ V @ cvec)
print(f"\n(f) relative-time trend control (group-specific linear slope in minutes, per stratum): star DiD {100 * bt[9]:+.2f} pp "
      f"(p {pval(bt[9] / st_[9]):.3f}); non-star {100 * bt[3]:+.2f} (p {pval(bt[3] / st_[3]):.3f}); triple {100 * est:+.2f} pp "
      f"[{100 * (est - 1.96 * sev):+.2f}, {100 * (est + 1.96 * sev):+.2f}], p {pval(est / sev):.3f}")
print(f"\ndone {time.time() - t0:.0f}s")
