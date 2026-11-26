#!/usr/bin/env python3
"""t1_timing.py — EXPLORATORY clock-alignment check of v2 POOLED A5 / A6b (plan: explore_timing/PLAN.md).

Reads (never writes) allpos_extension/sealed_v2/cache/analysis_POOLED_V2 and allpos_extension/tables/team_plays.parquet
(2016-2023). Writes only to explore_timing/out/. Step 0 (reproduction of the official POOLED A5/A6b) must pass first.
Run: /opt/homebrew/bin/python3 -I explore_timing/t1_timing.py"""
import sys, os, time, json
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from tcommon import *

ROOT = os.path.dirname(HERE)
ADIR = os.path.join(ROOT, "allpos_extension", "sealed_v2", "cache", "analysis_POOLED_V2")
TAB = os.path.join(ROOT, "allpos_extension", "tables")
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
SEASONS = list(range(2016, 2024))
assert max(SEASONS) <= 2023
SEED, B = 20261102, 2000
G4 = ["SKILL", "OL", "FRONT", "DB"]
t0 = time.time()


class Tee:
    def __init__(self, p): self.f = open(p, "w"); self.o = sys.stdout
    def write(self, s): self.o.write(s); self.f.write(s)
    def flush(self): self.o.flush(); self.f.flush()


sys.stdout = Tee(os.path.join(OUT, "t1_log.txt"))

# ---------------- load ----------------
pg = pd.read_parquet(os.path.join(ADIR, "pg_dev.parquet"))
assert (pg.pgid.values == np.arange(len(pg))).all()
assert pg.season.min() >= 2016 and pg.season.max() <= 2023
fr = pd.concat([pd.read_parquet(os.path.join(ADIR, f"frame_{y}.parquet"),
                                columns=["pgid", "game_id", "play_id", "game_seconds_remaining", "bcode", "q13", "miss"])
                for y in SEASONS], ignore_index=True)
tp = pd.read_parquet(os.path.join(TAB, "team_plays.parquet"), columns=["game_id", "play_id", "season", "qtr", "game_seconds_remaining"],
                     filters=[("season", ">=", 2016), ("season", "<=", 2023)])
assert tp.season.min() >= 2016 and tp.season.max() <= 2023
tp["game_id"] = tp.game_id.astype(str)
tq = tp[["game_id", "play_id", "qtr"]].dropna().drop_duplicates()
assert not tq.duplicated(["game_id", "play_id"]).any(), "qtr not unique per play"
otmax = tp[tp.qtr == 5].groupby("game_id").game_seconds_remaining.max()
otL = np.where(otmax <= 600, 600.0, 900.0)
otL = dict(zip(otmax.index, otL))
print(f"OT games {len(otL)}: L=600 {sum(v == 600 for v in otL.values())}, L=900 {sum(v == 900 for v in otL.values())}")

fr["game_id"] = fr.game_id.astype(str)
n_before = len(fr)
fr = fr.merge(tq, on=["game_id", "play_id"], how="left")
assert len(fr) == n_before


def elapsed(gid, gsr, qtr):
    gsr = np.asarray(gsr, float); qtr = np.asarray(qtr, float)
    L = np.array([otL.get(g, 900.0) for g in gid]) if (qtr == 5).any() else 900.0
    return np.where(qtr <= 4, 3600 - gsr, np.where(qtr == 5, 3600 + (L - gsr), np.nan))


ot = fr.qtr.values == 5
fr["t"] = np.nan
fr.loc[~ot, "t"] = 3600 - fr.game_seconds_remaining.values[~ot].astype(float)
fr.loc[~ot & fr.qtr.isna().values, "t"] = np.nan
if ot.any():
    fr.loc[ot, "t"] = elapsed(fr.game_id.values[ot], fr.game_seconds_remaining.values[ot], fr.qtr.values[ot])
chk = fr.qtr.notna()
assert ((fr.q13.values[chk] == 1) == (fr.qtr.values[chk] <= 3)).all(), "q13 != (qtr<=3)"
print(f"frame rows {len(fr):,}; missing qtr {int(fr.qtr.isna().sum())}; missing gsr {int(fr.game_seconds_remaining.isna().sum())}; "
      f"OT rows {int(ot.sum()):,} ({time.time() - t0:.0f}s)")

P = fr.pgid.values
B_ = fr.bcode.values.astype(np.int64)
Q_ = fr.q13.values.astype(np.int64)
Y_ = fr.miss.values.astype(np.int64)
T_ = fr.t.values.astype(float)
QTR = fr.qtr.values
elig = (pg.in_part & pg.part_side.isin(["O", "D"]) & ~pg.dq & pg.grp.isin(G4)).values
regular = (pg.part_started & (pg.prev4_n >= 2) & (pg.share4 >= 0.80)).values
base = elig & regular
D = base & pg.conc.values.astype(bool)
U = base & pg.uninj.values.astype(bool)
NH = base & pg.nonhead_any.values.astype(bool)
cl_game = pd.factorize(pg.game_id)[0]
cl_player = pd.factorize(pg.gsis_id)[0]
STATS = {"A5": (D, U), "A6b": (D, NH)}


def rows(m1, m0, q13=False):
    m = (m1 | m0)[P] & (Y_ >= 0) & (B_ < 2)
    if q13:
        m &= Q_ == 1
    return np.flatnonzero(m)


# ---------------- Step 0: reproduction ----------------
ref = pd.read_csv(os.path.join(ADIR, "out", "a4_stats.csv"))
REPRO = []
ok_all = True
for nm, (m1, m0) in STATS.items():
    for q13 in (False, True):
        idx = rows(m1, m0, q13)
        h = m1[P[idx]].astype(np.int64)
        r = did_cells(B_[idx], h, Y_[idx])
        bg, sg, _ = cr1_cells(B_[idx] * 2 + h, Y_[idx], cl_game[P[idx]], D2)
        bp, sp, _ = cr1_cells(B_[idx] * 2 + h, Y_[idx], cl_player[P[idx]], D2)
        rr = ref[(ref.stat == nm) & (ref.variant == "primary") & (ref.group == "POOLED+OL") & (ref.quarters == ("Q1-3" if q13 else "all"))].iloc[0]
        pg_ = pval(bg[3] / sg[3]); pp_ = pval(bp[3] / sp[3])
        ok = abs(r["did"] - rr.est) < 1e-10 and abs(bg[3] - rr.est) < 1e-10 and abs(pg_ - rr.p_cl_game) < 1e-10 and abs(pp_ - rr.p_cl_player) < 1e-10 \
             and abs(sg[3] - rr.se_cl_game) < 1e-10
        ok_all &= ok
        REPRO.append(dict(stat=nm, quarters="Q1-3" if q13 else "all", est=r["did"], ref_est=rr.est, se_game=sg[3], ref_se_game=rr.se_cl_game,
                          p_game=pg_, ref_p_game=rr.p_cl_game, p_player=pp_, ref_p_player=rr.p_cl_player,
                          n_pg1=len(np.unique(P[idx][h == 1])), ref_n1=rr.n_pg_1, n_pg0=len(np.unique(P[idx][h == 0])), ref_n0=rr.n_pg_0, match=ok))
REPRO = pd.DataFrame(REPRO)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
print("\n[Step 0] reproduction of official POOLED A5 / A6b (POOLED+OL):")
print(REPRO.to_string(index=False))
REPRO.to_csv(os.path.join(OUT, "t0_reproduction.csv"), index=False)
assert ok_all, "REPRODUCTION FAILED — stop"
print("REPRODUCTION: PASS (estimates, SEs and p-values within 1e-10)\n")


# ---------------- binning ----------------
def bin_of(scheme):
    """bin id per frame row (int, -1 = missing clock). OT is the last bin."""
    gsr = fr.game_seconds_remaining.values.astype(float)
    if scheme == "quarter":
        b = np.where(np.isfinite(QTR), QTR - 1, -1)
        return b.astype(np.int64), 5
    w = {"5min": 300, "2min": 120, "10min": 600}[scheme]
    nreg = 3600 // w
    b = np.minimum(np.floor((3600 - gsr) / w), nreg - 1)
    b = np.where(QTR == 5, nreg, b)
    b = np.where(np.isfinite(QTR) & np.isfinite(gsr), b, -1)
    return b.astype(np.int64), nreg + 1


def clock_adjusted(m1, m0, scheme, q13=False, detail=False):
    idx = rows(m1, m0, q13)
    bins, nb = bin_of(scheme)
    n_all = len(idx)
    idx = idx[bins[idx] >= 0]
    n_nan = n_all - len(idx)
    h = m1[P[idx]].astype(np.int64); b = B_[idx]; y = Y_[idx]; k = bins[idx]
    cell = k * 4 + b * 2 + h
    n = np.bincount(cell, minlength=nb * 4).reshape(nb, 4)
    s = np.bincount(cell, weights=y, minlength=nb * 4).reshape(nb, 4)
    present = (n > 0).any(1)
    keep = (n > 0).all(1)
    dropped = [int(x) for x in np.flatnonzero(present & ~keep)]
    kb = np.flatnonzero(keep); K = len(kb)
    remap = -np.ones(nb, np.int64); remap[kb] = np.arange(K)
    sel = keep[k]
    idx, h, b, y, k2 = idx[sel], h[sel], b[sel], y[sel], remap[k[sel]]
    cell = k2 * 4 + b * 2 + h                        # order within bin: (CLOSE,g0),(CLOSE,g1),(DEC,g0),(DEC,g1)
    nk = n[kb]; rk = s[kb] / nk
    did_k = (rk[:, 3] - rk[:, 2]) - (rk[:, 1] - rk[:, 0])
    w_k = nk[:, 1] + nk[:, 3]
    est = float((w_k * did_k).sum() / w_k.sum())
    H_k = 1.0 / (1.0 / nk).sum(1)                     # implicit regression weight (see PLAN)
    # weighted-stratified: contrast on fully saturated cell means
    I = np.eye(K * 4)
    c = np.zeros(K * 4)
    for j in range(K):
        c[j * 4: j * 4 + 4] = (w_k[j] / w_k.sum()) * np.array([1, -1, -1, 1])
    out = dict(scheme=scheme, quarters="Q1-3" if q13 else "all", n_rows=len(idx), n_rows_noclock=n_nan, bins_kept=K,
               bins_dropped=str(dropped), n_pg1=len(np.unique(P[idx][h == 1])), n_pg0=len(np.unique(P[idx][h == 0])), strat_est=est)
    for cname, cl in (("game", cl_game), ("player", cl_player)):
        mu, V, G = cr1_cells_V(cell, y, cl[P[idx]], I)
        assert abs(c @ mu - est) < 1e-12
        se = float(np.sqrt(c @ V @ c))
        out[f"strat_se_{cname}"] = se; out[f"strat_p_{cname}"] = pval(est / se)
    # regression: miss ~ g + d + g:d + C(bin) + C(bin):g + C(bin):d
    Dm = []
    for j in range(K):
        for bb in (0, 1):
            for hh in (0, 1):
                e = np.zeros(K - 1)
                if j > 0:
                    e[j - 1] = 1
                Dm.append(np.r_[1, hh, bb, hh * bb, e, e * hh, e * bb])
    Dm = np.array(Dm, float)
    for cname, cl in (("game", cl_game), ("player", cl_player)):
        beta, se, G = cr1_cells(cell, y, cl[P[idx]], Dm)
        out[f"reg_est"] = float(beta[3]); out[f"reg_se_{cname}"] = float(se[3]); out[f"reg_p_{cname}"] = pval(beta[3] / se[3])
        out[f"G_{cname}"] = G
    hw = float((H_k * did_k).sum() / H_k.sum())
    assert abs(hw - out["reg_est"]) < 1e-9, ("regression != precision-weighted bin DiD", hw, out["reg_est"])
    # unadjusted on the same rows
    r = did_cells(b, h, y)
    bu, su, _ = cr1_cells(b * 2 + h, y, cl_game[P[idx]], D2)
    out.update(unadj_same_rows=r["did"], unadj_se_game=float(su[3]), unadj_p_game=pval(bu[3] / su[3]))
    if detail:
        det = pd.DataFrame(dict(bin=kb, n_close_g0=nk[:, 0], n_close_g1=nk[:, 1], n_dec_g0=nk[:, 2], n_dec_g1=nk[:, 3],
                                r_close_g0=rk[:, 0], r_close_g1=rk[:, 1], r_dec_g0=rk[:, 2], r_dec_g1=rk[:, 3], did=did_k,
                                w_strat=w_k / w_k.sum(), w_reg=H_k / H_k.sum()))
        return out, det, (idx, cell, y, Dm)
    return out


# ---------------- 1 + 3: clock-adjusted estimates ----------------
RES, DET = [], {}
for nm, (m1, m0) in STATS.items():
    for scheme in ("5min", "2min", "10min", "quarter"):
        for q13 in (False, True):
            o, det, keep = clock_adjusted(m1, m0, scheme, q13, detail=True)
            o["stat"] = nm
            RES.append(o)
            det.insert(0, "stat", nm); det.insert(1, "scheme", scheme); det.insert(2, "quarters", o["quarters"])
            DET[(nm, scheme, o["quarters"])] = det
            if nm == "A5" and scheme == "5min" and not q13:
                KEEP_CHECK = keep
RES = pd.DataFrame(RES)
cols = ["stat", "scheme", "quarters", "unadj_same_rows", "strat_est", "strat_se_game", "strat_p_game", "strat_p_player",
        "reg_est", "reg_se_game", "reg_p_game", "reg_p_player", "bins_kept", "bins_dropped", "n_rows", "n_rows_noclock", "n_pg1", "n_pg0"]
RES = RES[cols + [c for c in RES.columns if c not in cols]]
RES.to_csv(os.path.join(OUT, "t1_clock_adjusted.csv"), index=False)
pd.concat(DET.values(), ignore_index=True).to_csv(os.path.join(OUT, "t1_bin_detail.csv"), index=False)
print("[1/3] clock-adjusted estimates:")
print(RES[cols].round(5).to_string(index=False))
print(f"({time.time() - t0:.0f}s)")

# row-level check of the cell regression on a subsample of games
idx, cell, y, Dm = KEEP_CHECK
gsub = pd.unique(cl_game[P[idx]])
rs = np.random.default_rng(1)
pick = set(rs.choice(gsub, size=len(gsub) // 6, replace=False).tolist())
m = np.array([g in pick for g in cl_game[P[idx]]])
X = Dm[cell[m]]
b_row, se_row, _ = cluster_ols(y[m], X, cl_game[P[idx]][m])
b_cel, se_cel, _ = cr1_cells(cell[m], y[m], cl_game[P[idx]][m], Dm)
diff = max(np.abs(b_row - b_cel).max(), np.abs(se_row - se_cel).max())
print(f"row-level cluster_ols vs cell CR1 (A5 5-min regression, {m.sum():,} rows / {len(pick)} games): max abs diff {diff:.2e}")
assert diff < 1e-9

# ---------------- 2: time-aligned permutation ----------------
paths = {}
for y_ in SEASONS:
    pa = pd.read_parquet(os.path.join(ADIR, f"paths_{y_}.parquet"))
    pa["game_id"] = pa.game_id.astype(str)
    pa = pa.merge(tq, on=["game_id", "play_id"], how="left")
    pa["t"] = elapsed(pa.game_id.values, pa.game_seconds_remaining.values, pa.qtr.values)
    pa = pa[np.isfinite(pa.t.values)].sort_values("t", kind="stable")
    for kk, v in pa.groupby(["game_id", "team", "unit"], sort=False):
        paths[kk] = (v.t.values.astype(float), v.bcode.values.astype(np.int64))
print(f"band paths loaded: {len(paths):,} ({time.time() - t0:.0f}s)")


def perm_timealigned(m1, m0, tag):
    rng = np.random.default_rng(SEED)
    idx_all = rows(m1, m0)                                      # analysed rows (for the donor pool / reference)
    pool = np.unique(P[idx_all])
    pk = [(pg.game_id.iat[k], str(pg.team.iat[k]), pg.part_side.iat[k]) for k in pool]
    assert all(x in paths for x in pk), "missing band path"
    pool_path = [paths[x] for x in pk]
    # group 0: real bands, rows as analysed
    i0 = idx_all[~m1[P[idx_all]]]
    c0 = np.zeros(8)                                             # [q13][b][miss]
    np.add.at(c0, Q_[i0] * 4 + B_[i0] * 2 + Y_[i0], 1)
    # group 1: all rows with miss defined and finite clock (incl. MID)
    r1 = np.flatnonzero(m1[P] & (Y_ >= 0) & np.isfinite(T_))
    g1 = np.unique(P[r1])
    g1 = g1[np.isin(g1, pool)]                                   # the analysed group-1 player-games
    r1 = r1[np.isin(P[r1], g1)]
    by = pd.Series(r1).groupby(P[r1]).apply(np.array).to_dict()
    Tg = [T_[by[k]] for k in g1]; Yg = [Y_[by[k]] for k in g1]; Qg = [Q_[by[k]] for k in g1]

    def stat(c1):
        out = {}
        for q, sl in (("all", None), ("Q1-3", 1)):
            a = c1.reshape(2, 2, 2); z = c0.reshape(2, 2, 2)
            a = a.sum(0) if sl is None else a[1]; z = z.sum(0) if sl is None else z[1]
            n1, n0 = a.sum(1), z.sum(1)
            if (n1 == 0).any() or (n0 == 0).any():
                out[q] = np.nan; continue
            r1_, r0_ = a[:, 1] / n1, z[:, 1] / n0
            out[q] = (r1_[1] - r0_[1]) - (r1_[0] - r0_[0])
        return out

    def counts_for(paths_list):
        c1 = np.zeros(8)
        for j in range(len(g1)):
            ts, bc = paths_list[j]
            t = Tg[j]
            jj = np.clip(np.searchsorted(ts, t), 0, len(ts) - 1)
            jm = np.clip(jj - 1, 0, len(ts) - 1)
            jj = np.where(np.abs(ts[jm] - t) < np.abs(ts[jj] - t), jm, jj)
            bb = bc[jj]; ok = bb < 2
            np.add.at(c1, Qg[j][ok] * 4 + bb[ok] * 2 + Yg[j][ok], 1)
        return c1

    # observed: real bands on the same group-1 rows
    c1o = np.zeros(8)
    for k in g1:
        rr = by[k]; ok = B_[rr] < 2
        np.add.at(c1o, Q_[rr][ok] * 4 + B_[rr][ok] * 2 + Y_[rr][ok], 1)
    obs = stat(c1o)
    # self-alignment check: each group-1 player-game aligned to its own path reproduces its real bands
    own = [paths[(pg.game_id.iat[k], str(pg.team.iat[k]), pg.part_side.iat[k])] for k in g1]
    c_self = counts_for(own)
    sims = {"all": [], "Q1-3": []}
    for _ in range(B):
        d = rng.choice(len(pool), len(g1), replace=False)
        s = stat(counts_for([pool_path[x] for x in d]))
        for q in sims:
            sims[q].append(s[q])
    out = []
    for q in ("all", "Q1-3"):
        x = np.array(sims[q]); x = x[np.isfinite(x)]
        mu = x.mean()
        out.append(dict(stat=tag, quarters=q, obs=obs[q], self_aligned=stat(c_self)[q], null_mean=mu, null_sd=x.std(ddof=1),
                        excess=obs[q] - mu, p_centred=float(np.mean(np.abs(x - mu) >= abs(obs[q] - mu))),
                        p_abs=float(np.mean(np.abs(x) >= abs(obs[q]))), p_upper=float(np.mean(x >= obs[q])),
                        null_q025=np.quantile(x, 0.025), null_q975=np.quantile(x, 0.975), valid=len(x),
                        n_pg1=len(g1), pool=len(pool), g1_rows_used=int(sum(len(v) for v in Tg))))
    np.save(os.path.join(OUT, f"t2_perm_null_{tag}.npy"), np.array([sims["all"], sims["Q1-3"]]))
    return out


PERM = []
for nm, (m1, m0) in STATS.items():
    tp0 = time.time()
    PERM += perm_timealigned(m1, m0, nm)
    print(f"perm {nm} done ({time.time() - tp0:.0f}s)", flush=True)
PERM = pd.DataFrame(PERM)
PERM.to_csv(os.path.join(OUT, "t2_permutation.csv"), index=False)
print("[2] time-aligned permutation (B=2000, seed 20261102, fresh RNG per statistic):")
print(PERM.round(5).to_string(index=False))

# ---------------- 4: descriptive timing balance ----------------
DESC = []
for nm, (m1, m0) in STATS.items():
    idx = rows(m1, m0)
    bins, nb = bin_of("5min")
    idx = idx[bins[idx] >= 0]
    h = m1[P[idx]]
    for g, gm in (("g1", h), ("g0", ~h)):
        ii = idx[gm]
        tot = len(ii)
        for kb in range(nb):
            jj = ii[bins[ii] == kb]
            nc, nd = int((B_[jj] == 0).sum()), int((B_[jj] == 1).sum())
            DESC.append(dict(stat=nm, group=g, bin=kb, n_close=nc, n_dec=nd, share_of_group_rows=(nc + nd) / tot,
                             share_of_group_dec=nd / max(1, int((B_[ii] == 1).sum())),
                             dec_share_in_bin=nd / (nc + nd) if nc + nd else np.nan,
                             miss_rate=Y_[jj].mean() if len(jj) else np.nan))
    # mean elapsed time of CLOSE / DEC rows by group
    for g, gm in (("g1", h), ("g0", ~h)):
        ii = idx[gm]
        for bb, lab in ((0, "CLOSE"), (1, "DEC")):
            print(f"{nm} {g} {lab}: rows {int((B_[ii] == bb).sum()):,}, mean elapsed {np.nanmean(T_[ii][B_[ii] == bb]) / 60:.1f} min, "
                  f"share Q4/OT {np.mean(T_[ii][B_[ii] == bb] > 2700):.3f}")
DESC = pd.DataFrame(DESC)
DESC.to_csv(os.path.join(OUT, "t4_timing_balance.csv"), index=False)
print("[4] timing balance (5-min bins; bin 12 = OT):")
print(DESC.round(4).to_string(index=False))

# group-0 miss rate slope vs group-1 (pooled bands): logistic-free linear trend in elapsed minutes, rows as analysed
for nm, (m1, m0) in STATS.items():
    idx = rows(m1, m0); idx = idx[np.isfinite(T_[idx])]
    h = m1[P[idx]]
    for g, gm in (("g1", h), ("g0", ~h)):
        t = T_[idx][gm] / 60; y = Y_[idx][gm]
        sl = np.polyfit(t, y, 1)[0]
        print(f"{nm} {g}: linear slope of removal rate per 10 game-minutes {10 * sl:+.4f} (rows {len(t):,})")
print(f"\ndone ({time.time() - t0:.0f}s)")
