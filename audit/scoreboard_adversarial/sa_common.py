"""Shared loader for the adversarial scoreboard (S4) review. NFL DEV 2009-2023 ONLY.

Rebuilds the frozen S4 dropback frame from raw nflverse pbp/injuries exactly as audit/a12_s4_seven_removals_dev.py
does (which reproduces the frozen cells 916/81/311/31 and misses 21/5/10/7), and adds extra per-row columns used by
the adversarial checks. Never touches 2024-2025: only pbp_2009..2023 / injuries_2009..2023 are opened, and every
load asserts season.max() <= 2023. No player names are written to any file by scripts that import this module.
"""
import os, math
import numpy as np, pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "data_raw", "nflverse")
OUT = os.path.join(ROOT, "audit", "scoreboard_adversarial", "out")
os.makedirs(OUT, exist_ok=True)
Y = list(range(2009, 2024))
VP = "Roughing the Passer|Unnecessary Roughness|Lowering the Head"


def pval(z):
    return math.erfc(abs(z) / math.sqrt(2))


def load_injuries():
    inj = pd.concat([pd.read_parquet(os.path.join(RAW, f"injuries_{y}.parquet")) for y in Y], ignore_index=True)
    assert inj.season.max() <= 2023 and inj.season.min() >= 2009
    return inj


def strict_conc_set(inj=None):
    inj = load_injuries() if inj is None else inj
    m = (inj.report_primary_injury.str.contains("oncussion", na=False)
         | inj.report_secondary_injury.str.contains("oncussion", na=False)
         | inj.practice_primary_injury.str.contains("oncussion", na=False))
    c = inj[m].sort_values(["gsis_id", "season", "week"]).copy()
    c["gap"] = c.groupby(["gsis_id", "season"]).week.diff().fillna(99)
    c["eid"] = (c.gap > 2).cumsum()
    ep = c.groupby("eid").agg(gsis_id=("gsis_id", "first"), season=("season", "first"), sw=("week", "first"),
                              pos=("position", "first"))
    q = ep[ep.pos == "QB"]
    return set(zip(q.gsis_id, q.season, q.sw - 1))


PCOLS = ["game_id", "season", "week", "season_type", "play_id", "posteam", "defteam", "qb_dropback", "sack", "qb_hit",
         "passer_player_id", "rusher_player_id", "penalty", "penalty_type", "penalty_team", "wp", "vegas_wp",
         "fixed_drive", "qtr", "game_seconds_remaining", "score_differential", "play_type", "qb_scramble", "qb_kneel",
         "qb_spike", "desc", "epa", "down", "ydstogo", "yardline_100", "interception", "fumble_lost"]


def load_pbp(cols=PCOLS):
    p = pd.concat([pd.read_parquet(os.path.join(RAW, f"pbp_{y}.parquet"), columns=cols) for y in Y], ignore_index=True)
    assert p.season.max() <= 2023 and p.season.min() >= 2009
    return p


def build(p=None, strict=None):
    """Returns (pbp, db): db = frozen S4 dropback universe with miss/band/diag plus extra columns."""
    p = load_pbp() if p is None else p
    strict = strict_conc_set() if strict is None else strict
    db = p[(p.qb_dropback == 1) & p.passer_player_id.notna()].sort_values(["game_id", "play_id"]).copy()
    vp = db.penalty_type.fillna("").str.contains(VP, case=False)
    db["pen_def_vp"] = (vp & (db.penalty_team == db.defteam)).astype(int)
    db["violent"] = ((db.sack == 1) | ((db.qb_hit == 1) & (db.pen_def_vp == 1))).astype(int)
    db["anyhit"] = ((db.sack == 1) | (db.qb_hit == 1) | (db.pen_def_vp == 1)).astype(int)
    db["quiet_hit"] = ((db.anyhit == 1) & (db.violent == 0)).astype(int)
    g = db.groupby(["game_id", "posteam"])
    db["n1"] = g.passer_player_id.shift(-1)
    db["n2"] = g.passer_player_id.shift(-2)
    db["d1"] = g.fixed_drive.shift(-1)
    db["next_pid"] = g.play_id.shift(-1)
    db["next2_pid"] = g.play_id.shift(-2)
    db["has2"] = db.n2.notna().astype(int)
    db["miss"] = ((db.passer_player_id != db.n1) & (db.passer_player_id != db.n2)).astype(int)
    db["drive_end"] = (db.d1 != db.fixed_drive).astype(int)
    lev = (db.wp - 0.5).abs()
    db["band"] = np.where(lev <= 0.2, "CLOSE", np.where(lev > 0.35, "DECIDED", "MID"))
    db["diag"] = [int(k in strict) for k in zip(db.passer_player_id, db.season, db.week)]
    db["lead"] = np.where(db.wp > 0.5, 1, 0)
    return p, db


def s4_frame(db):
    d = db[(db.has2 == 1) & (db.band != "MID")].copy()
    return d


def did(x, viol="violent", out="miss"):
    o = {}
    for b in ("CLOSE", "DECIDED"):
        for v in (0, 1):
            cc = x[(x.band == b) & (x[viol] == v)]
            o[(b, v)] = (cc[out].mean() if len(cc) else np.nan, len(cc), int(cc[out].sum()))
    e = (o["DECIDED", 1][0] - o["DECIDED", 0][0]) - (o["CLOSE", 1][0] - o["CLOSE", 0][0])
    var = sum(r * (1 - r) / n for r, n, _ in o.values() if n > 0)
    z = e / math.sqrt(var) if var > 0 else float("nan")
    return dict(did=e, z=z, p=pval(z), cells={k: (v[1], v[2]) for k, v in o.items()})


def cluster_ols(y, X, clusters):
    y = np.asarray(y, float); X = np.asarray(X, float)
    n, kx = X.shape
    XtX_inv = np.linalg.inv(X.T @ X)
    beta = XtX_inv @ X.T @ y
    u = y - X @ beta
    cl = pd.factorize(np.asarray(clusters))[0]
    G = cl.max() + 1
    S = np.zeros((G, kx))
    np.add.at(S, cl, X * u[:, None])
    c = (G / (G - 1)) * ((n - 1) / (n - kx))
    V = c * XtX_inv @ (S.T @ S) @ XtX_inv
    return beta, np.sqrt(np.diag(V)), G


def did_cl(x, viol="violent", out="miss", cl="game_id"):
    """DiD via saturated LPM, CR1 clustered by game; returns (est, se, p, G)."""
    v = x[viol].values.astype(float); dd = (x.band == "DECIDED").values.astype(float)
    X = np.column_stack([np.ones(len(x)), v, dd, v * dd])
    b, se, G = cluster_ols(x[out].values, X, x[cl].values)
    return b[3], se[3], pval(b[3] / se[3]), G
