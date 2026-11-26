#!/usr/bin/env python3
"""s2_analysis.py — PLAN.md analyses. Stage 'counts' (run first): sample sizes per stakes cell, no outcome read.
Stage 'all': reproduction check, LPM DiDs with CR1 (game), sensitivities, minute outcome, QB descriptives.
Writes only to explore_stakes/out/. No player names are written."""
import os, sys, math
import numpy as np, pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "explore_stakes", "out")
CACHE = os.path.join(ROOT, "allpos_extension", "sealed_v2", "cache", "analysis_POOLED_V2")
STAGE = sys.argv[1] if len(sys.argv) > 1 else "counts"
assert STAGE in ("counts", "all")
LOG = open(os.path.join(OUT, f"s2_{STAGE}.txt"), "w")


def P(*a):
    s = " ".join(str(x) for x in a)
    print(s); LOG.write(s + "\n"); LOG.flush()


# ---- copied verbatim from allpos_extension/analysis/acommon.py ----
def pval(z):
    return math.erfc(abs(z) / math.sqrt(2)) if np.isfinite(z) else np.nan


def cluster_ols(y, X, clusters):
    """OLS with CR1 cluster-robust covariance (Stata-style small-sample factor)."""
    y = np.asarray(y, float); X = np.asarray(X, float)
    n, kx = X.shape
    XtX_inv = np.linalg.inv(X.T @ X)
    beta = XtX_inv @ X.T @ y
    u = y - X @ beta
    cl = pd.factorize(np.asarray(clusters))[0]
    G = cl.max() + 1
    S = np.zeros((G, kx))
    np.add.at(S, cl, X * u[:, None])
    meat = S.T @ S
    c = (G / (G - 1)) * ((n - 1) / (n - kx))
    V = c * XtX_inv @ meat @ XtX_inv
    return beta, np.sqrt(np.diag(V)), G
# --------------------------------------------------------------------


G4 = ["SKILL", "OL", "FRONT", "DB"]
tg = pd.read_parquet(os.path.join(OUT, "team_games.parquet"))
assert tg.season.max() <= 2023

# ---------------- non-QB player-games ----------------
pg = pd.read_parquet(CACHE.replace("analysis_POOLED_V2", "analysis_POOLED_V2") + "/pg_dev.parquet")
assert pg.season.max() <= 2023 and pg.season.min() >= 2016
assert (pg.pgid.values == np.arange(len(pg))).all()
elig = pg.in_part & pg.part_side.isin(["O", "D"]) & ~pg.dq & pg.grp.isin(G4)
reg = pg.part_started & (pg.prev4_n >= 2) & (pg.share4 >= 0.80)
pg["g_conc"] = elig & reg & pg.conc
pg["g_uninj"] = elig & reg & pg.uninj
pg["g_oth"] = elig & reg & pg.nonhead_any
assert not (pg.g_conc & pg.g_uninj).any() and not (pg.g_conc & pg.g_oth).any()
pg = pg.merge(tg.drop(columns=["season", "week", "season_type"]), on=["game_id", "team"], how="left", validate="m:1")
assert pg.m2.notna().all(), "player-game without team-game match"
P(f"POOLED v2 player-games {len(pg):,}; concussed regulars {int(pg.g_conc.sum())}, uninjured {int(pg.g_uninj.sum())}, "
  f"other-injury {int(pg.g_oth.sum())}")
fin = pg.season_final
P(f"season-final games: concussed regulars {int((pg.g_conc & fin).sum())} (of {int(pg.g_conc.sum())}); "
  f"uninjured {int((pg.g_uninj & fin).sum())}; other-injury {int((pg.g_oth & fin).sum())}")
P(f"  (for scale: share of uninjured-regular player-games that are season-final {(pg.g_uninj & fin).sum() / pg.g_uninj.sum():.3f})")
an = pg[~fin & (pg.g_conc | pg.g_uninj | pg.g_oth)].copy()

MEAS = [("m1", "Playoff contention (wk>=10): contending vs out", "PRIMARY"),
        ("m2", "Postseason vs regular season (all weeks)", ""),
        ("m2s", "Postseason vs regular season wk>=10", "sensitivity"),
        ("m3", "Expected closeness |spread|<=3 vs >=10", "secondary"),
        ("m4", "Final REG week: own team unsettled vs settled", ""),
        ("m4b", "Final REG week: neither settled vs both settled", "sensitivity")]
P("\n=== Counts per stakes cell (concussed / uninjured / other-injury regular player-games), season-final excluded ===")
cnt = []
for m, lab, role in MEAS:
    r = {"measure": m, "label": lab}
    for cell in ("high", "low"):
        x = an[an[m] == cell]
        r[f"conc_{cell}"] = int(x.g_conc.sum()); r[f"uninj_{cell}"] = int(x.g_uninj.sum()); r[f"oth_{cell}"] = int(x.g_oth.sum())
    r["min_conc"] = min(r["conc_high"], r["conc_low"]); r["informative"] = r["min_conc"] >= 40
    cnt.append(r)
    P(f"{m:4s} {lab:50s} high: {r['conc_high']:4d} / {r['uninj_high']:6d} / {r['oth_high']:5d} | "
      f"low: {r['conc_low']:4d} / {r['uninj_low']:6d} / {r['oth_low']:5d} | informative (>=40): {r['informative']}")
cnt = pd.DataFrame(cnt); cnt.to_csv(os.path.join(OUT, f"s2_counts.csv"), index=False)

# QB counts
qb = pd.read_parquet(os.path.join(ROOT, "tables", "qb_games.parquet"))
qb = qb[qb.season <= 2023].copy()
assert qb.season.max() <= 2023
# frozen S1 "diagnosed" = strict W-1 attribution (prereg/final_run.py, audit/common.py), NOT qb_games.diagnosed (G or G+1)
ep = pd.read_parquet(os.path.join(ROOT, "tables", "conc_episodes.parquet"))
ep = ep[(ep.season <= 2023) & (ep.position == "QB")]
assert ep.season.max() <= 2023
strict = set(zip(ep.gsis_id, ep.season, ep.start_week - 1))
qb["diagnosed_g_or_g1"] = qb.diagnosed
qb["diagnosed"] = [int(k in strict) for k in zip(qb.passer_player_id, qb.season, qb.week)]
qb = qb.merge(tg.drop(columns=["season", "week"]).rename(columns={"team": "posteam"}), on=["game_id", "posteam"],
              how="left", validate="m:1")
assert qb.m2.notna().all()
qb["starter"] = qb.first_db == qb.groupby(["game_id", "posteam"]).first_db.transform("min")
P(f"\nQB-games 2009-2023: {len(qb)}; diagnosed {int(qb.diagnosed.sum())}; diagnosed in season-final games "
  f"{int((qb.diagnosed.astype(bool) & qb.season_final).sum())}")
qa = qb[~qb.season_final]
P("QB diagnosed counts per cell (season-final excluded):",
  {m: {c: int(((qa[m] == c) & (qa.diagnosed == 1)).sum()) for c in ("high", "low")} for m, _, _ in MEAS})

if STAGE == "counts":
    P("\nstage 'counts' done; no outcome computed.")
    sys.exit(0)

# =============================== outcomes ===============================
pg["finished"] = (pg.team_side_plays_after_last_part.fillna(0) <= 3).astype(int)
# reproduction of POOLED A1 (before the season-final exclusion)
a1 = pd.read_csv(os.path.join(ROOT, "allpos_extension", "sealed_v2", "out", "v2_A1_A2.csv"))
a1 = a1[a1.measure.str.startswith("A1 did not return") & (a1.iloc[:, -1] == "POOLED") & (a1.group == "POOLED-4")]
ok = True
for s, col in (("diagnosed regulars", "g_conc"), ("undiagnosed regulars", "g_uninj")):
    ref = a1[a1["sample"] == s].iloc[0]
    x = pg[pg[col]]
    mine_n, mine_k = len(x), int((1 - x.finished).sum())
    good = mine_n == ref.n and mine_k == ref.k
    ok &= good
    P(f"reproduction A1 POOLED-4 {s}: mine n {mine_n} k(not returned) {mine_k} | official n {ref.n} k {ref.k} -> {'PASS' if good else 'FAIL'}")
assert ok, "A1 reproduction failed"
an = pg[~pg.season_final & (pg.g_conc | pg.g_uninj | pg.g_oth)].copy()

# minute of last on-field side play
tp = pd.read_parquet(os.path.join(ROOT, "allpos_extension", "tables", "team_plays.parquet"),
                     columns=["game_id", "play_id", "season", "qtr", "game_seconds_remaining"],
                     filters=[("season", ">=", 2016), ("season", "<=", 2023)])
assert tp.season.max() <= 2023
tq = tp[["game_id", "play_id", "qtr"]].dropna().drop_duplicates()
assert not tq.duplicated(["game_id", "play_id"]).any()
otmax = tp[tp.qtr == 5].groupby("game_id").game_seconds_remaining.max()
otL = pd.Series(np.where(otmax <= 600, 600.0, 900.0), index=otmax.index)
need = set(an.pgid)
lastrows = []
for y in range(2016, 2024):
    f = pd.read_parquet(os.path.join(CACHE, f"frame_{y}.parquet"), columns=["pgid", "game_id", "play_id", "pos",
                                                                           "game_seconds_remaining"])
    f = f[f.pgid.isin(need)]
    lastrows.append(f.sort_values(["pgid", "pos"]).drop_duplicates("pgid", keep="last"))
lr = pd.concat(lastrows).merge(tq, on=["game_id", "play_id"], how="left")
gsr = lr.game_seconds_remaining.astype(float)
L = lr.game_id.map(otL).fillna(900.0)
lr["last_min"] = np.where(lr.qtr <= 4, (3600 - gsr) / 60, np.where(lr.qtr == 5, (3600 + L - gsr) / 60, np.nan))
an = an.merge(lr[["pgid", "last_min"]], on="pgid", how="left")
P(f"minute outcome: player-games without a frame row / clock: {int(an.last_min.isna().sum())} of {len(an)} "
  f"(concussed {int(an[an.g_conc].last_min.isna().sum())})")


def did_model(m, comp, y="finished", fe=False, cl="game"):
    x = an[an[m].isin(["high", "low"]) & (an.g_conc | an[comp])]
    x = x[x[y].notna()]
    c = x.g_conc.values.astype(float); h = (x[m] == "high").values.astype(float)
    X = [np.ones(len(x)), c, h, c * h]
    if fe:
        for s in sorted(x.season.unique())[1:]:
            X.append((x.season.values == s).astype(float))
        for g in sorted(x.grp.unique())[1:]:
            X.append((x.grp.values == g).astype(float))
    X = np.column_stack(X)
    yy = x[y].values.astype(float)
    b, se, G = cluster_ols(yy, X, x.game_id.values if cl == "game" else x.gsis_id.values)
    cells = {}
    for cc, cn in ((1, "conc"), (0, "comp")):
        for hh, hn in ((1, "high"), (0, "low")):
            mm = (c == cc) & (h == hh)
            cells[f"{cn}_{hn}"] = (float(yy[mm].mean()) if mm.any() else np.nan, int(mm.sum()))
    raw = (cells["conc_high"][0] - cells["comp_high"][0]) - (cells["conc_low"][0] - cells["comp_low"][0])
    if not fe:
        assert abs(b[3] - raw) < 1e-9, (b[3], raw)
    return dict(measure=m, comparison={"g_uninj": "uninjured", "g_oth": "other-injury"}[comp], outcome=y,
                fe=fe, cluster=cl, est=b[3], se=se[3], lo=b[3] - 1.96 * se[3], hi=b[3] + 1.96 * se[3],
                p=pval(b[3] / se[3]), G=G, n=len(x), raw_did=raw,
                **{f"{k}_mean": v[0] for k, v in cells.items()}, **{f"{k}_n": v[1] for k, v in cells.items()})


res = []
for m, lab, role in MEAS:
    for comp in ("g_uninj", "g_oth"):
        for y in ("finished", "last_min"):
            res.append(did_model(m, comp, y))
            res.append(did_model(m, comp, y, fe=True))
        if m == "m1":
            res.append(did_model(m, comp, "finished", cl="player"))
R = pd.DataFrame(res)
R.to_csv(os.path.join(OUT, "s2_models.csv"), index=False)


def verdict(r, inf):
    if not inf:
        return "uninformative (<40 concussed in smaller cell)"
    if r.est > 0 and r.p < 0.05:
        return "supported"
    if r.est > 0 and r.p < 0.10:
        return "suggestive"
    if r.est < 0 and r.p < 0.05:
        return "opposite direction"
    return "not detected"


P("\n=== Finished share: (high - low) x (concussed - comparison), LPM, CR1 by game ===")
for m, lab, role in MEAS:
    inf = bool(cnt.set_index("measure").loc[m, "informative"])
    P(f"\n[{m}] {lab} {('(' + role + ')') if role else ''}")
    for comp in ("uninjured", "other-injury"):
        for fe in (False, True):
            r = R[(R.measure == m) & (R.comparison == comp) & (R.outcome == "finished") & (R.fe == fe) & (R.cluster == "game")].iloc[0]
            P(f"  vs {comp:12s} {'FE ' if fe else 'raw'}: conc high {r.conc_high_mean:.3f} (n {r.conc_high_n}) low "
              f"{r.conc_low_mean:.3f} (n {r.conc_low_n}) | comp high {r.comp_high_mean:.3f} (n {r.comp_high_n}) low "
              f"{r.comp_low_mean:.3f} (n {r.comp_low_n}) | DiD {r.est:+.4f} [{r.lo:+.4f}, {r.hi:+.4f}] p {r.p:.3f} G {r.G}"
              + (f"  -> {verdict(r, inf)}" if not fe else ""))
        rp = R[(R.measure == m) & (R.comparison == comp) & (R.cluster == "player")]
        if len(rp):
            r = rp.iloc[0]
            P(f"  vs {comp:12s} player-clustered: DiD {r.est:+.4f} [{r.lo:+.4f}, {r.hi:+.4f}] p {r.p:.3f} G {r.G}")
P("\n=== Minute of last on-field side play: (high - low) x (concussed - comparison) ===")
for m, lab, role in MEAS:
    for comp in ("uninjured", "other-injury"):
        for fe in (False, True):
            r = R[(R.measure == m) & (R.comparison == comp) & (R.outcome == "last_min") & (R.fe == fe)].iloc[0]
            P(f"[{m}] vs {comp:12s} {'FE ' if fe else 'raw'}: conc high {r.conc_high_mean:.1f} low {r.conc_low_mean:.1f} | "
              f"comp high {r.comp_high_mean:.1f} low {r.comp_low_mean:.1f} | DiD {r.est:+.2f} min "
              f"[{r.lo:+.2f}, {r.hi:+.2f}] p {r.p:.3f}")

# concussed-only descriptive: distribution of last minute
P("\n=== Concussed regulars: last-play minute by cell (median, IQR) ===")
for m, lab, role in MEAS:
    for cell in ("high", "low"):
        v = an[(an[m] == cell) & an.g_conc].last_min.dropna()
        if len(v):
            P(f"[{m}] {cell:4s}: n {len(v)}, median {v.median():.1f}, IQR {v.quantile(.25):.1f}-{v.quantile(.75):.1f}, "
              f"share last play in Q1-Q2 {(v < 30).mean():.3f}")

# position-group composition per primary cell (context)
P("\n=== Composition, primary measure (m1): concussed by position group and season-type ===")
x = an[an.m1.isin(["high", "low"]) & an.g_conc]
P(pd.crosstab(x.grp, x.m1).to_string())


# ================================ QB ================================
def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    ph = k / n; d = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / d; h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


au = pd.read_csv(os.path.join(ROOT, "audit", "out", "a4_exit_allsnaps_dev.csv"))
assert au.season.max() <= 2023
au = au[["game_id", "team", "qb", "exited_v2", "qb_last_snap"]].rename(columns={"team": "posteam", "qb": "au_qb"})
assert not qb[qb.diagnosed == 1].duplicated(["game_id", "posteam"]).any()
qb = qb.merge(au, on=["game_id", "posteam"], how="left", validate="m:1")
qb.loc[qb.diagnosed == 0, ["exited_v2", "qb_last_snap", "au_qb"]] = np.nan   # audit rows are the diagnosed QB only
d = qb[qb.diagnosed == 1]
assert d.exited_v2.notna().all() and len(d) == 80, (len(d), d.exited_v2.isna().sum())
assert (d.au_qb == d.passer_player_name).all(), "audit row is not the diagnosed QB"
P(f"QB audit join: 80/80 diagnosed QB-games matched on (game_id, team) with the same passer; "
  f"S1 finished {int((d.exited == 0).sum())}, audited finished {int((d.exited_v2 == 0).sum())}")


def snapmin(s, season, stype):
    q, clk = s.split()[0], s.split()[1]
    qn = int(q[1:]); mm, ss = clk.split(":"); rem = int(mm) + int(ss) / 60
    if qn <= 4:
        return (qn - 1) * 15 + (15 - rem)
    L = 10 if (stype == "REG" and season >= 2017) else 15
    return 60 + (L - rem)


qb["last_min"] = [snapmin(s, y, t) if isinstance(s, str) else np.nan for s, y, t in zip(qb.qb_last_snap, qb.season, qb.season_type)]
qb["fin_s1"] = 1 - qb.exited
qb["fin_aud"] = 1 - qb.exited_v2
qa = qb[~qb.season_final]
P("\n=== QBs 2009-2023 (descriptive): finished share by stakes cell, season-final excluded ===")
qrows = []
for m, lab, role in MEAS:
    for cell in ("high", "low"):
        dd = qa[(qa[m] == cell) & (qa.diagnosed == 1)]
        uu = qa[(qa[m] == cell) & (qa.diagnosed == 0) & qa.starter]
        k1, k2, n = int(dd.fin_s1.sum()), int(dd.fin_aud.sum()), len(dd)
        ku, nu = int(uu.fin_s1.sum()), len(uu)
        lo, hi = wilson(k2, n)
        qrows.append(dict(measure=m, cell=cell, diag_n=n, fin_s1=k1, fin_audited=k2, share_audited=k2 / n if n else np.nan,
                          wilson_lo=lo, wilson_hi=hi, diag_median_last_min=dd.last_min.median(),
                          undiag_starter_n=nu, undiag_starter_fin=ku, undiag_share=ku / nu if nu else np.nan))
        P(f"[{m}] {cell:4s}: diagnosed {n:3d}, finished S1 {k1} / audited {k2} ({(k2 / n if n else float('nan')):.2f}, "
          f"Wilson {lo:.2f}-{hi:.2f}); median last-snap minute {dd.last_min.median():.1f} | undiagnosed starters "
          f"{nu}: finished {ku / nu if nu else float('nan'):.3f}")
pd.DataFrame(qrows).to_csv(os.path.join(OUT, "s2_qb.csv"), index=False)
P("\ndone.")
