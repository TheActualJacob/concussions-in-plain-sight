#!/usr/bin/env python3
"""q1_timing_qb.py — EXPLORATORY game-clock check of the QB removal statistics (plan: explore_timing_qb/PLAN.md).

DEV seasons 2009-2023 ONLY (read filter + asserts). Reads (never writes) tables/, explore_otherinj/ (code + y2_stats.csv),
data_raw/nflverse/pbp_{2009..2023}.parquet. Writes only explore_timing_qb/out/. Step 0 reproduction must pass first.
Run: /opt/homebrew/bin/python3 -I explore_timing_qb/q1_timing_qb.py"""
import sys, os, time, math
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(ROOT, "explore_otherinj"))
import numpy as np, pandas as pd
import pyarrow.dataset as pds
from qcommon import pval, cr1_cells, cr1_cells_V
import ycommon as yc                       # verbatim frozen e2b, cluster_ols, label_sets, removal_rows
from y2_stats import gameflag, with_flag   # read-only import (main guarded)

OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
SEASONS = list(range(2009, 2024))
assert max(SEASONS) <= 2023
SEED, B = 20261102, 2000
t0 = time.time()


class Tee:
    def __init__(self, p): self.f = open(p, "w"); self.o = sys.stdout
    def write(self, s): self.o.write(s); self.f.write(s)
    def flush(self): self.o.flush(); self.f.flush()


sys.stdout = Tee(os.path.join(OUT, "q1_log.txt"))
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)


def load(path, cols=None):
    f = (pds.field("season") >= 2009) & (pds.field("season") <= 2023)
    df = pds.dataset(path).to_table(columns=cols, filter=f).to_pandas()
    assert len(df) and df.season.min() >= 2009 and df.season.max() <= 2023, "data outside 2009-2023"
    return df


# ---------------- load (DEV only) ----------------
assert yc.verify_frozen_copies()
db = load(os.path.join(ROOT, "tables", "qb_dropbacks.parquet"))
db = db.drop(columns=[c for c in db.columns if c.startswith("__index")])
ga = load(os.path.join(ROOT, "tables", "qb_games.parquet"))
lab = yc.label_sets("primary", games=set(yc.gkey(ga)))
for c in ("HEAD", "ALL-NON-HEAD"):
    assert all(2009 <= k[1] <= 2023 for k in lab[c])
uninj = set(yc.gkey(ga)) - lab["ANY"]
pbp = pd.concat([load(os.path.join(ROOT, "data_raw", "nflverse", f"pbp_{y}.parquet"),
                      ["game_id", "play_id", "season", "qtr", "game_seconds_remaining"]) for y in SEASONS], ignore_index=True)
assert pbp.season.max() <= 2023
otmax = pbp[pbp.qtr == 5].groupby("game_id").game_seconds_remaining.max()
otL = {g: (600.0 if v <= 600 else 900.0) for g, v in otmax.items()}
print(f"DEV rows: dropbacks {len(db):,} ({db.season.min()}-{db.season.max()}), QB-games {len(ga):,}; "
      f"OT games {len(otL)} (L=600: {sum(v == 600 for v in otL.values())}); max qtr {db.qtr.max():.0f}")


def elapsed(gid, gsr, qtr):
    gsr = np.asarray(gsr, float); qtr = np.asarray(qtr, float)
    L = np.array([otL.get(g, 900.0) for g in gid])
    return np.where(qtr <= 4, 3600 - gsr, np.where(qtr == 5, 3600 + (L - gsr), np.nan))


db["t"] = elapsed(db.game_id.values, db.game_seconds_remaining.values, db.qtr.values)

# removal rows (frozen construction), flags
R = yc.removal_rows(db).reset_index(drop=True)
R["bcode"] = R["band"].map({"CLOSE": 0, "DECIDED": 1, "MID": 2}).values
F = {"HEAD": gameflag(R, ga, lab["HEAD"]), "ANH": gameflag(R, ga, lab["ALL-NON-HEAD"]), "UNINJ": gameflag(R, ga, uninj)}
first = db.sort_values(["game_id", "posteam", "team_db_idx"]).drop_duplicates(["game_id", "posteam"])
starters = set(zip(first.game_id, first.passer_player_id))
F["START_UNDIAG"] = np.array([k in starters for k in zip(R.game_id, R.passer_player_id)]) & ~F["HEAD"]
Y = R.miss.values.astype(np.int64); BC = R.bcode.values.astype(np.int64); V = R.violent.values.astype(np.int64)
QT = R.qtr.values.astype(float); GSR = R.game_seconds_remaining.values.astype(float); T = R.t.values.astype(float)
Q13 = (QT <= 3)
CLG = pd.factorize(R.game_id)[0]; CLQ = pd.factorize(R.passer_player_id)[0]
print(f"removal rows {len(R):,}; missing clock {int(np.isnan(T).sum())}; OT rows {int((QT == 5).sum())}")

# ---------------- statistic definitions ----------------
# each: rows mask (non-MID applied later), X array, optional h (3a)
H = F["HEAD"].astype(np.int64)
STATS = {
    "S4":     dict(rows=F["HEAD"], X=V, h=None, w=lambda m: V[m] == 1),
    "1-ANH":  dict(rows=F["ANH"], X=V, h=None, w=lambda m: V[m] == 1),
    "2-HEAD": dict(rows=F["HEAD"] | F["UNINJ"], X=H, h=None, w=lambda m: H[m] == 1),
    "3b":     dict(rows=F["HEAD"] | F["ANH"], X=H, h=None, w=lambda m: H[m] == 1),
    "3a":     dict(rows=F["HEAD"] | F["ANH"], X=V, h=H, w=lambda m: (V[m] == 1) & (H[m] == 1)),
}


def sel(name, q13=False, clock=False):
    m = STATS[name]["rows"] & (BC < 2)
    if q13:
        m &= Q13
    if clock:
        m &= np.isfinite(T)
    return np.flatnonzero(m)


# ---------------- Step 0: reproduction ----------------
ref = pd.read_csv(os.path.join(ROOT, "explore_otherinj", "out", "y2_stats.csv"))
ref = ref[(ref.frame == "a") & (ref.spec == "primary")]
REFKEY = {"S4": ("1", "HEAD"), "1-ANH": ("1", "ALL-NON-HEAD"), "2-HEAD": ("2", "HEAD"),
          "3a": ("3a", "HEAD-ALL-NON-HEAD"), "3b": ("3b", "HEAD-ALL-NON-HEAD")}


def frozen(name, q13):
    """Estimate + independent p via the verbatim frozen e2b, exactly as y2_stats.py builds its inputs."""
    if name in ("S4", "1-ANH"):
        r = yc.e2b(db, with_flag(ga, lab["HEAD" if name == "S4" else "ALL-NON-HEAD"]), diag_only=True, q13=q13)
        return r["did"], r["p"], r.get("cells")
    if name in ("2-HEAD", "3b"):
        pv = db.copy()
        pv["violent"] = [int((p, s, w) in lab["HEAD"]) for p, s, w in zip(pv.passer_player_id, pv.season, pv.week)]
        other = uninj if name == "2-HEAD" else lab["ALL-NON-HEAD"]
        r = yc.e2b(pv, with_flag(ga, lab["HEAD"] | other), diag_only=True, q13=q13)
        return r["did"], r["p"], r.get("cells")
    a = yc.e2b(db, with_flag(ga, lab["HEAD"]), diag_only=True, q13=q13)
    b = yc.e2b(db, with_flag(ga, lab["ALL-NON-HEAD"]), diag_only=True, q13=q13)
    est = a["did"] - b["did"]
    se = math.sqrt((a["did"] / a["z"]) ** 2 + (b["did"] / b["z"]) ** 2)
    return est, pval(est / se), None


def unadj_cluster(name, idx):
    d = (BC[idx] == 1).astype(float); x = STATS[name]["X"][idx].astype(float); y = Y[idx]
    if STATS[name]["h"] is None:
        X = np.column_stack([np.ones(len(idx)), x, d, x * d]); j = 3
    else:
        h = STATS[name]["h"][idx].astype(float)
        X = np.column_stack([np.ones(len(idx)), x, d, h, x * d, x * h, d * h, x * d * h]); j = 7
    out = {}
    for cn, cl in (("game", CLG), ("qb", CLQ)):
        b, se, G = yc.cluster_ols(y, X, cl[idx])
        out[cn] = (b[j], se[j], pval(b[j] / se[j]), G)
    return out


REPRO, ok_all = [], True
for name in STATS:
    for q13 in (False, True):
        est, p_ind, cells = frozen(name, q13)
        idx = sel(name, q13)
        cl = unadj_cluster(name, idx)
        rr = ref[(ref.stat == REFKEY[name][0]) & (ref.category == REFKEY[name][1]) & (ref.quarters == ("Q1-3" if q13 else "all"))].iloc[0]
        ok = (abs(est - rr.est) < 1e-9 and abs(cl["game"][0] - est) < 1e-9 and abs(p_ind - rr.p_indep) < 1e-9
              and abs(cl["game"][2] - rr.p_cl_game) < 1e-9 and abs(cl["qb"][2] - rr.p_cl_qb) < 1e-9
              and abs(cl["game"][1] - rr.se_cl_game) < 1e-9 and cl["game"][3] == rr.G_game and cl["qb"][3] == rr.G_qb)
        if name == "S4" and not q13:   # audit/a2 printed values
            ok &= (round(est, 4) == 0.1548 and round(p_ind, 4) == 0.0544 and round(cl["game"][2], 4) == 0.0373
                   and round(cl["qb"][2], 4) == 0.0358 and cl["game"][3] == 78 and cl["qb"][3] == 63)
        ok_all &= ok
        REPRO.append(dict(stat=name, quarters="Q1-3" if q13 else "all", est=est, ref_est=rr.est, se_game=cl["game"][1],
                          p_indep=p_ind, ref_p_indep=rr.p_indep, p_game=cl["game"][2], ref_p_game=rr.p_cl_game,
                          p_qb=cl["qb"][2], ref_p_qb=rr.p_cl_qb, G_game=cl["game"][3], G_qb=cl["qb"][3], n_rows=len(idx),
                          match=ok))
REPRO = pd.DataFrame(REPRO)
print("\n[Step 0] reproduction vs explore_otherinj/out/y2_stats.csv (frame a, primary) and audit/a2:")
print(REPRO.to_string(index=False))
REPRO.to_csv(os.path.join(OUT, "q0_reproduction.csv"), index=False)
assert ok_all, "REPRODUCTION FAILED — stop"
print(f"REPRODUCTION: PASS ({time.time() - t0:.0f}s)\n")


# ---------------- binning ----------------
def bins_of(scheme):
    w = {"5min": 300, "2min": 120, "10min": 600}[scheme]
    nreg = 3600 // w
    b = np.minimum(np.floor((3600 - GSR) / w), nreg - 1)
    b = np.where(QT == 5, nreg, b)
    b = np.where(np.isfinite(QT) & np.isfinite(GSR), b, -1)
    return b.astype(np.int64), nreg + 1


def clock_adjusted(name, scheme, q13=False, detail=False):
    st = STATS[name]
    idx_all = sel(name, q13)
    bins, nb = bins_of(scheme)
    idx = idx_all[bins[idx_all] >= 0]
    n_noclock = len(idx_all) - len(idx)
    x = st["X"][idx]; d = BC[idx]; y = Y[idx]; k = bins[idx]
    ddd = st["h"] is not None
    nc = 8 if ddd else 4
    h = st["h"][idx] if ddd else np.zeros(len(idx), np.int64)
    cell = k * nc + h * 4 + d * 2 + x            # within bin: [h][d][x]
    n = np.bincount(cell, minlength=nb * nc).reshape(nb, nc)
    s = np.bincount(cell, weights=y, minlength=nb * nc).reshape(nb, nc)
    present = (n > 0).any(1); keep = (n > 0).all(1)
    dropped = [int(z) for z in np.flatnonzero(present & ~keep)]
    kb = np.flatnonzero(keep); K = len(kb)
    remap = -np.ones(nb, np.int64); remap[kb] = np.arange(K)
    m = keep[k]
    idx, x, d, y, h, k2 = idx[m], x[m], d[m], y[m], h[m], remap[k[m]]
    cell = k2 * nc + h * 4 + d * 2 + x
    nk = n[kb]; rk = s[kb] / nk
    base4 = np.array([1, -1, -1, 1])            # order (d0x0, d0x1, d1x0, d1x1): +1 -1 -1 +1
    if ddd:
        did_k = (rk[:, 4:] @ base4) - (rk[:, :4] @ base4)
        w_k = nk[:, 5] + nk[:, 7]                # HEAD, violent, CLOSE + DEC
        cvec_bin = np.r_[-base4, base4]
    else:
        did_k = rk @ base4
        w_k = nk[:, 1] + nk[:, 3]                # X=1, CLOSE + DEC
        cvec_bin = base4
    est = float((w_k * did_k).sum() / w_k.sum())
    c = np.zeros(K * nc)
    for j in range(K):
        c[j * nc:(j + 1) * nc] = (w_k[j] / w_k.sum()) * cvec_bin
    out = dict(stat=name, scheme=scheme, quarters="Q1-3" if q13 else "all", n_rows=len(idx), n_rows_noclock=n_noclock,
               bins_kept=K, bins_dropped=str(dropped), rows_in_dropped_bins=int((~m).sum()), strat_est=est)
    I = np.eye(K * nc)
    for cn, cl in (("game", CLG), ("qb", CLQ)):
        mu, Vc, G = cr1_cells_V(cell, y, cl[idx], I)
        assert abs(c @ mu - est) < 1e-12
        se = float(np.sqrt(c @ Vc @ c))
        out[f"strat_se_{cn}"] = se; out[f"strat_p_{cn}"] = pval(est / se)
    # regression
    rows_ = []
    for j in range(K):
        e = np.zeros(K - 1)
        if j > 0:
            e[j - 1] = 1
        for hh in ((0, 1) if ddd else (0,)):
            for dd in (0, 1):
                for xx in (0, 1):
                    base = np.r_[1, xx, dd, xx * dd, e, e * xx, e * dd]
                    rows_.append(np.r_[base, hh * base] if ddd else base)
    Dm = np.array(rows_, float)
    jcoef = (4 + 3 * (K - 1)) + 3 if ddd else 3
    for cn, cl in (("game", CLG), ("qb", CLQ)):
        beta, se, G = cr1_cells(cell, y, cl[idx], Dm)
        out["reg_est"] = float(beta[jcoef]); out[f"reg_se_{cn}"] = float(se[jcoef])
        out[f"reg_p_{cn}"] = pval(beta[jcoef] / se[jcoef]); out[f"G_{cn}"] = G
    if not ddd:
        Hk = 1.0 / (1.0 / nk).sum(1)
        assert abs((Hk * did_k).sum() / Hk.sum() - out["reg_est"]) < 1e-9
    else:   # reg DDD == difference of the two groups' separate clock-adjusted regressions on the same bins
        sub = []
        for hh in (1, 0):
            mm = h == hh
            cell1 = k2[mm] * 4 + d[mm] * 2 + x[mm]
            D1 = []
            for j in range(K):
                e = np.zeros(K - 1)
                if j > 0:
                    e[j - 1] = 1
                for dd in (0, 1):
                    for xx in (0, 1):
                        D1.append(np.r_[1, xx, dd, xx * dd, e, e * xx, e * dd])
            bb, _, _ = cr1_cells(cell1, y[mm], CLG[idx][mm], np.array(D1, float))
            sub.append(bb[3])
        assert abs((sub[0] - sub[1]) - out["reg_est"]) < 1e-9
    # unadjusted on same rows
    if ddd:
        X = np.column_stack([np.ones(len(idx)), x, d, h, x * d, x * h, d * h, x * d * h]); jj = 7
    else:
        X = np.column_stack([np.ones(len(idx)), x, d, x * d]); jj = 3
    bu, su, _ = yc.cluster_ols(y, X.astype(float), CLG[idx])
    out.update(unadj_same_rows=float(bu[jj]), unadj_same_rows_p_game=pval(bu[jj] / su[jj]))
    if detail:
        det = pd.DataFrame(nk, columns=[f"n_{a}" for a in (["h0d0x0", "h0d0x1", "h0d1x0", "h0d1x1", "h1d0x0", "h1d0x1", "h1d1x0", "h1d1x1"]
                                                            if ddd else ["d0x0", "d0x1", "d1x0", "d1x1"])])
        det.insert(0, "bin", kb)
        det["did"] = did_k; det["w_strat"] = w_k / w_k.sum()
        if not ddd:
            det["w_reg"] = Hk / Hk.sum()
        det.insert(0, "quarters", out["quarters"]); det.insert(0, "scheme", scheme); det.insert(0, "stat", name)
        return out, det
    return out


RES, DET = [], []
for name in STATS:
    for scheme in ("5min", "2min", "10min"):
        for q13 in (False, True):
            o, det = clock_adjusted(name, scheme, q13, detail=True)
            RES.append(o); DET.append(det)
RES = pd.DataFrame(RES)
cols = ["stat", "scheme", "quarters", "unadj_same_rows", "strat_est", "strat_se_game", "strat_p_game", "strat_p_qb",
        "reg_est", "reg_se_game", "reg_p_game", "reg_p_qb", "bins_kept", "bins_dropped", "rows_in_dropped_bins", "n_rows"]
RES = RES[cols + [c for c in RES.columns if c not in cols]]
RES.to_csv(os.path.join(OUT, "q1_clock_adjusted.csv"), index=False)
pd.concat(DET, ignore_index=True).to_csv(os.path.join(OUT, "q1_bin_detail.csv"), index=False)
print("[1/3] clock-adjusted estimates:")
print(RES[cols].round(4).to_string(index=False))
print(f"({time.time() - t0:.0f}s)\n")

# ---------------- 2: time-aligned permutations ----------------
# team paths: all of the team's dropbacks in the game (a2 source = frozen dropback table)
PATH_GSR, PATH_T = {}, {}
for (gid, team), v in db.groupby(["game_id", "posteam"], sort=False):
    lev = (v["wp"] - 0.5).abs().values
    bc = np.where(lev <= 0.20, 0, np.where(lev > 0.35, 1, 2))
    o = np.argsort(v["game_seconds_remaining"].values, kind="stable")
    PATH_GSR[(gid, team)] = (v["game_seconds_remaining"].values.astype(float)[o], bc[o])
    tt = v["t"].values.astype(float); fin = np.isfinite(tt)
    o2 = np.argsort(tt[fin], kind="stable")
    PATH_T[(gid, team)] = (tt[fin][o2], bc[fin][o2])


def nearest_band(path, t):
    ts, bc = path
    j = np.clip(np.searchsorted(ts, t), 0, len(ts) - 1)
    jm = np.clip(j - 1, 0, len(ts) - 1)
    j = np.where(np.abs(ts[jm] - t) < np.abs(ts[j] - t), jm, j)
    return bc[j]


def did16(c):
    """c: 16 counts [q13][band][x][miss] -> {'all','Q1-3'} DiD."""
    c = np.asarray(c, float).reshape(2, 2, 2, 2)
    out = {}
    for q, a in (("all", c.sum(0)), ("Q1-3", c[1])):
        n = a.sum(-1)
        if (n == 0).any():
            out[q] = np.nan; continue
        r = a[..., 1] / n
        out[q] = (r[1, 1] - r[1, 0]) - (r[0, 1] - r[0, 0])
    return out


def counts16(q, b, x, y):
    ok = b < 2
    c = np.zeros(16); np.add.at(c, q[ok] * 8 + b[ok] * 4 + x[ok] * 2 + y[ok], 1)
    return c


def summarize(tag, method, obs, sims, extra):
    out = []
    for q in ("all", "Q1-3"):
        x = np.array(sims[q], float); x = x[np.isfinite(x)]
        mu = x.mean()
        out.append(dict(stat=tag, method=method, quarters=q, obs=obs[q], null_mean=mu, null_sd=x.std(ddof=1),
                        excess=obs[q] - mu, p_centred=float(np.mean(np.abs(x - mu) >= abs(obs[q] - mu))),
                        p_abs=float(np.mean(np.abs(x) >= abs(obs[q]))), p_upper=float(np.mean(x >= obs[q])),
                        null_q025=np.quantile(x, 0.025), null_q975=np.quantile(x, 0.975), valid=len(x), **extra))
    return out


def perm_a2(name, clock):
    """audit/a2 method: permute band paths among the category's QB-games (pair-count matrix, as y2 perm_bandpath)."""
    rng = np.random.default_rng(SEED)
    rows_c = np.flatnonzero(STATS[name]["rows"] & (np.isfinite(GSR) if clock == "gsr" else np.isfinite(T)))
    keyarr = pd.MultiIndex.from_arrays([R.game_id.values[rows_c], R.passer_player_id.values[rows_c]])
    ki, keys = keyarr.factorize()
    K = len(keys)
    team = {}
    for j, r in zip(ki, rows_c):
        team.setdefault(j, R.posteam.values[r])
    P = PATH_GSR if clock == "gsr" else PATH_T
    tt = GSR if clock == "gsr" else T
    grp = pd.Series(rows_c).groupby(ki).apply(np.array).to_dict()
    C = np.zeros((K, K, 16))
    for i in range(K):
        path = P[(keys[i][0], team[i])]
        for j in range(K):
            rr = grp[j]
            b = nearest_band(path, tt[rr])
            C[i, j] = counts16(Q13[rr].astype(np.int64), b, V[rr], Y[rr])
    self_ = did16(C[np.arange(K), np.arange(K)].sum(0))
    real = did16(counts16(Q13[rows_c].astype(np.int64), BC[rows_c], V[rows_c], Y[rows_c]))
    sims = {"all": [], "Q1-3": []}
    ar = np.arange(K)
    for _ in range(B):
        perm = rng.permutation(K)
        s = did16(C[perm, ar].sum(0))
        for q in sims:
            sims[q].append(s[q])
    np.save(os.path.join(OUT, f"q2_null_{name}_a2_{clock}.npy"), np.array([sims["all"], sims["Q1-3"]]))
    return summarize(name, f"a2 ({clock})", real, sims, dict(self_all=self_["all"], self_q13=self_["Q1-3"], n_games=K, pool=K))


def perm_group(name):
    """explore_timing adaptation: HEAD QB-games get donor paths (pool = analysed g1 ∪ g0 QB-games), aligned on elapsed t;
    group-0 rows keep real bands. Statistic: DiD (2-HEAD, 3b) or DDD (3a)."""
    rng = np.random.default_rng(SEED)
    st = STATS[name]; ddd = st["h"] is not None
    idx_an = sel(name)                                     # analysed rows (all quarters, non-MID)
    gk = pd.MultiIndex.from_arrays([R.game_id.values[idx_an], R.passer_player_id.values[idx_an]])
    pool_keys = gk.unique()
    first_row = pd.Series(idx_an).groupby(gk.factorize()[0]).first().values
    pool_paths = [PATH_T[(R.game_id.values[r], R.posteam.values[r])] for r in first_row]
    pool_keys = [(R.game_id.values[r], R.passer_player_id.values[r]) for r in first_row]
    # group 0: real bands, analysed rows
    i0 = idx_an[H[idx_an] == 0]
    x0 = (V if ddd else np.zeros(len(V), np.int64))[i0]
    c0 = counts16(Q13[i0].astype(np.int64), BC[i0], x0, Y[i0])
    # group 1: HEAD QB-games among the pool; all their rows with finite t (incl. MID)
    g1set = set(k for k, r in zip(pool_keys, first_row) if H[r] == 1)
    r1 = np.flatnonzero(F["HEAD"] & np.isfinite(T))
    k1 = list(zip(R.game_id.values[r1], R.passer_player_id.values[r1]))
    m1 = np.array([k in g1set for k in k1]); r1 = r1[m1]
    ki, keys1 = pd.MultiIndex.from_arrays([R.game_id.values[r1], R.passer_player_id.values[r1]]).factorize()
    grp = pd.Series(r1).groupby(ki).apply(np.array).to_dict()
    G1 = len(keys1)
    x1 = V if ddd else np.ones(len(V), np.int64)

    def stat(c1):
        if not ddd:   # x index: group 1 -> x=1, group 0 -> x=0
            return did16(c1 + c0)
        a, b = did16(c1), did16(c0)
        return {q: a[q] - b[q] for q in a}

    def c1_for(paths):
        c = np.zeros(16)
        for j in range(G1):
            rr = grp[j]
            c += counts16(Q13[rr].astype(np.int64), nearest_band(paths[j], T[rr]), x1[rr], Y[rr])
        return c

    c1_real = np.zeros(16)
    for j in range(G1):
        rr = grp[j]; c1_real += counts16(Q13[rr].astype(np.int64), BC[rr], x1[rr], Y[rr])
    real = stat(c1_real)
    own = [PATH_T[(keys1[j][0], R.posteam.values[grp[j][0]])] for j in range(G1)]
    self_ = stat(c1_for(own))
    sims = {"all": [], "Q1-3": []}
    for _ in range(B):
        dsel = rng.choice(len(pool_paths), G1, replace=False)
        s = stat(c1_for([pool_paths[z] for z in dsel]))
        for q in sims:
            sims[q].append(s[q])
    np.save(os.path.join(OUT, f"q2_null_{name}_group.npy"), np.array([sims["all"], sims["Q1-3"]]))
    return summarize(name, "group (elapsed t)", real, sims, dict(self_all=self_["all"], self_q13=self_["Q1-3"], n_games=G1,
                                                                  pool=len(pool_paths)))


PERM = []
for name in ("S4", "1-ANH"):
    for clock in ("gsr", "t"):
        tp = time.time()
        PERM += perm_a2(name, clock)
        print(f"perm {name} a2/{clock} done ({time.time() - tp:.0f}s)", flush=True)
for name in ("2-HEAD", "3b", "3a"):
    tp = time.time()
    PERM += perm_group(name)
    print(f"perm {name} group done ({time.time() - tp:.0f}s)", flush=True)
PERM = pd.DataFrame(PERM)
PERM.to_csv(os.path.join(OUT, "q2_permutation.csv"), index=False)
print("[2] time-aligned permutations (B=2000, seed 20261102, fresh RNG per statistic/method):")
print(PERM.round(4).to_string(index=False))

# ---------------- 4: descriptives ----------------
bins5, nb5 = bins_of("5min")
GROUPS = {"HEAD (diagnosed)": F["HEAD"], "undiagnosed starters": F["START_UNDIAG"], "UNINJ": F["UNINJ"], "ANH": F["ANH"]}
DESC = []
for gname, gm in GROUPS.items():
    for rowset, rm in (("CLOSE+DEC", BC < 2), ("all rows", BC >= 0)):
        m = gm & rm & (bins5 >= 0)
        for kb in range(nb5):
            mm = m & (bins5 == kb)
            DESC.append(dict(group=gname, rows=rowset, bin=kb, n=int(mm.sum()), removal_rate=Y[mm].mean() if mm.any() else np.nan,
                             n_dec=int((mm & (BC == 1)).sum()), n_close=int((mm & (BC == 0)).sum()),
                             n_violent=int((mm & (V == 1)).sum())))
DESC = pd.DataFrame(DESC)
DESC.to_csv(os.path.join(OUT, "q4_rate_by_bin.csv"), index=False)
print("\n[4] removal rate per dropback by 5-min bin (CLOSE+DEC rows; bin 12 = OT):")
print(DESC[DESC.rows == "CLOSE+DEC"].pivot(index="bin", columns="group", values="removal_rate").round(4).to_string())
print(DESC[DESC.rows == "CLOSE+DEC"].pivot(index="bin", columns="group", values="n").to_string())
SL = []
for gname, gm in GROUPS.items():
    for rowset, rm in (("CLOSE+DEC", BC < 2), ("all rows", BC >= 0)):
        m = gm & rm & np.isfinite(T)
        sl = np.polyfit(T[m] / 60, Y[m], 1)[0]
        SL.append(dict(group=gname, rows=rowset, slope_per_10min=10 * sl, n=int(m.sum()), mean_rate=Y[m].mean()))
SL = pd.DataFrame(SL)
print(SL.round(4).to_string(index=False))
TB = []
for gname, gm in GROUPS.items():
    for xname, xm in (("all", np.ones(len(R), bool)), ("violent", V == 1), ("quiet", V == 0)):
        for bname, bm in (("CLOSE", BC == 0), ("DECIDED", BC == 1), ("CLOSE+DEC", BC < 2)):
            m = gm & xm & bm & np.isfinite(T)
            TB.append(dict(group=gname, dropbacks=xname, band=bname, n=int(m.sum()), mean_minute=np.mean(T[m]) / 60 if m.any() else np.nan,
                           share_q4ot=np.mean(T[m] > 2700) if m.any() else np.nan, removal_rate=Y[m].mean() if m.any() else np.nan))
        m = gm & xm & (BC < 2)
        TB.append(dict(group=gname, dropbacks=xname, band="DEC share", n=int(m.sum()), mean_minute=np.nan, share_q4ot=np.nan,
                       removal_rate=(BC[m] == 1).mean() if m.any() else np.nan))
TB = pd.DataFrame(TB)
TB.to_csv(os.path.join(OUT, "q4_timing_balance.csv"), index=False)
print("\n[4] timing balance (mean game minute, Q4/OT share; 'DEC share' row: removal_rate column = DECIDED share of CLOSE+DEC):")
print(TB.round(4).to_string(index=False))
# violent share by bin in HEAD games
vb = []
for gname in ("HEAD (diagnosed)", "ANH"):
    gm = GROUPS[gname] & (BC < 2) & (bins5 >= 0)
    for kb in range(nb5):
        mm = gm & (bins5 == kb)
        vb.append(dict(group=gname, bin=kb, n=int(mm.sum()), violent_share=V[mm].mean() if mm.any() else np.nan,
                       n_violent_close=int((mm & (V == 1) & (BC == 0)).sum()), n_violent_dec=int((mm & (V == 1) & (BC == 1)).sum()),
                       miss_violent=Y[mm & (V == 1)].mean() if (mm & (V == 1)).any() else np.nan,
                       miss_quiet=Y[mm & (V == 0)].mean() if (mm & (V == 0)).any() else np.nan))
vb = pd.DataFrame(vb)
vb.to_csv(os.path.join(OUT, "q4_violent_by_bin.csv"), index=False)
print(vb.round(4).to_string(index=False))

# ---------------- verdicts ----------------
unadj = REPRO.set_index(["stat", "quarters"])
order = {"Explained by timing": 0, "Partly timing": 1, "Survives timing": 2}
VER = []
for name in STATS:
    for q in ("all", "Q1-3"):
        u = unadj.loc[(name, q), "est"]
        r = RES[(RES.stat == name) & (RES.scheme == "5min") & (RES.quarters == q)].iloc[0]
        pr = PERM[(PERM.stat == name) & (PERM.quarters == q) & (PERM.method.isin(["a2 (gsr)", "group (elapsed t)"]))].iloc[0]
        vs = {}
        for kind in ("strat", "reg"):
            a, p = r[f"{kind}_est"], r[f"{kind}_p_game"]
            if a <= 0.25 * u or pr.null_mean >= pr.obs:
                v = "Explained by timing"
            elif a >= 0.5 * u and p < 0.05 and pr.p_centred < 0.05:
                v = "Survives timing"
            else:
                v = "Partly timing"
            vs[kind] = v
        VER.append(dict(stat=name, quarters=q, unadj=u, strat=r.strat_est, strat_ratio=r.strat_est / u, strat_p=r.strat_p_game,
                        reg=r.reg_est, reg_ratio=r.reg_est / u, reg_p=r.reg_p_game, perm_obs=pr.obs, perm_null_mean=pr.null_mean,
                        perm_p=pr.p_centred, v_strat=vs["strat"], v_reg=vs["reg"],
                        verdict=min(vs.values(), key=lambda z: order[z])))
VER = pd.DataFrame(VER)
VER.to_csv(os.path.join(OUT, "q5_verdicts.csv"), index=False)
print("\n[5] verdicts:")
print(VER.round(4).to_string(index=False))
print(f"\ndone ({time.time() - t0:.0f}s)")
