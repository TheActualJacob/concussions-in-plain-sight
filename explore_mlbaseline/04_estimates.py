#!/usr/bin/env python3
"""04: the pre-specified estimates (PRESPEC.md sections 2, 4, 5, 6): primary P, V6 placebo, V7 SE ratio, V8 influence,
secondaries S1-S7, inference checks I1-I3, DIAG-LOWER, eras, leave-one-out. DEV 2009-2023 ONLY.
Run once, after 03_models.py; nothing here feeds back into the model or its selection.

Writes out/04_estimates.log (via stdout) and out/04_main.csv, 04_secondary.csv, 04_placebo.csv, 04_inference.csv,
04_loo.csv, 04_lower_era.csv, 04_diag_games.csv (ids only, no names).
Usage: /usr/local/bin/python3 -B -W ignore explore_mlbaseline/04_estimates.py > explore_mlbaseline/out/04_estimates.log
"""
import sys

sys.dont_write_bytecode = True
import math  # noqa: E402
import os  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mlcommon as mc  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import statsmodels.api as sm  # noqa: E402

SEED = 20261117
NPERM, NBOOT = 20_000, 5_000
db, fr, S, low, excl = mc.load_cached()
pr = pd.read_parquet(os.path.join(mc.OUT, "preds.parquet"))
sel = mc.load_json("03_selection.json")
mc.assert_dev(pr)
assert (pr.game_id.values == db.game_id.values).all() and (pr.play_id.values == db.play_id.values).all()
print(f"primary baseline = {sel['primary']} (Ridge* alpha {sel['ridge_alpha']}, GBM* {sel['gbm_cfg']}); "
      f"V3 {sel['V3']}, V4 {sel['V4']}, V4-frame {sel['V4_frame']}, V5 no-flag {sel['V5_noflag']}\n")

# ---------------- dropback residuals and game-level window means
y = db.qb_epa.values
R = pd.DataFrame({"game_id": db.game_id.values, "qb": db.passer_player_id.values, "idx": db.qb_db_idx.values,
                  "raw": y,
                  "P": y - pr.pred_primary.values,
                  "S3": y - pr.pred_secondary_S3.values,
                  "S4": y - pr.pred_pregame.values,
                  "S6": y - pr.pred_primary.values - pr.season_resid_mean.values})
R = R.merge(fr[["game_id", "qb", "anchor_idx"]], on=["game_id", "qb"], how="inner")
R["win"] = np.where(R.idx < R.anchor_idx, "pre", np.where(R.idx > R.anchor_idx, "post", "anchor"))
W = R[R.win != "anchor"].groupby(["game_id", "qb", "win"])[["raw", "P", "S3", "S4", "S6"]].mean().unstack("win")
W.columns = [f"{a}_{b}" for a, b in W.columns]
G = fr.merge(W.reset_index(), on=["game_id", "qb"], how="left")
mc.assert_dev(G)
# consistency with the change-score frame
ok = G.in_primary
assert np.allclose(G.loc[ok, "raw_pre"], G.loc[ok, "pre"], atol=1e-12, equal_nan=True)
assert np.allclose(G.loc[ok, "raw_post"], G.loc[ok, "post"], atol=1e-12, equal_nan=True)
G["S1"] = G.P_post - G.P_pre
G["delta_chk"] = G.raw_post - G.raw_pre
assert np.allclose(G.loc[ok, "delta_chk"], G.loc[ok, "delta"], atol=1e-12, equal_nan=True)
F = G[G.in_primary].reset_index(drop=True)
FX = G[G.in_expanded].reset_index(drop=True)
assert len(F) == 5720 and len(FX) == 7078
print(f"frame {len(F)} QB-games; expanded frame {len(FX)}. Raw window means equal the change-score frame's (1e-12).")


def W_(a, b):
    return mc.welch(a, b)


def fmt(w):
    return (f"{w['est']:+.3f} (SE {w['se']:.4f}; CI {w['lo']:+.3f} to {w['hi']:+.3f}; p {w['p']:.4f}; "
            f"n {w['n_a']} vs {w['n_b']})")


# ---------------- inference helpers
def welch_t(xa, xb):
    return (xa.mean() - xb.mean()) / math.sqrt(xa.var(ddof=1) / len(xa) + xb.var(ddof=1) / len(xb))


def perm_p(x, isd, seed=SEED, B=NPERM):
    """Studentised (Welch t) permutation p, labels shuffled among DIAG+STAY games, group sizes fixed."""
    x = np.asarray(x, float)
    nd, N = int(isd.sum()), len(x)
    t0 = welch_t(x[isd], x[~isd])
    rng = np.random.default_rng(seed)
    tot, tot2 = x.sum(), (x ** 2).sum()
    cnt = 0
    for _ in range(B):
        idx = rng.choice(N, nd, replace=False)
        xd = x[idx]
        sd_, s2d = xd.sum(), (xd ** 2).sum()
        ns = N - nd
        ss, s2s = tot - sd_, tot2 - s2d
        md, ms = sd_ / nd, ss / ns
        vd = (s2d - nd * md ** 2) / (nd - 1)
        vs = (s2s - ns * ms ** 2) / (ns - 1)
        t = (md - ms) / math.sqrt(vd / nd + vs / ns)
        cnt += abs(t) >= abs(t0) - 1e-12
    return (1 + cnt) / (1 + B)


def cluster_boot(x, isd, cl, seed=SEED, B=NBOOT):
    """Resample QBs (all their DIAG and STAY games) with replacement; percentile CI and SE of DIAG-STAY."""
    x = np.asarray(x, float)
    codes, uq = pd.factorize(cl)
    Q = len(uq)
    sD = np.bincount(codes, weights=np.where(isd, x, 0), minlength=Q)
    nD = np.bincount(codes, weights=isd.astype(float), minlength=Q)
    sS = np.bincount(codes, weights=np.where(~isd, x, 0), minlength=Q)
    nS = np.bincount(codes, weights=(~isd).astype(float), minlength=Q)
    rng = np.random.default_rng(seed)
    est = []
    for _ in range(B // 500):
        draw = rng.integers(0, Q, (500, Q))
        w = np.zeros((500, Q))
        for i in range(500):
            w[i] = np.bincount(draw[i], minlength=Q)
        dn = w @ nD
        good = dn >= 2
        est.append(((w @ sD) / np.where(good, dn, 1) - (w @ sS) / (w @ nS))[good])
    est = np.concatenate(est)
    return np.percentile(est, [2.5, 97.5]), est.std(ddof=1), len(est)


def cluster_se(x, isd, cl):
    """OLS of x on [1, DIAG], CR1 by QB; returns (beta_DIAG, se, p)."""
    X = np.column_stack([np.ones(len(x)), isd.astype(float)])
    xtx = np.linalg.inv(X.T @ X)
    b = xtx @ X.T @ x
    u = x - X @ b
    codes = pd.factorize(cl)[0]
    Gc = codes.max() + 1
    Sg = np.zeros((Gc, 2))
    np.add.at(Sg, codes, X * u[:, None])
    n, k = X.shape
    V = (Gc / (Gc - 1)) * ((n - 1) / (n - k)) * xtx @ (Sg.T @ Sg) @ xtx
    se = math.sqrt(V[1, 1])
    return b[1], se, mc.pz(b[1] / se), Gc


def ancova(df, ycol, xcol, isd):
    X = sm.add_constant(np.column_stack([isd.astype(float), df[xcol].values]))
    r = sm.OLS(df[ycol].values, X).fit(cov_type="HC3")
    return dict(est=r.params[1], se=r.bse[1], lo=r.params[1] - 1.96 * r.bse[1], hi=r.params[1] + 1.96 * r.bse[1],
                p=r.pvalues[1], beta=r.params[2], n_a=int(isd.sum()), n_b=int((~isd).sum()))


# ---------------- per set
MAIN, SEC, PLAC, INF, LOO, LE, DG = [], [], [], [], [], [], []
for s in mc.SETS:
    g = F["g_" + s].values
    D, ST, LO = F[g == "DIAG"], F[g == "STAY"], F[g == "LOWER"]
    print(f"\n===================== {mc.LBL[s]} =====================")
    cs = W_(D.delta, ST.delta)
    p_ = W_(D.P_post, ST.P_post)
    ratio = p_["se"] / cs["se"]
    print(f"change score (existing)   DIAG-STAY {fmt(cs)}")
    print(f"P model-based post-only   DIAG-STAY {fmt(p_)}")
    print(f"V7 SE ratio P / change score = {ratio:.3f}")
    MAIN.append(dict(set=s, cs_est=cs["est"], cs_se=cs["se"], cs_lo=cs["lo"], cs_hi=cs["hi"], cs_p=cs["p"],
                     P_est=p_["est"], P_se=p_["se"], P_lo=p_["lo"], P_hi=p_["hi"], P_p=p_["p"], se_ratio=ratio,
                     n_diag=p_["n_a"], n_stay=p_["n_b"]))
    # V6 placebo
    pl = W_(D.P_pre, ST.P_pre)
    mdd = 2.8 * pl["se"]
    verdict = "FAIL" if pl["p"] < 0.05 else ("CAUTION" if abs(pl["est"]) >= 0.5 * abs(p_["est"]) else "PASS")
    print(f"V6 pre-hit placebo        DIAG-STAY {fmt(pl)}; MDD(80%) {mdd:.3f}; |placebo|/|P| = "
          f"{abs(pl['est']) / abs(p_['est']):.2f} -> {verdict}{'  [pass/fail set]' if s == 'b_fixes' else ''}")
    print(f"   group means: pre_res DIAG {D.P_pre.mean():+.3f} STAY {ST.P_pre.mean():+.3f} | post_res DIAG "
          f"{D.P_post.mean():+.3f} STAY {ST.P_post.mean():+.3f} | raw pre DIAG {D.raw_pre.mean():+.3f} STAY "
          f"{ST.raw_pre.mean():+.3f} | raw post DIAG {D.raw_post.mean():+.3f} STAY {ST.raw_post.mean():+.3f}")
    PLAC.append(dict(set=s, est=pl["est"], se=pl["se"], lo=pl["lo"], hi=pl["hi"], p=pl["p"], mdd80=mdd,
                     ratio_to_P=abs(pl["est"]) / abs(p_["est"]), verdict=verdict,
                     pre_res_diag=D.P_pre.mean(), pre_res_stay=ST.P_pre.mean(), post_res_diag=D.P_post.mean(),
                     post_res_stay=ST.P_post.mean()))
    # secondaries
    sec = {}
    sec["S1 residual change score"] = W_(D.S1, ST.S1)
    ds = F[(g == "DIAG") | (g == "STAY")]
    isd = (ds["g_" + s] == "DIAG").values
    sec["S2 ANCOVA (model residuals)"] = ancova(ds, "P_post", "P_pre", isd)
    sec["S2b ANCOVA (raw, no model)"] = ancova(ds, "raw_post", "raw_pre", isd)
    sec["S3 other all-feature baseline"] = W_(D.S3_post, ST.S3_post)
    sec["S4 pre-game-only baseline"] = W_(D.S4_post, ST.S4_post)
    gx = FX["g_" + s].values
    sec["S5 expanded frame (>=3 post only)"] = W_(FX[gx == "DIAG"].P_post, FX[gx == "STAY"].P_post)
    sec["S6 season-centred residuals"] = W_(D.S6_post, ST.S6_post)
    sec["S7 no model (raw post-only)"] = W_(D.raw_post, ST.raw_post)
    for k, w in sec.items():
        extra = f"; beta(pre) {w['beta']:+.3f}" if "beta" in w else ""
        print(f"{k:36s} {fmt(w)}{extra}")
        SEC.append(dict(set=s, spec=k, est=w["est"], se=w["se"], lo=w["lo"], hi=w["hi"], p=w["p"], n_diag=w["n_a"],
                        n_stay=w["n_b"], beta_pre=w.get("beta", np.nan)))
    # inference checks I1-I3 for P and the change score
    for lab, col in (("P", "P_post"), ("change score", "delta")):
        x = ds[col].values
        pp = perm_p(x, isd)
        ci, bse, nb = cluster_boot(x, isd, ds.qb.values)
        b, cse, cp, Gc = cluster_se(x, isd, ds.qb.values)
        wl = W_(x[isd], x[~isd])
        allp = max(wl["p"], pp, cp)
        print(f"I1-I3 {lab:13s} Welch p {wl['p']:.4f} | perm p {pp:.4f} | QB-cluster SE {cse:.4f} (p {cp:.4f}; "
              f"{Gc} QBs) | QB-cluster bootstrap SE {bse:.4f}, 95% CI {ci[0]:+.3f} to {ci[1]:+.3f} "
              f"| largest p {allp:.4f}")
        INF.append(dict(set=s, outcome=lab, est=wl["est"], welch_se=wl["se"], welch_p=wl["p"], perm_p=pp,
                        cl_se=cse, cl_p=cp, n_qb=Gc, boot_se=bse, boot_lo=ci[0], boot_hi=ci[1], boot_reps=nb,
                        largest_p=allp, n_diag_qbs=int(ds[isd].qb.nunique())))
    # DIAG-LOWER and eras (P)
    wl = W_(D.P_post, LO.P_post)
    wlc = W_(D.delta, LO.delta)
    print(f"P DIAG-LOWER              {fmt(wl)}   [change score: {wlc['est']:+.3f}, p {wlc['p']:.3f}]")
    LE.append(dict(set=s, contrast="DIAG-LOWER", era="2009-2023", P_est=wl["est"], P_se=wl["se"], P_lo=wl["lo"],
                   P_hi=wl["hi"], P_p=wl["p"], n_diag=wl["n_a"], n_comp=wl["n_b"], cs_est=wlc["est"], cs_p=wlc["p"]))
    for era, selr in (("2009-2012", F.season <= 2012), ("2013-2023", F.season >= 2013)):
        Fe = F[selr]
        ge = Fe["g_" + s].values
        for comp in ("STAY", "LOWER"):
            we = W_(Fe[ge == "DIAG"].P_post, Fe[ge == comp].P_post)
            wc = W_(Fe[ge == "DIAG"].delta, Fe[ge == comp].delta)
            print(f"P era {era} DIAG-{comp:5s}  {fmt(we)}   [change score: {wc['est']:+.3f}, p {wc['p']:.3f}]")
            LE.append(dict(set=s, contrast=f"DIAG-{comp}", era=era, P_est=we["est"], P_se=we["se"], P_lo=we["lo"],
                           P_hi=we["hi"], P_p=we["p"], n_diag=we["n_a"], n_comp=we["n_b"], cs_est=wc["est"],
                           cs_p=wc["p"]))
    # leave-one-DIAG-game-out: P, S1, S2, and the change score (for V8)
    full = {"P": p_["est"], "S1": sec["S1 residual change score"]["est"],
            "S2": sec["S2 ANCOVA (model residuals)"]["est"], "change score": cs["est"]}
    for i in D.index:
        gid = D.loc[i, "game_id"]
        Dx = D.drop(i)
        rows = {"P": W_(Dx.P_post, ST.P_post), "S1": W_(Dx.S1, ST.S1), "change score": W_(Dx.delta, ST.delta)}
        dsx = ds[~((ds.game_id == gid) & (ds.qb == D.loc[i, "qb"]))]
        rows["S2"] = ancova(dsx, "P_post", "P_pre", (dsx["g_" + s] == "DIAG").values)
        for k, w in rows.items():
            LOO.append(dict(set=s, design=k, dropped=gid, est=w["est"], p=w["p"], shift=w["est"] - full[k]))
    L = pd.DataFrame([r for r in LOO if r["set"] == s])
    for k in ("change score", "P", "S1", "S2"):
        Lk = L[L.design == k]
        lo_, hi_ = Lk.loc[Lk.est.idxmin()], Lk.loc[Lk.est.idxmax()]
        named = "; ".join(f"without {gid}: {float(Lk[Lk.dropped == gid].est.iloc[0]):+.3f} (shift "
                          f"{float(Lk[Lk.dropped == gid]['shift'].iloc[0]):+.3f})"
                          for gid in mc.INFLUENTIAL if gid in set(Lk.dropped))
        print(f"LOO {k:12s} full {full[k]:+.3f}; range {Lk.est.min():+.3f} (without {lo_.dropped}) to "
              f"{Lk.est.max():+.3f} (without {hi_.dropped}); largest p {Lk.p.max():.4f}; max |shift| "
              f"{Lk['shift'].abs().max():.3f}{'; ' + named if named else ''}")
    for x in D.itertuples():
        DG.append(dict(set=s, game_id=x.game_id, gsis_id=x.qb, season=x.season, n_pre=x.n_pre, n_post=x.n_post,
                       raw_pre=x.raw_pre, raw_post=x.raw_post, delta=x.delta, pre_res=x.P_pre, post_res=x.P_post,
                       resid_change=x.S1))

# ---------------- descriptive: pre/post residual relation among STAY games (what the ANCOVA slope reflects)
st = F[F.g_b_fixes == "STAY"]
print(f"\nSTAY games under (b+fixes): corr(pre_res, post_res) = {st.P_pre.corr(st.P_post):+.3f}; mean pre_res "
      f"{st.P_pre.mean():+.3f} (pre-window holds no sacks by construction), mean post_res {st.P_post.mean():+.3f}; "
      f"SD of post_res {st.P_post.std():.3f} vs SD of delta {st.delta.std():.3f}")

pd.DataFrame(MAIN).to_csv(os.path.join(mc.OUT, "04_main.csv"), index=False)
pd.DataFrame(SEC).to_csv(os.path.join(mc.OUT, "04_secondary.csv"), index=False)
pd.DataFrame(PLAC).to_csv(os.path.join(mc.OUT, "04_placebo.csv"), index=False)
pd.DataFrame(INF).to_csv(os.path.join(mc.OUT, "04_inference.csv"), index=False)
pd.DataFrame(LOO).to_csv(os.path.join(mc.OUT, "04_loo.csv"), index=False)
pd.DataFrame(LE).to_csv(os.path.join(mc.OUT, "04_lower_era.csv"), index=False)
pd.DataFrame(DG).to_csv(os.path.join(mc.OUT, "04_diag_games.csv"), index=False)
print("\nwrote 04_main.csv, 04_secondary.csv, 04_placebo.csv, 04_inference.csv, 04_loo.csv, 04_lower_era.csv, "
      "04_diag_games.csv")
