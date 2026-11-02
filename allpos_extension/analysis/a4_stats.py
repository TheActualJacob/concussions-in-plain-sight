#!/usr/bin/env python3
"""a4_stats.py — PRESPEC §4-§6 statistics on DEV games (2016-2023). Requires a3_checks.py to have passed.

A4      (DECIDED-CLOSE) x (violent-quiet) miss rate, diagnosed regulars, pooled SKILL+FRONT+DB (frozen e2b cell DiD)
A4-DDD  A4 minus the same DiD on undiagnosed regulars (3-way interaction model)
A5      (DECIDED-CLOSE) x (diagnosed-undiagnosed), all side plays, regulars; pooled incl. OL and excl. OL
A6a     A4-type DiD HEAD minus A4-type DiD ALL-NON-HEAD (anyfield; no OL)
A6b     (DECIDED-CLOSE) x (HEAD - ALL-NON-HEAD), all side plays, incl. OL
Inference: independent z (e2b), CR1 by game (primary), player, team-season; permutation (5,000, seed 20261102):
A4 = audit/a2 time-aligned band-path permutation with donors from the same position group; others = labels shuffled
across player-games within position group. Every fit asserts interaction coefficient == cell DiD."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acommon import *

assert (load_json("checks_ok.json") or {}).get("ok"), "run a3_checks.py first (pipeline checks must pass)"
tee(os.path.join(OUT, "a4_stats.txt"))
dev, sea = load_split()
t0 = time.time()

# ---------------- load ----------------
pg = pd.read_parquet(os.path.join(CACHE, "pg_dev.parquet"))
assert_dev(pg.game_id, dev)
assert (pg.pgid.values == np.arange(len(pg))).all()
fr = pd.concat([pd.read_parquet(os.path.join(CACHE, f"frame_{y}.parquet")) for y in PLAY_SEASONS], ignore_index=True)
assert_dev(fr.game_id.unique(), dev)
P = fr.pgid.values
GC = {g: i for i, g in enumerate(G4)}
pg_grp = pg.grp.map(GC).fillna(-1).astype(int).values
elig = (pg.in_part & pg.part_side.isin(["O", "D"]) & ~pg.dq & pg.grp.isin(G4)).values
cl_game = pd.factorize(pg.game_id)[0]
cl_player = pd.factorize(pg.gsis_id)[0]
cl_ts = pd.factorize(pg.team.astype(str) + "_" + pg.season.astype(str))[0]
B_ = fr.bcode.values.astype(np.int64); Q_ = fr.q13.values.astype(np.int64)
print(f"DEV rows {len(fr):,}; DEV player-games {len(pg):,}; eligible {elig.sum():,}  ({time.time() - t0:.0f}s)")


def regular(cut):
    return (pg.part_started & (pg.prev4_n >= 2) & (pg.share4 >= cut)).values


def rowsel(pgmask, misscol="miss", q13=False):
    m = pgmask[P] & (fr[misscol].values >= 0) & (B_ < 2)
    if q13:
        m &= Q_ == 1
    return np.flatnonzero(m)


def clusters(idx):
    p = P[idx]
    return {"game": cl_game[p], "player": cl_player[p], "teamseason": cl_ts[p]}


def fit(cell, y, idx, D, coef, est):
    out = {}
    for nm, cl in clusters(idx).items():
        b, se, G = cr1_cells(cell, y, cl, D)
        assert abs(b[coef] - est) < 1e-9, ("interaction != cell DiD", b[coef], est)
        out[nm] = (b[coef], se[coef], pval(b[coef] / se[coef]), G)
    return out


CHECKS = {"fits": 0}


def rec(stat, variant, group, quarters, est, se_ind, cl, n1, n0, nrows, extra=""):
    CHECKS["fits"] += 1
    se_g = cl["game"][1]
    return dict(stat=stat, variant=variant, group=group, quarters=quarters, est=est, se_ind=se_ind,
                p_ind=pval(est / se_ind) if se_ind and np.isfinite(se_ind) else np.nan,
                se_cl_game=se_g, ci_lo=est - 1.959964 * se_g, ci_hi=est + 1.959964 * se_g, p_cl_game=cl["game"][2],
                G_game=cl["game"][3], p_cl_player=cl["player"][2], G_player=cl["player"][3],
                p_cl_teamseason=cl["teamseason"][2], G_teamseason=cl["teamseason"][3],
                n_pg_1=int(n1), n_pg_0=int(n0), n_rows=int(nrows), detail=extra)


def rec_na(stat, variant, group, q13, why):
    return dict(stat=stat, variant=variant, group=group, quarters="Q1-3" if q13 else "all", est=np.nan,
                detail="NOT ESTIMABLE: " + why)


def vcol(name, idx):
    if name == "olproxy":     # V_P for SKILL/FRONT/DB rows, OL proxy for OL rows
        return np.where(pg_grp[P[idx]] == GC["OL"], fr.olp.values[idx], fr.vp.values[idx]).astype(np.int64)
    return fr[name].values[idx].astype(np.int64)


def stat_A4(m1, groups, variant, group, q13=False, misscol="miss", v="vp"):
    assert m1.dtype == bool
    pm = m1 & np.isin(pg_grp, [GC[g] for g in groups])
    idx = rowsel(pm, misscol, q13)
    b, vv, y = B_[idx], vcol(v, idx), fr[misscol].values[idx].astype(np.int64)
    r = did_cells(b, vv, y)
    if not np.isfinite(r["did"]):
        return rec_na("A4", variant, group, q13, f"empty cell(s) {r['cells']} (band, violent)")
    cl = fit(b * 2 + vv, y, idx, D2, 3, r["did"])
    rates = {f"{'DEC' if k[0] else 'CLOSE'}_{'V' if k[1] else 'Q'}": (round(r['rates'][k], 4), r['cells'][k]) for k in r['cells']}
    return rec("A4", variant, group, "Q1-3" if q13 else "all", r["did"], r["se"], cl,
               len(np.unique(P[idx])), 0, len(idx), str(rates))


def stat_DDD(name, m1, m0, groups, variant, group, q13=False, misscol="miss", v="vp"):
    gm = np.isin(pg_grp, [GC[g] for g in groups])
    idx = rowsel((m1 | m0) & gm, misscol, q13)
    h = m1[P[idx]].astype(np.int64)
    b, vv, y = B_[idx], vcol(v, idx), fr[misscol].values[idx].astype(np.int64)
    r1 = did_cells(b[h == 1], vv[h == 1], y[h == 1]); r0 = did_cells(b[h == 0], vv[h == 0], y[h == 0])
    if not (np.isfinite(r1["did"]) and np.isfinite(r0["did"])):
        return rec_na(name, variant, group, q13, f"empty cell(s) diagnosed {r1['cells']} / reference {r0['cells']}")
    est = r1["did"] - r0["did"]
    cl = fit(h * 4 + b * 2 + vv, y, idx, D3, 7, est)
    return rec(name, variant, group, "Q1-3" if q13 else "all", est, math.sqrt(r1["se"] ** 2 + r0["se"] ** 2), cl,
               len(np.unique(P[idx][h == 1])), len(np.unique(P[idx][h == 0])), len(idx),
               f"DiD_1 {r1['did']:+.4f} (se {r1['se']:.4f}); DiD_0 {r0['did']:+.4f} (se {r0['se']:.4f})")


def stat_GAP(name, m1, m0, groups, variant, group, q13=False, misscol="miss"):
    gm = np.isin(pg_grp, [GC[g] for g in groups])
    idx = rowsel((m1 | m0) & gm, misscol, q13)
    h = m1[P[idx]].astype(np.int64)
    b, y = B_[idx], fr[misscol].values[idx].astype(np.int64)
    r = did_cells(b, h, y)
    if not np.isfinite(r["did"]):
        return None
    cl = fit(b * 2 + h, y, idx, D2, 3, r["did"])
    rt = {f"{'DEC' if k[0] else 'CLOSE'}_{'1' if k[1] else '0'}": (round(r['rates'][k], 4), r['cells'][k]) for k in r['cells']}
    return rec(name, variant, group, "Q1-3" if q13 else "all", r["did"], r["se"], cl,
               len(np.unique(P[idx][h == 1])), len(np.unique(P[idx][h == 0])), len(idx), str(rt))


# ---------------- samples ----------------
def samples(cut=0.80, allp=False, nopost=False, bye=False, nh="nonhead_any"):
    base = elig.copy()
    if not allp:
        base &= regular(cut)
    if nopost:
        base &= ~pg.post.values
    cb = pg.concbye.values.astype(bool) if bye else np.zeros(len(pg), bool)
    D = base & (pg.conc.values.astype(bool) | cb)
    U = base & pg.uninj.values.astype(bool) & ~cb
    NH = base & pg[nh].values.astype(bool) & ~cb
    assert D.dtype == bool and U.dtype == bool and NH.dtype == bool
    return D, U, NH


res = []
D, U, NH = samples()
print("\nprimary sample (regular player-games): diagnosed", {g: int((D & (pg_grp == GC[g])).sum()) for g in G4},
      "| undiagnosed", {g: int((U & (pg_grp == GC[g])).sum()) for g in G4},
      "| ALL-NON-HEAD", {g: int((NH & (pg_grp == GC[g])).sum()) for g in G4})

# ---------------- primary + heterogeneity ----------------
for q13 in (False, True):
    res.append(stat_A4(D, G3, "primary", "POOLED", q13))
    res.append(stat_DDD("A4-DDD", D, U, G3, "primary", "POOLED", q13))
    res.append(stat_GAP("A5", D, U, G4, "primary", "POOLED+OL", q13))
    res.append(stat_GAP("A5", D, U, G3, "primary", "POOLED-noOL", q13))
    res.append(stat_DDD("A6a", D, NH, G3, "primary", "POOLED", q13))
    res.append(stat_GAP("A6b", D, NH, G4, "primary", "POOLED+OL", q13))
    # components (context for A6)
    res.append(stat_A4(NH, G3, "component:ALL-NON-HEAD", "POOLED", q13))
    res.append(stat_GAP("A5", NH, U, G4, "component:ALL-NON-HEAD-vs-undiag", "POOLED+OL", q13))
    res.append(stat_A4(U, G3, "component:undiagnosed", "POOLED", q13))
    for g in G4:
        if g != "OL":
            res.append(stat_A4(D, [g], "primary", g, q13))
            res.append(stat_DDD("A4-DDD", D, U, [g], "primary", g, q13))
            res.append(stat_A4(U, [g], "component:undiagnosed", g, q13))
        res.append(stat_GAP("A5", D, U, [g], "primary", g, q13))
print(f"primary fits done ({time.time() - t0:.0f}s)")

# ---------------- sensitivities (independent + clustered only) ----------------
SENS = {"BYE attribution": dict(bye=True), "regulars cut 0.65": dict(cut=0.65), "regulars cut 0.90": dict(cut=0.90),
        "all players": dict(allp=True), "postseason dropped": dict(nopost=True)}
for nm, kw in SENS.items():
    d_, u_, n_ = samples(**kw)
    res += [stat_A4(d_, G3, nm, "POOLED"), stat_DDD("A4-DDD", d_, u_, G3, nm, "POOLED"),
            stat_GAP("A5", d_, u_, G4, nm, "POOLED+OL"), stat_GAP("A5", d_, u_, G3, nm, "POOLED-noOL"),
            stat_DDD("A6a", d_, n_, G3, nm, "POOLED"), stat_GAP("A6b", d_, n_, G4, nm, "POOLED+OL")]
for k in (2, 5, 10):
    nm, mc = f"next-k plays k={k}", f"miss{k}"
    res += [stat_A4(D, G3, nm, "POOLED", misscol=mc), stat_DDD("A4-DDD", D, U, G3, nm, "POOLED", misscol=mc),
            stat_GAP("A5", D, U, G4, nm, "POOLED+OL", misscol=mc), stat_GAP("A5", D, U, G3, nm, "POOLED-noOL", misscol=mc),
            stat_DDD("A6a", D, NH, G3, nm, "POOLED", misscol=mc), stat_GAP("A6b", D, NH, G4, nm, "POOLED+OL", misscol=mc)]
res += [stat_A4(D, G3, "V_B broad exposure", "POOLED", v="vb"),
        stat_DDD("A4-DDD", D, U, G3, "V_B broad exposure", "POOLED", v="vb"),
        stat_DDD("A6a", D, NH, G3, "V_B broad exposure", "POOLED", v="vb")]
for g in G3:
    res += [stat_A4(D, [g], "V_B broad exposure", g, v="vb"), stat_DDD("A4-DDD", D, U, [g], "V_B broad exposure", g, v="vb")]
res += [stat_A4(D, ["OL"], "OL proxy exposure", "OL", v="olp"),
        stat_DDD("A4-DDD", D, U, ["OL"], "OL proxy exposure", "OL", v="olp"),
        stat_A4(D, G4, "OL proxy exposure", "POOLED+OL", v="olproxy"),
        stat_DDD("A4-DDD", D, U, G4, "OL proxy exposure", "POOLED+OL", v="olproxy")]
_, _, NHp = samples(nh="nonhead_prim")
res += [stat_DDD("A6a", D, NHp, G3, "primary-spec controls", "POOLED"),
        stat_GAP("A6b", D, NHp, G4, "primary-spec controls", "POOLED+OL"),
        stat_DDD("A6a", D, NHp, G3, "primary-spec controls", "POOLED", q13=True),
        stat_GAP("A6b", D, NHp, G4, "primary-spec controls", "POOLED+OL", q13=True)]
res = [r for r in res if r is not None]
df = pd.DataFrame(res)
print(f"sensitivity fits done; {CHECKS['fits']} fits, every interaction asserted == cell DiD ({time.time() - t0:.0f}s)")
save_json(dict(n_fits=CHECKS["fits"]), "fits_checked.json")

# ---------------- permutations (primary rows only) ----------------
rng = np.random.default_rng(SEED)


def counts16(pmask):
    """per player-game counts [q13][band][v][miss] (16) over rows with miss defined and band != MID."""
    idx = rowsel(pmask)
    keys, inv = np.unique(P[idx], return_inverse=True)
    c = Q_[idx] * 8 + B_[idx] * 4 + fr.vp.values[idx].astype(np.int64) * 2 + fr.miss.values[idx].astype(np.int64)
    C = np.zeros((len(keys), 16)); np.add.at(C, (inv, c), 1)
    return keys, C


def gap_from(S1, S0):
    """S1,S0: (...,8) counts [b][v][m] summed over v -> bandgap (b x label x miss)."""
    a = S1.reshape(S1.shape[:-1] + (2, 2, 2)).sum(-2); z = S0.reshape(S0.shape[:-1] + (2, 2, 2)).sum(-2)
    return did_from_counts(np.stack([z, a], axis=-2).reshape(S1.shape))


def qslice(S, q13):
    return S[..., 8:] if q13 else S[..., :8] + S[..., 8:]


def perm_labels(m1, m0, groups, kind, tag):
    """Labels shuffled across player-games within position group. Returns {(group, quarters): (obs, p, mean, valid)}."""
    cached = load_json(f"perm_{tag}.json")
    if cached:
        return {tuple(k.split("|")): tuple(v) for k, v in cached.items()}
    pools = {}
    for g in groups:
        keys, C = counts16((m1 | m0) & (pg_grp == GC[g]))
        lab = m1[keys]
        pools[g] = (C, lab, int(lab.sum()))
    stat = (lambda S1, S0: did_from_counts(S1) - did_from_counts(S0)) if kind == "ddd" else gap_from
    def stats_of(S1s, S0s):
        out = {}
        for q in (False, True):
            qt = "Q1-3" if q else "all"
            a = {g: qslice(S1s[g], q) for g in groups}; z = {g: qslice(S0s[g], q) for g in groups}
            out[("POOLED", qt)] = float(stat(sum(a.values()), sum(z.values())))
            for g in groups:
                out[(g, qt)] = float(stat(a[g], z[g]))
        return out
    obs = stats_of({g: pools[g][0][pools[g][1]].sum(0) for g in groups},
                   {g: pools[g][0][~pools[g][1]].sum(0) for g in groups})
    sims = {k: [] for k in obs}
    tot = {g: pools[g][0].sum(0) for g in groups}
    for _ in range(B_PERM):
        S1 = {}
        for g in groups:
            C, lab, n1 = pools[g]
            S1[g] = C[rng.choice(len(C), n1, replace=False)].sum(0)
        s = stats_of(S1, {g: tot[g] - S1[g] for g in groups})
        for k in s:
            sims[k].append(s[k])
    out = {}
    for k in obs:
        x = np.array(sims[k]); x = x[np.isfinite(x)]
        out[k] = (obs[k], float(np.mean(np.abs(x) >= abs(obs[k]))) if len(x) else np.nan,
                  float(x.mean()) if len(x) else np.nan, int(len(x)))
    save_json({"|".join(k): v for k, v in out.items()}, f"perm_{tag}.json")
    return out


def perm_bandpath(m1, groups, tag):
    """audit/a2 time-aligned band-path permutation; donors drawn from the same position group."""
    cached = load_json(f"perm_{tag}.json")
    if cached:
        return {tuple(k.split("|")): tuple(v) for k, v in cached.items()}
    paths = {}
    for y in PLAY_SEASONS:
        pa = pd.read_parquet(os.path.join(CACHE, f"paths_{y}.parquet"))
        pa = pa[pa.game_seconds_remaining.notna()].sort_values("game_seconds_remaining", kind="stable")
        for k, v in pa.groupby(["game_id", "team", "unit"]):
            paths[k] = (v.game_seconds_remaining.values.astype(float), v.bcode.values)
    allrows = np.flatnonzero(m1[P] & (fr.miss.values >= 0))     # all on-field rows with miss defined (incl. MID)
    rowsby = pd.Series(allrows).groupby(P[allrows]).apply(np.array).to_dict()
    pair = {}
    for g in groups:
        keys = [k for k in np.flatnonzero(m1 & (pg_grp == GC[g])) if k in rowsby]
        K = len(keys)
        src = []
        for k in keys:
            pk = (pg.game_id.iat[k], str(pg.team.iat[k]), pg.part_side.iat[k])
            assert pk in paths, f"missing band path {pk}"
            src.append(paths[pk])
        T, V, Y, Qq = [], [], [], []
        for k in keys:
            r = rowsby[k]
            t = fr.game_seconds_remaining.values[r].astype(float)
            ok = np.isfinite(t)
            T.append(t[ok]); V.append(fr.vp.values[r][ok].astype(int)); Y.append(fr.miss.values[r][ok].astype(int))
            Qq.append(Q_[r][ok])
        C = np.zeros((K, K, 16))
        for i in range(K):
            ts, bc = src[i]
            for j in range(K):
                t = T[j]
                if not len(t):
                    continue
                jj = np.clip(np.searchsorted(ts, t), 0, len(ts) - 1)
                jm = np.clip(jj - 1, 0, len(ts) - 1)
                jj = np.where(np.abs(ts[jm] - t) < np.abs(ts[jj] - t), jm, jj)
                b = bc[jj]; ok = b < 2
                np.add.at(C[i, j], Qq[j][ok] * 8 + b[ok] * 4 + V[j][ok] * 2 + Y[j][ok], 1)
        pair[g] = C
    def stats_of(S):
        out = {}
        for q in (False, True):
            qt = "Q1-3" if q else "all"
            s = {g: qslice(S[g], q) for g in groups}
            out[("POOLED", qt)] = float(did_from_counts(sum(s.values())))
            for g in groups:
                out[(g, qt)] = float(did_from_counts(s[g]))
        return out
    obs = stats_of({g: pair[g][np.arange(len(pair[g])), np.arange(len(pair[g]))].sum(0) for g in groups})
    sims = {k: [] for k in obs}
    for _ in range(B_PERM):
        S = {}
        for g in groups:
            K = len(pair[g]); perm = rng.permutation(K)
            S[g] = pair[g][perm, np.arange(K)].sum(0)
        s = stats_of(S)
        for k in s:
            sims[k].append(s[k])
    out = {}
    for k in obs:
        x = np.array(sims[k]); x = x[np.isfinite(x)]
        out[k] = (obs[k], float(np.mean(np.abs(x) >= abs(obs[k]))), float(x.mean()), int(len(x)))
    save_json({"|".join(k): v for k, v in out.items()}, f"perm_{tag}.json")
    return out


tp0 = time.time()
PERM = {}
PERM["A4"] = perm_bandpath(D, G3, "A4_bandpath"); print(f"perm A4 done ({time.time() - tp0:.0f}s)", flush=True)
PERM["A4-DDD"] = perm_labels(D, U, G3, "ddd", "A4DDD"); print(f"perm A4-DDD done ({time.time() - tp0:.0f}s)", flush=True)
PERM["A5"] = perm_labels(D, U, G4, "gap", "A5"); print(f"perm A5 done ({time.time() - tp0:.0f}s)", flush=True)
PERM["A6a"] = perm_labels(D, NH, G3, "ddd", "A6a"); print(f"perm A6a done ({time.time() - tp0:.0f}s)", flush=True)
PERM["A6b"] = perm_labels(D, NH, G4, "gap", "A6b"); print(f"perm A6b done ({time.time() - tp0:.0f}s)", flush=True)
# A5 excl. OL uses its own shuffle restricted to G3
PERM["A5noOL"] = perm_labels(D, U, G3, "gap", "A5noOL"); print(f"perm A5 noOL done ({time.time() - tp0:.0f}s)", flush=True)

df["p_perm"] = np.nan; df["perm_obs"] = np.nan; df["perm_null_mean"] = np.nan; df["perm_valid"] = 0
for i, r in df[df.variant == "primary"].iterrows():
    key = "A5noOL" if (r.stat == "A5" and r.group == "POOLED-noOL") else r.stat
    grp = "POOLED" if r.group.startswith("POOLED") else r.group
    pr = PERM.get(key, {}).get((grp, r.quarters))
    if pr and np.isfinite(r.est):
        if r.stat != "A4":
            assert abs(pr[0] - r.est) < 1e-9, (r.stat, r.group, pr[0], r.est)
        df.loc[i, ["perm_obs", "p_perm", "perm_null_mean", "perm_valid"]] = pr
df["label"] = [label(a, b, c) if v == "primary" else "" for a, b, c, v in zip(df.p_ind, df.p_cl_game, df.p_perm, df.variant)]
# uninformative rule (PRESPEC §5) for triple differences: 95% CI contains 0 and HEAD's own estimate
own = {}
for q in ("all", "Q1-3"):
    a4 = df[(df.stat == "A4") & (df.variant == "primary") & (df.group == "POOLED") & (df.quarters == q)].est.iloc[0]
    a5 = df[(df.stat == "A5") & (df.variant == "primary") & (df.group == "POOLED+OL") & (df.quarters == q)].est.iloc[0]
    own[("A4-DDD", "POOLED", q)] = a4; own[("A6a", "POOLED", q)] = a4; own[("A6b", "POOLED+OL", q)] = a5
    for g in G3:
        r_ = df[(df.stat == "A4") & (df.variant == "primary") & (df.group == g) & (df.quarters == q)]
        if len(r_):
            own[("A4-DDD", g, q)] = r_.est.iloc[0]
df["head_own_est"] = [own.get((s, g, q), np.nan) if v == "primary" else np.nan
                      for s, g, q, v in zip(df.stat, df.group, df.quarters, df.variant)]
unf = (df.ci_lo <= 0) & (df.ci_hi >= 0) & (df.ci_lo <= df.head_own_est) & (df.ci_hi >= df.head_own_est)
df.loc[unf & df.head_own_est.notna(), "label"] = df.loc[unf & df.head_own_est.notna(), "label"] + "; UNINFORMATIVE"
df["B_perm"] = B_PERM
df.to_csv(os.path.join(OUT, "a4_stats.csv"), index=False)

pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
show = ["stat", "variant", "group", "quarters", "est", "ci_lo", "ci_hi", "p_ind", "p_cl_game", "p_cl_player",
        "p_cl_teamseason", "p_perm", "perm_null_mean", "label", "n_pg_1", "n_pg_0"]
print(df[df.variant == "primary"][show].round(4).to_string(index=False))
print(df[df.variant != "primary"][show[:11] + ["n_pg_1", "n_pg_0"]].round(4).to_string(index=False))
print(f"\nsaved out/a4_stats.csv ({time.time() - t0:.0f}s total)")
