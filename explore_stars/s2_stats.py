#!/usr/bin/env python3
"""s2_stats.py — OUTCOME step (plan: explore_stars/PLAN.md, incl. the pre-outcome addendum).
Design 1 (same-clock triple difference), Design 2 (event study at the transition into DECIDED + placebo),
unadjusted versions, Design 3 (time-to-exit descriptives), secondary star definitions.
Run: /opt/homebrew/bin/python3 -I explore_stars/s2_stats.py"""
import sys, os, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scommon import *
from stcommon_cr1 import pval, cr1_cells, cr1_cells_V, did_cells, D2

t0 = time.time()
sys.stdout = Tee(os.path.join(OUT, "s2_log.txt"))
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
pg, fr, seq, base = load_base()
st = pd.read_parquet(os.path.join(OUT, "s1_pg_stars.parquet"))
assert (st.pgid.values == pg.pgid.values).all()
for c in st.columns:
    if c != "pgid":
        pg[c] = st[c].values
D = base & pg.conc.values.astype(bool)
U = base & pg.uninj.values.astype(bool)
P = fr.pgid.values; B_ = fr.bcode.values; Y_ = fr.miss.values.astype(np.int64); K = fr.bin5.values
cl_game = pd.factorize(pg.game_id)[0]
cl_player = pd.factorize(pg.gsis_id)[0]
Z = 1.959963984540054
# 8-cell saturated design: cell = s*4 + x*2 + h ; columns 1,h,x,hx,s,sh,sx,shx (x = DECIDED or post)
D8 = np.array([[1, h, x, h * x, s, s * h, s * x, s * h * x] for s in (0, 1) for x in (0, 1) for h in (0, 1)], float)


def ci(est, se):
    return est - Z * se, est + Z * se


# ---------------------------------------------------------------- design 1
def d1_stratum_design(idx, m1):
    """Returns cell ids (local), design matrix, strat contrast vector (on identity cells), local info."""
    h = m1[P[idx]].astype(np.int64); b = B_[idx].astype(np.int64); k = K[idx]
    n = np.bincount(k * 4 + b * 2 + h, minlength=13 * 4).reshape(13, 4)
    s = np.bincount(k * 4 + b * 2 + h, weights=Y_[idx], minlength=13 * 4).reshape(13, 4)
    keep = (n > 0).all(1)
    kb = np.flatnonzero(keep); KK = len(kb)
    remap = -np.ones(13, np.int64); remap[kb] = np.arange(KK)
    sel = keep[k]
    cell = remap[k[sel]] * 4 + b[sel] * 2 + h[sel]
    Dm = []
    for j in range(KK):
        for bb in (0, 1):
            for hh in (0, 1):
                e = np.zeros(KK - 1)
                if j > 0:
                    e[j - 1] = 1
                Dm.append(np.r_[1, hh, bb, hh * bb, e, e * hh, e * bb])
    Dm = np.array(Dm, float)
    nk = n[kb]; rk = s[kb] / nk
    did_k = (rk[:, 3] - rk[:, 2]) - (rk[:, 1] - rk[:, 0])
    w_k = nk[:, 1] + nk[:, 3]
    c = np.zeros(KK * 4)
    for j in range(KK):
        c[j * 4: j * 4 + 4] = (w_k[j] / w_k.sum()) * np.array([1, -1, -1, 1])
    det = pd.DataFrame(dict(bin=kb, n_close_un=nk[:, 0], n_close_conc=nk[:, 1], n_dec_un=nk[:, 2], n_dec_conc=nk[:, 3],
                            r_close_un=rk[:, 0], r_close_conc=rk[:, 1], r_dec_un=rk[:, 2], r_dec_conc=rk[:, 3], did=did_k))
    return idx[sel], cell, Dm, c, dict(bins_kept=KK, dropped=str([int(x) for x in np.flatnonzero((n > 0).any(1) & ~keep)])), det


def block(A, Bm):
    return np.block([[A, np.zeros((A.shape[0], Bm.shape[1]))], [np.zeros((Bm.shape[0], A.shape[1])), Bm]])


def design1(starcol, valid=None, label="", detail=False):
    s = pg[starcol].fillna(False).astype(bool).values
    v = np.ones(len(pg), bool) if valid is None else valid
    parts = {}
    for sname, sm in (("star", s), ("nonstar", ~s)):
        m1 = D & sm & v; m0 = U & sm & v
        idx = np.flatnonzero((m1 | m0)[P] & (Y_ >= 0) & (B_ < 2) & (K >= 0))
        parts[sname] = (m1, m0) + d1_stratum_design(idx, m1)
    (m1s, _, idx_s, cell_s, Dm_s, c_s, inf_s, det_s) = parts["star"]
    (m1n, _, idx_n, cell_n, Dm_n, c_n, inf_n, det_n) = parts["nonstar"]
    idx = np.r_[idx_s, idx_n]; cell = np.r_[cell_s, cell_n + Dm_s.shape[0]]; y = Y_[idx]
    Dm = block(Dm_s, Dm_n)
    ks = Dm_s.shape[1]
    out = dict(definition=starcol, label=label)
    for cname, cl in (("game", cl_game), ("player", cl_player)):
        beta, V, G = cr1_cells_V(cell, y, cl[P[idx]], Dm)
        bs, bn = beta[3], beta[ks + 3]
        vs, vn = V[3, 3], V[ks + 3, ks + 3]
        vt = vs + vn - 2 * V[3, ks + 3]
        if cname == "game":
            out.update(reg_star=bs, reg_star_se=np.sqrt(vs), reg_nonstar=bn, reg_nonstar_se=np.sqrt(vn), reg_triple=bs - bn,
                       reg_triple_se=np.sqrt(vt), G=G)
            out["reg_star_p"] = pval(bs / np.sqrt(vs)); out["reg_nonstar_p"] = pval(bn / np.sqrt(vn))
            out["reg_triple_p"] = pval((bs - bn) / np.sqrt(vt))
        else:
            out["reg_triple_p_player"] = pval((bs - bn) / np.sqrt(vt)); out["reg_star_p_player"] = pval(bs / np.sqrt(vs))
        # strat: identity cells
        I = np.eye(Dm.shape[0])
        mu, Vc, _ = cr1_cells_V(cell, y, cl[P[idx]], I)
        cs = np.r_[c_s, np.zeros(len(c_n))]; cn = np.r_[np.zeros(len(c_s)), c_n]; ct = cs - cn
        if cname == "game":
            out.update(strat_star=cs @ mu, strat_star_se=np.sqrt(cs @ Vc @ cs), strat_nonstar=cn @ mu,
                       strat_nonstar_se=np.sqrt(cn @ Vc @ cn), strat_triple=ct @ mu, strat_triple_se=np.sqrt(ct @ Vc @ ct))
            out["strat_star_p"] = pval(out["strat_star"] / out["strat_star_se"])
            out["strat_triple_p"] = pval(out["strat_triple"] / out["strat_triple_se"])
    # unadjusted: all CLOSE/DECIDED rows (incl. bins dropped above), 8-cell saturated
    sv = s & v
    idxu = np.flatnonzero(((D | U) & v)[P] & (Y_ >= 0) & (B_ < 2))
    h = D[P[idxu]].astype(np.int64); x = B_[idxu].astype(np.int64); ss = sv[P[idxu]].astype(np.int64)
    beta, se, G = cr1_cells(ss * 4 + x * 2 + h, Y_[idxu], cl_game[P[idxu]], D8)
    out.update(unadj_nonstar=beta[3], unadj_nonstar_se=se[3], unadj_triple=beta[7], unadj_triple_se=se[7],
               unadj_triple_p=pval(beta[7] / se[7]))
    bS, seS, _ = cr1_cells(x[ss == 1] * 2 + h[ss == 1], Y_[idxu][ss == 1], cl_game[P[idxu]][ss == 1], D2)
    out.update(unadj_star=bS[3], unadj_star_se=seS[3], unadj_star_p=pval(bS[3] / seS[3]),
               unadj_nonstar_p=pval(beta[3] / se[3]))
    out.update(star_conc_pg=len(np.unique(P[idx_s][m1s[P[idx_s]]])), nonstar_conc_pg=len(np.unique(P[idx_n][m1n[P[idx_n]]])),
               star_bins=inf_s["bins_kept"], star_dropped=inf_s["dropped"], nonstar_bins=inf_n["bins_kept"], nonstar_dropped=inf_n["dropped"])
    if detail:
        return out, det_s, det_n
    return out


# ---------------------------------------------------------------- design 2
def design2(starcol, ev, valid=None, label=""):
    s = pg[starcol].fillna(False).astype(bool).values
    v = np.ones(len(pg), bool) if valid is None else valid
    idx, per = window_rows(fr, ((D | U) & v)[P], ev)
    p = P[idx]; y = Y_[idx]
    h = D[p].astype(np.int64); ss = (s & v)[p].astype(np.int64); x = per.astype(np.int64)
    cell = ss * 4 + x * 2 + h
    out = dict(definition=starcol, label=label)
    beta, se, G = cr1_cells(cell, y, cl_game[p], D8)
    out.update(triple=beta[7], triple_se=se[7], triple_p=pval(beta[7] / se[7]), nonstar=beta[3], nonstar_se=se[3],
               nonstar_p=pval(beta[3] / se[3]), G=G)
    bS, seS, _ = cr1_cells(x[ss == 1] * 2 + h[ss == 1], y[ss == 1], cl_game[p][ss == 1], D2)
    out.update(star=bS[3], star_se=seS[3], star_p=pval(bS[3] / seS[3]))
    _, sep, _ = cr1_cells(cell, y, cl_player[p], D8)
    out["triple_p_player"] = pval(beta[7] / sep[7])
    n = np.bincount(cell, minlength=8); r = np.bincount(cell, weights=y, minlength=8) / np.maximum(n, 1)
    for sname, so in (("non", 0), ("star", 4)):
        for xn, xo in (("pre", 0), ("post", 2)):
            for hn, ho in (("un", 0), ("conc", 1)):
                out[f"r_{sname}_{xn}_{hn}"] = r[so + xo + ho]; out[f"n_{sname}_{xn}_{hn}"] = int(n[so + xo + ho])
    out["star_conc_pg"] = len(np.unique(p[(h == 1) & (ss == 1)])); out["nonstar_conc_pg"] = len(np.unique(p[(h == 1) & (ss == 0)]))
    out["star_conc_pg_post"] = len(np.unique(p[(h == 1) & (ss == 1) & (x == 1)]))
    out["star_conc_exits_post"] = int(y[(h == 1) & (ss == 1) & (x == 1)].sum())
    out["star_conc_exits_pre"] = int(y[(h == 1) & (ss == 1) & (x == 0)].sum())
    out["non_conc_exits_post"] = int(y[(h == 1) & (ss == 0) & (x == 1)].sum())
    out["non_conc_exits_pre"] = int(y[(h == 1) & (ss == 0) & (x == 0)].sum())
    return out


# ---------------------------------------------------------------- reproduction check (full sample, no split)
_idx = np.flatnonzero((D | U)[P] & (Y_ >= 0) & (B_ < 2) & (K >= 0))
_i, _cell, _Dm, _c, _inf, _ = d1_stratum_design(_idx, D)
_b, _se, _ = cr1_cells(_cell, Y_[_i], cl_game[P[_i]], _Dm)
_mu, _V, _ = cr1_cells_V(_cell, Y_[_i], cl_game[P[_i]], np.eye(_Dm.shape[0]))
_iu = np.flatnonzero((D | U)[P] & (Y_ >= 0) & (B_ < 2))
_u = did_cells(B_[_iu].astype(int), D[P[_iu]].astype(int), Y_[_iu])["did"]
print(f"[repro] full-sample D1 reg {_b[3]:+.6f} (explore_timing A5 all: -0.0027), strat {_c @ _mu:+.6f} (explore_timing: -0.0005), "
      f"unadj {_u:+.6f} (official +0.010498)")
assert abs(_u - 0.010498) < 5e-6
assert abs(_b[3] - (-0.0027)) < 1e-4 and abs(_c @ _mu - (-0.0005)) < 1e-4
print("[repro] PASS\n")

fwd = pd.read_csv(os.path.join(OUT, "s1_forward_events.csv"))
plc = pd.read_csv(os.path.join(OUT, "s1_placebo_events.csv"))
fwd["game_id"] = fwd.game_id.astype(str); plc["game_id"] = plc.game_id.astype(str)

DEFS = [("star_c", None, "PRIMARY contract top-20%"),
        ("star_c_lag1", None, "contract signed <= season-1"),
        ("star_c_drop", pg.valid_c_drop.fillna(False).astype(bool).values, "contract, unmatched dropped"),
        ("star_r1", None, "first-round pick"),
        ("star_snap", None, "prior-season snaps >= 0.90")]
R1, R2 = [], []
for col, valid, lab in DEFS:
    if col == "star_c":
        o, det_s, det_n = design1(col, valid, lab, detail=True)
        det_s.to_csv(os.path.join(OUT, "s2_d1_bins_star.csv"), index=False)
        det_n.to_csv(os.path.join(OUT, "s2_d1_bins_nonstar.csv"), index=False)
    else:
        o = design1(col, valid, lab)
    R1.append(o)
    R2.append(dict(design2(col, fwd, valid, lab), events="forward crossing"))
    R2.append(dict(design2(col, plc, valid, lab), events="placebo score change"))
R1 = pd.DataFrame(R1); R2 = pd.DataFrame(R2)
R1.to_csv(os.path.join(OUT, "s2_design1.csv"), index=False)
R2.to_csv(os.path.join(OUT, "s2_design2.csv"), index=False)


def f(e, se_, p=None):
    lo, hi = ci(e, se_)
    s = f"{100 * e:+.2f} [{100 * lo:+.2f}, {100 * hi:+.2f}]"
    return s + (f" p={p:.3f}" if p is not None else "")


print("DESIGN 1 (pp per play; CR1 game; reg = primary estimator)")
for _, r in R1.iterrows():
    print(f"\n  {r.label}: star conc pg {r.star_conc_pg}, non-star {r.nonstar_conc_pg}; bins kept star {r.star_bins} "
          f"(dropped {r.star_dropped}), non-star {r.nonstar_bins} (dropped {r.nonstar_dropped})")
    print(f"    reg   star {f(r.reg_star, r.reg_star_se, r.reg_star_p)} | non-star {f(r.reg_nonstar, r.reg_nonstar_se, r.reg_nonstar_p)} | "
          f"TRIPLE {f(r.reg_triple, r.reg_triple_se, r.reg_triple_p)} (player p {r.reg_triple_p_player:.3f})")
    print(f"    strat star {f(r.strat_star, r.strat_star_se, r.strat_star_p)} | non-star {f(r.strat_nonstar, r.strat_nonstar_se)} | "
          f"TRIPLE {f(r.strat_triple, r.strat_triple_se, r.strat_triple_p)}")
    print(f"    UNADJ (timing-confounded) star {f(r.unadj_star, r.unadj_star_se, r.unadj_star_p)} | non-star "
          f"{f(r.unadj_nonstar, r.unadj_nonstar_se, r.unadj_nonstar_p)} | TRIPLE {f(r.unadj_triple, r.unadj_triple_se, r.unadj_triple_p)}")
print("\nDESIGN 2 (pp per play; (post-pre) x (conc-uninj); CR1 game)")
for _, r in R2.iterrows():
    print(f"\n  {r.label} / {r.events}: at-risk conc pg star {r.star_conc_pg}, non-star {r.nonstar_conc_pg}; G {r.G}")
    print(f"    star {f(r.star, r.star_se, r.star_p)} | non-star {f(r.nonstar, r.nonstar_se, r.nonstar_p)} | "
          f"TRIPLE {f(r.triple, r.triple_se, r.triple_p)} (player p {r.triple_p_player:.3f})")
    print(f"    rates star: conc pre {r.r_star_pre_conc:.4f} (n {r.n_star_pre_conc}) post {r.r_star_post_conc:.4f} (n {r.n_star_post_conc}); "
          f"un pre {r.r_star_pre_un:.4f} post {r.r_star_post_un:.4f}")
    print(f"    rates non: conc pre {r.r_non_pre_conc:.4f} (n {r.n_non_pre_conc}) post {r.r_non_post_conc:.4f} (n {r.n_non_post_conc}); "
          f"un pre {r.r_non_pre_un:.4f} post {r.r_non_post_un:.4f}")
    print(f"    concussed exits (miss=1 rows) star pre/post {r.star_conc_exits_pre}/{r.star_conc_exits_post}; "
          f"non-star {r.non_conc_exits_pre}/{r.non_conc_exits_post}")

# ---------------------------------------------------------------- design 3: time to exit (descriptive)
print("\nDESIGN 3 — time to exit, concussed regulars with >= 5 team side plays after their last on-field play")
fx = fr[D[P]]
last = fx.sort_values(["pgid", "play_id"]).groupby("pgid").tail(1).set_index("pgid")
nrows = fx.groupby("pgid").size()
cg = pg[D].set_index("pgid")
print(f"  frame rows = his non-ST on-field plays on his side; median rows per concussed pg {int(nrows.median())}")
ex = cg[cg.team_side_plays_after_last_part.fillna(0) >= 5].copy()
ex["minute"] = last.t.reindex(ex.index) / 60
ex["state"] = last.bcode.reindex(ex.index).map({0: "CLOSE", 1: "DECIDED", 2: "MID"})
ex["star"] = np.where(ex.star_c.astype(bool), "star", "non-star")
print(f"  exited: {len(ex)} of {len(cg)} (star {int((ex.star == 'star').sum())} of {int(cg.star_c.astype(bool).sum())}; "
      f"non-star {int((ex.star == 'non-star').sum())} of {int((~cg.star_c.astype(bool)).sum())})")
d3 = (ex.groupby(["star", "state"]).minute.agg(n="size", median="median", q25=lambda x: x.quantile(.25), q75=lambda x: x.quantile(.75))
      .reset_index())
tot = ex.groupby("star").minute.agg(n="size", median="median", q25=lambda x: x.quantile(.25), q75=lambda x: x.quantile(.75)).reset_index()
tot["state"] = "all"
d3 = pd.concat([d3, tot[d3.columns]], ignore_index=True)
print(d3.to_string(index=False, float_format=lambda x: f"{x:.1f}"))
sh = pd.crosstab(ex.star, ex.state, normalize="index")
print("  state-at-exit shares:\n", sh.round(3).to_string())
d3.to_csv(os.path.join(OUT, "s3_time_to_exit.csv"), index=False)
# exit share by star
es = pd.DataFrame(dict(star=np.where(cg.star_c.astype(bool), "star", "non-star"),
                       exited=cg.team_side_plays_after_last_part.fillna(0) >= 5))
print("  exit share:", es.groupby("star").exited.mean().round(3).to_dict())

# ---------------------------------------------------------------- verdict (primary)
r1 = R1[R1.definition == "star_c"].iloc[0]
r2 = R2[(R2.definition == "star_c") & (R2.events == "forward crossing")].iloc[0]
sup = (r1.reg_triple > 0) and (r1.reg_triple_p < 0.05) and (r2.triple > 0)
sug = (not sup) and ((r1.reg_triple > 0 and r1.reg_triple_p < 0.10) or (r2.triple > 0 and r2.triple_p < 0.10))
verdict = "SUPPORTED" if sup else ("SUGGESTIVE" if sug else "NOT DETECTED")
print(f"\nVERDICT (primary): {verdict}  [D1 triple {r1.reg_triple:+.4f} p {r1.reg_triple_p:.3f}; D2 triple {r2.triple:+.4f} p {r2.triple_p:.3f}]")
print(f"done {time.time() - t0:.0f}s")
