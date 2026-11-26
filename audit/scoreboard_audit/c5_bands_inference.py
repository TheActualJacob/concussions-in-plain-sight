#!/usr/bin/env python3
"""C5: game-state bands, attribution windows, and inference checks for S4 (DEV 2009-2023 only).
Independent implementations of: wp semantics, local cut-off sensitivity, attribution-window variants, a
linear-clock LPM with CR1 SEs, and the time-aligned band-path permutation (written from scratch, B=2000).
Usage: SB_CACHE=<scratch parquet> /usr/local/bin/python3 audit/scoreboard_audit/c5_bands_inference.py > out/c5_bands_inference.txt"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sb_common import *

p = pbp_cached()
inj = load_inj()
ep = episodes(inj, conc_mask(inj))
keys = strict_keys(ep)
d = add_removal(dropbacks(p))
d["band"] = band(d["wp"])
d["diag"] = [int(k in keys) for k in zip(d.passer_player_id, d.season, d.week)]
D = d[d.diag == 1].copy()
print("=== C5: bands, attribution, inference (DEV) ===")
print("baseline S4:", fmt(did(D, cluster="game_id")))

# ------------------------------------------------------------ 1. wp semantics
print("\n-- 1. which wp --")
home = d.posteam == d.home_team
dev_home = (d.loc[home, "wp"] - d.loc[home, "home_wp"]).abs().max()
dev_away = (d.loc[~home, "wp"] - d.loc[~home, "away_wp"]).abs().max()
print(f"  max |wp - home_wp| when posteam is home: {dev_home:.2e}; max |wp - away_wp| when away: {dev_away:.2e}")
print("  -> wp is the possession team's pre-snap win probability (nflverse definition: at the start of the play).")
print(f"  NaN wp: all dropbacks {int(d.wp.isna().sum())}, diagnosed {int(D.wp.isna().sum())} (NaN falls in MID by construction)")
Dn = D[(D.band != "MID") & (D.miss >= 0)]
print(f"  diagnosed analysed rows in OT: {int((Dn.qtr == 5).sum())} (bands: {Dn[Dn.qtr == 5].band.value_counts().to_dict()})")
print(f"  MID rows dropped from diagnosed games: {int(((D.band == 'MID') & (D.miss >= 0)).sum())} "
      f"(removals {int(D[(D.band == 'MID') & (D.miss >= 0)].miss.sum())})")

# ------------------------------------------------------------ 2. local cut-off sensitivity
print("\n-- 2. local cut-off grid: S4 (pp) and game-clustered p; CLOSE |wp-.5|<=c, DECIDED |wp-.5|>e --")
grid = []
for c in (0.18, 0.19, 0.20, 0.21, 0.22):
    row = []
    for e in (0.33, 0.34, 0.35, 0.36, 0.37):
        x = D.assign(band=band(D.wp, c, e))
        r = did(x, cluster="game_id")
        grid.append(dict(close=c, decided=e, did=r["did"], p_cl=r["p_cl"], n_DV=r["n"]["DECIDED-V"], k_DV=r["k"]["DECIDED-V"]))
        row.append(f"{100*r['did']:+5.1f} ({r['p_cl']:.2f}) {r['k']['DECIDED-V']}/{r['n']['DECIDED-V']}")
    print(f"  c={c:.2f}: " + " | ".join(f"e={e:.2f}: {s}" for e, s in zip((0.33, 0.34, 0.35, 0.36, 0.37), row)))
G = pd.DataFrame(grid)
G.to_csv(os.path.join(OUT, "c5_cutoff_grid.csv"), index=False)
print(f"  grid of 25: median {100*G.did.median():+.1f} pp, range [{100*G.did.min():+.1f}, {100*G.did.max():+.1f}], "
      f"p_cl<0.05 in {int((G.p_cl < 0.05).sum())}/25")

# ------------------------------------------------------------ 3. attribution windows
print("\n-- 3. attribution-window variants (QB episodes as prereg) --")
q = ep[ep.is_qb]
qbg = set(zip(d.passer_player_id, d.season, d.week))
teamweeks = set(zip(p.home_team, p.season, p.week)) | set(zip(p.away_team, p.season, p.week))
qb_team = d.drop_duplicates(["passer_player_id", "season", "week"]).set_index(["passer_player_id", "season", "week"]).posteam
kW = set(zip(q.gsis_id, q.season, q.start_week))
kW1 = set(zip(q.gsis_id, q.season, q.start_week - 1))
kbye = set()
for r in q.itertuples():
    k1, k2 = (r.gsis_id, r.season, r.start_week - 1), (r.gsis_id, r.season, r.start_week - 2)
    if k1 not in qbg and k2 in qbg and (qb_team[k2], r.season, r.start_week - 1) not in teamweeks:
        kbye.add(k2)
for lab, ks in [("strict W-1 (prereg)", kW1), ("W only", kW), ("W or W-1 (pre-freeze 'diagnosed')", kW | kW1),
                ("W-1, or W-2 across a team bye (= a8)", kW1 | kbye)]:
    x = d[[k in ks for k in zip(d.passer_player_id, d.season, d.week)]]
    nq = x[["game_id", "passer_player_id"]].drop_duplicates().shape[0]
    print(f"  [{lab}] QB-games {nq}: {fmt(did(x, cluster='game_id'))}")
print(f"  bye-added QB-games: {sorted(kbye)}")

# ------------------------------------------------------------ 4. timing balance + linear clock LPM (all rows)
print("\n-- 4. timing --")
X = Dn.copy()
X["t"] = np.where(X.qtr <= 4, 3600 - X.game_seconds_remaining, 3600 + (600 - X.game_seconds_remaining))
print(f"  mean game minute violent {X[X.violent == 1].t.mean() / 60:.1f} (n {int((X.violent == 1).sum())}) vs quiet "
      f"{X[X.violent == 0].t.mean() / 60:.1f} (n {int((X.violent == 0).sum())})  [OT elapsed assumes a 10-min OT here]")
for h, sel in (("1st half", X.qtr <= 2), ("2nd half+OT", X.qtr >= 3)):
    print(f"  {h}: {fmt(did(X[sel]))}")


def cr1(y, Xm, cl):
    Xm = np.asarray(Xm, float); y = np.asarray(y, float)
    n, k = Xm.shape
    A = np.linalg.inv(Xm.T @ Xm)
    b = A @ Xm.T @ y
    u = y - Xm @ b
    c = pd.factorize(cl)[0]
    S = np.zeros((c.max() + 1, k))
    for j in range(k):
        S[:, j] = np.bincount(c, weights=Xm[:, j] * u, minlength=c.max() + 1)
    Gn = c.max() + 1
    V = (Gn / (Gn - 1)) * ((n - 1) / (n - k)) * A @ (S.T @ S) @ A
    return b, np.sqrt(np.diag(V))


v = X.violent.values.astype(float); dd = (X.band == "DECIDED").values.astype(float); tt = X.t.values / 600.0
b, se = cr1(X.miss.values, np.column_stack([np.ones(len(X)), v, dd, v * dd]), X.game_id.values)
print(f"  saturated LPM (check = DiD): {100*b[3]:+.1f} pp, CR1 game p {pz(b[3]/se[3]):.3f}")
b, se = cr1(X.miss.values, np.column_stack([np.ones(len(X)), v, dd, v * dd, tt, v * tt, dd * tt]), X.game_id.values)
print(f"  linear clock LPM miss ~ v*d + v*t + d*t (all {len(X)} rows): {100*b[3]:+.1f} pp, CR1 game p {pz(b[3]/se[3]):.3f}")

# ------------------------------------------------------------ 5. independent time-aligned band-path permutation
print("\n-- 5. time-aligned band-path permutation (independent code, B=2000, seed 7) --")
rng = np.random.default_rng(7)
Dall = D[D.miss >= 0]            # incl. MID rows (their band is redrawn too)
qg = list(Dall.groupby(["game_id", "passer_player_id"]).groups.keys())
path = {}
for gid, qb in qg:
    team = Dall[(Dall.game_id == gid) & (Dall.passer_player_id == qb)].posteam.iloc[0]
    s = d[(d.game_id == gid) & (d.posteam == team)]
    o = np.argsort(s.game_seconds_remaining.values, kind="stable")
    path[(gid, qb)] = (s.game_seconds_remaining.values[o].astype(float), s.wp.values[o].astype(float))
rows = {k: Dall[(Dall.game_id == k[0]) & (Dall.passer_player_id == k[1])] for k in qg}
TT = {k: r.game_seconds_remaining.values.astype(float) for k, r in rows.items()}
VV = {k: r.violent.values for k, r in rows.items()}
YY = {k: r.miss.values for k, r in rows.items()}


def nearest(ts, t):
    j = np.searchsorted(ts, t)
    j = np.clip(j, 0, len(ts) - 1)
    jm = np.clip(j - 1, 0, len(ts) - 1)
    return np.where(np.abs(ts[jm] - t) < np.abs(ts[j] - t), jm, j)


def stat(assign):
    bs, vs, ys = [], [], []
    for k in qg:
        ts, wp = path[assign[k]]
        bs.append(band(pd.Series(wp[nearest(ts, TT[k])])))
        vs.append(VV[k]); ys.append(YY[k])
    x = pd.DataFrame(dict(band=np.concatenate(bs), violent=np.concatenate(vs), miss=np.concatenate(ys)))
    return did(x)["did"]


obs_self = stat({k: k for k in qg})
sims = []
for _ in range(2000):
    perm = rng.permutation(len(qg))
    try:
        sims.append(stat({k: qg[perm[i]] for i, k in enumerate(qg)}))
    except ZeroDivisionError:
        pass
sims = np.array(sims); sims = sims[np.isfinite(sims)]
obs = did(Dn)["did"]
print(f"  pool {len(qg)} QB-games; self-aligned stat {obs_self:+.4f} (observed {obs:+.4f})")
print(f"  null mean {sims.mean():+.4f} sd {sims.std():.4f}; P(sim >= obs) {np.mean(sims >= obs):.3f}; "
      f"centred two-sided {np.mean(np.abs(sims - sims.mean()) >= abs(obs - sims.mean())):.3f}; valid {len(sims)}")
np.save(os.path.join(OUT, "c5_perm_null.npy"), sims)

# ------------------------------------------------------------ 6. same-clock (5-minute bins) re-implementation
print("\n-- 6. same-clock check re-implemented (5-min regulation bins + OT bin) --")
Z = Dn.copy()
Z["bin"] = np.where(Z.qtr == 5, 12, np.minimum(np.floor((3600 - Z.game_seconds_remaining) / 300), 11)).astype(int)
Z["dec"] = (Z.band == "DECIDED").astype(int)
keep, dids, wts = [], [], []
for b, z in Z.groupby("bin"):
    cells = z.groupby(["dec", "violent"]).miss.agg(["mean", "size"])
    if len(cells) < 4:
        continue
    m = cells["mean"]
    dids.append((m[(1, 1)] - m[(1, 0)]) - (m[(0, 1)] - m[(0, 0)]))
    wts.append(int((z.violent == 1).sum()))
    keep.append(b)
ZK = Z[Z.bin.isin(keep)]
strat = float(np.dot(wts, dids) / np.sum(wts))
print(f"  bins kept {keep}; rows kept {len(ZK)} of {len(Z)}; unadjusted DiD on kept rows {100*did(ZK)['did']:+.1f} pp")
print(f"  stratified (weights = violent rows per bin): {100*strat:+.1f} pp")
Bd = pd.get_dummies(ZK.bin, drop_first=True).values.astype(float)
v = ZK.violent.values.astype(float); dd_ = ZK.dec.values.astype(float)
Xr = np.column_stack([np.ones(len(ZK)), v, dd_, v * dd_, Bd, Bd * v[:, None], Bd * dd_[:, None]])
b, se = cr1(ZK.miss.values, Xr, ZK.game_id.values)
print(f"  regression miss ~ v*d + bin*v + bin*d: {100*b[3]:+.1f} pp, CR1 game p {pz(b[3]/se[3]):.3f}")
