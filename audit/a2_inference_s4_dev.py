#!/usr/bin/env python3
"""A2 (Tasks 1c + 7): inference check for S4 on DEV (2009-2023), frozen tables/.
S4 = (miss|violent - miss|quiet)_DECIDED - (same)_CLOSE within diagnosed QB-games.
Original inference treats plays as independent. Here:
  (i)   independent-plays SE (reproduces dev number)
  (ii)  CR1 cluster-robust SE, LPM miss ~ violent*decided, clustered by game
  (iii) clustered by QB
  (iv)  permutation test (5,000 draws): each diagnosed game's band labels are replaced
        by the band path of a randomly permuted diagnosed game, time-aligned by
        game_seconds_remaining (block = whole game; within-game time structure kept)
  (v)   wild cluster bootstrap-t (Rademacher, null imposed, by game, 9,999 draws)
  (vi)  pairs cluster bootstrap 95% CI (by game, 5,000 draws)
Task 7: quarter-matched versions (diagnosed Q1-3; all-games all quarters)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

rng = np.random.default_rng(20261101)
db, g, _ = load_tables()
dg = set(zip(g.loc[g.diag == 1, "game_id"], g.loc[g.diag == 1, "passer_player_id"]))
d2_all = removal_frame(db, k=2)
d2_all["lev"] = (d2_all["wp"] - 0.5).abs()
d2_all["band"] = band(d2_all["lev"])
d2_all["diag"] = [int(k in dg) for k in zip(d2_all["game_id"], d2_all["passer_player_id"])]

def lpm(d, cl_col):
    d = d[d["band"] != "MID"]
    v = d["violent"].values; dec = (d["band"] == "DECIDED").astype(int).values
    X = np.column_stack([np.ones(len(d)), v, dec, v * dec])
    b, se, G = cluster_ols(d["miss"].values, X, d[cl_col].values)
    return b[3], se[3], G

def wild_boot(d, B=9999):
    """WCR bootstrap-t for the interaction, clustered by game, null imposed."""
    d = d[d["band"] != "MID"]
    v = d["violent"].values; dec = (d["band"] == "DECIDED").astype(float).values
    y = d["miss"].values.astype(float)
    X = np.column_stack([np.ones(len(d)), v, dec, v * dec])
    b, se, G = cluster_ols(y, X, d["game_id"].values)
    t_obs = b[3] / se[3]
    X0 = X[:, :3]
    b0 = np.linalg.lstsq(X0, y, rcond=None)[0]
    fit0, u0 = X0 @ b0, y - X0 @ b0
    cl = pd.factorize(d["game_id"].values)[0]
    ts = np.empty(B)
    for i in range(B):
        w = rng.choice([-1.0, 1.0], size=cl.max() + 1)[cl]
        bb, sb, _ = cluster_ols(fit0 + u0 * w, X, cl)
        ts[i] = bb[3] / sb[3]
    return t_obs, float(np.mean(np.abs(ts) >= abs(t_obs)))

def pairs_boot(d, B=5000):
    d = d[d["band"] != "MID"]
    games = d["game_id"].unique()
    idx = {k: np.flatnonzero(d["game_id"].values == k) for k in games}
    v = d["violent"].values; dec = (d["band"] == "DECIDED").values; y = d["miss"].values
    out = []
    for _ in range(B):
        ii = np.concatenate([idx[k] for k in rng.choice(games, len(games))])
        vv, dd, yy = v[ii], dec[ii], y[ii]
        cells = [(dd & (vv == 1)), (dd & (vv == 0)), (~dd & (vv == 1)), (~dd & (vv == 0))]
        if any(c.sum() == 0 for c in cells):
            continue
        m = [yy[c].mean() for c in cells]
        out.append((m[0] - m[1]) - (m[2] - m[3]))
    out = np.array(out)
    return np.percentile(out, [2.5, 97.5]), len(out)

def perm_test(dd_diag, q13, B=5000):
    """Time-aligned band-path permutation across diagnosed QB-games."""
    keys = list(dd_diag.groupby(["game_id", "passer_player_id"]).groups.keys())
    plays = {k: dd_diag[(dd_diag.game_id == k[0]) & (dd_diag.passer_player_id == k[1])] for k in keys}
    # band path source: all of that team's dropbacks in the game (incl. backup), sorted by time
    paths = {}
    for k, p in plays.items():
        team = p["posteam"].iloc[0]
        src = db[(db.game_id == k[0]) & (db.posteam == team)].sort_values("game_seconds_remaining")
        paths[k] = (src["game_seconds_remaining"].values.astype(float), (src["wp"] - 0.5).abs().values)
    T = {k: p["game_seconds_remaining"].values.astype(float) for k, p in plays.items()}
    V = {k: p["violent"].values for k, p in plays.items()}
    Y = {k: p["miss"].values for k, p in plays.items()}
    Q = {k: (p["qtr"].values <= 3) if q13 else np.ones(len(p), bool) for k, p in plays.items()}

    def stat(assign):
        vs, ys, bs = [], [], []
        for k in keys:
            ts, lv = paths[assign[k]]
            j = np.clip(np.searchsorted(ts, T[k]), 0, len(ts) - 1)
            jm = np.clip(j - 1, 0, len(ts) - 1)
            j = np.where(np.abs(ts[jm] - T[k]) < np.abs(ts[j] - T[k]), jm, j)
            bs.append(band(lv[j])[Q[k]]); vs.append(V[k][Q[k]]); ys.append(Y[k][Q[k]])
        b_, v_, y_ = np.concatenate(bs), np.concatenate(vs), np.concatenate(ys)
        m = {}
        for bb in ("CLOSE", "DECIDED"):
            for vv in (0, 1):
                c = (b_ == bb) & (v_ == vv)
                if c.sum() == 0:
                    return np.nan
                m[(bb, vv)] = y_[c].mean()
        return (m[("DECIDED", 1)] - m[("DECIDED", 0)]) - (m[("CLOSE", 1)] - m[("CLOSE", 0)])

    obs = stat({k: k for k in keys})
    sims = []
    for _ in range(B):
        perm = rng.permutation(len(keys))
        sims.append(stat({k: keys[perm[i]] for i, k in enumerate(keys)}))
    sims = np.array(sims); sims = sims[~np.isnan(sims)]
    print(f"        permutation null: mean {sims.mean():+.4f}  sd {sims.std():.4f}  "
          f"5/50/95% {np.percentile(sims, 5):+.4f} / {np.percentile(sims, 50):+.4f} / {np.percentile(sims, 95):+.4f}")
    p_c = float(np.mean(np.abs(sims - sims.mean()) >= abs(obs - sims.mean())))
    print(f"        centered two-sided p (|sim-mean| >= |obs-mean|): {p_c:.4f}")
    return obs, float(np.mean(np.abs(sims) >= abs(obs))), float(np.mean(sims >= obs)), len(sims)

rows = []
print("=== A2: S4 inference check, DEV 2009-2023 (frozen tables) ===")
for label, diag_only, q13 in [("DIAG all quarters (S4 spec)", True, False),
                              ("DIAG Q1-3 (quarter-matched to S4-null)", True, True),
                              ("ALL games Q1-3 (S4-null spec)", False, True),
                              ("ALL games all quarters (quarter-matched to S4)", False, False)]:
    d = d2_all[d2_all["diag"] == 1] if diag_only else d2_all
    if q13:
        d = d[d["qtr"] <= 3]
    d = d[d["band"] != "MID"]
    r = did_cells(d)
    print(f"\n--- {label} ---")
    print(f"  cells n: {r['cells']}")
    print(f"  rates:   " + ", ".join(f"{k}={v:.3f}" for k, v in r["rates"].items()))
    print(f"  (i)   independent plays: DiD {r['did']:+.4f}  se {r['se']:.4f}  z {r['z']:.2f}  p {r['p']:.4f}")
    b, se, G = lpm(d, "game_id")
    print(f"  (ii)  cluster by game:   b {b:+.4f}  se {se:.4f}  z {b/se:.2f}  p {pval(b/se):.4f}  (G={G})")
    rows.append((label, "cluster-game", b, se, pval(b / se), G))
    d = d.assign(qbkey=d["passer_player_id"])
    b3, se3, G3 = lpm(d, "qbkey")
    print(f"  (iii) cluster by QB:     b {b3:+.4f}  se {se3:.4f}  z {b3/se3:.2f}  p {pval(b3/se3):.4f}  (G={G3})")
    rows.append((label, "cluster-QB", b3, se3, pval(b3 / se3), G3))
    rows.insert(len(rows) - 2, (label, "independent", r["did"], r["se"], r["p"], sum(r["cells"].values())))
    if diag_only:
        dv = d[(d.violent == 1) & (d.band == "DECIDED")]
        cv = d[(d.violent == 1) & (d.band == "CLOSE")]
        print(f"  violent-DECIDED plays come from {dv.game_id.nunique()} games ({int(dv.miss.sum())} misses); "
              f"violent-CLOSE from {cv.game_id.nunique()} games ({int(cv.miss.sum())} misses)")
        t, pw = wild_boot(d)
        print(f"  (v)   wild cluster bootstrap-t (game, 9,999): t {t:.2f}  p {pw:.4f}")
        rows.append((label, "wild-cluster-boot", b, np.nan, pw, G))
        ci, nb = pairs_boot(d)
        print(f"  (vi)  pairs cluster bootstrap 95% CI: [{ci[0]:+.4f}, {ci[1]:+.4f}]  ({nb} valid draws)")
        base = d2_all[d2_all["diag"] == 1]
        obs, pp, p1, ns = perm_test(base, q13)
        print(f"  (iv)  band-path permutation (5,000): obs {obs:+.4f}  two-sided p {pp:.4f}  one-sided p {p1:.4f}  ({ns} valid)")
        rows.append((label, "permutation", obs, np.nan, pp, ns))

pd.DataFrame(rows, columns=["spec", "method", "estimate", "se", "p", "n_or_G"]).to_csv(
    os.path.join(OUT, "a2_inference_s4_dev.csv"), index=False)
print("\nsaved audit/out/a2_inference_s4_dev.csv")
