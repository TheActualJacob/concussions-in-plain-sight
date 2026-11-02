"""acommon.py — shared code for the all-positions DEV analysis (spec: allpos_extension/PRESPEC.md, commit aaa2329).

Hard boundaries (PRESPEC §0-§1):
  * play-level seasons 2016-2023, game-level 2013-2023; every loader filters at read time and asserts;
  * every statistic uses DEV games only (sha256 split, §1); scripts call assert_dev();
  * read-only inputs: allpos_extension/tables, data_raw (2016-2023 pbp only, for desc / penalty player).
Ported logic:
  * removal/band construction and the 2x2 cell DiD + independent z: prereg/final_run.py::e2b;
  * cluster_ols: verbatim from audit/common.py (row-level; used to validate the cell-aggregated CR1 below);
  * a2 time-aligned band-path permutation: audit/a2_inference_s4_dev.py, vectorised as explore_otherinj/y2_stats.py;
  * categories / precedence / triple differences: explore_otherinj/PRESPEC.md.
"""
import os, re, math, hashlib, json
import numpy as np, pandas as pd

AN = os.path.dirname(os.path.abspath(__file__))
AP = os.path.dirname(AN)
ROOT = os.path.dirname(AP)
TAB = os.path.join(AP, "tables")
RAW = os.path.join(ROOT, "data_raw", "nflverse")
RAW_AP = os.path.join(AP, "data_raw")
OUT = os.path.join(AN, "out")
CACHE = os.path.join(OUT, "cache")
os.makedirs(CACHE, exist_ok=True)

PLAY_SEASONS = list(range(2016, 2024))
GAME_SEASONS = list(range(2013, 2024))
assert max(PLAY_SEASONS) <= 2023 and max(GAME_SEASONS) <= 2023
SEED = 20261102
B_PERM = 5000

# ---------------- position groups (PRESPEC §2) ----------------
GROUP_OF = {**{p: "SKILL" for p in ["RB", "WR", "TE", "FB"]},
            **{p: "OL" for p in ["T", "G", "C", "OL"]},
            **{p: "FRONT" for p in ["DE", "DT", "NT", "DL", "LB", "ILB", "OLB", "MLB"]},
            **{p: "DB" for p in ["CB", "S", "FS", "SS", "DB"]}}
G3 = ["SKILL", "FRONT", "DB"]
G4 = ["SKILL", "OL", "FRONT", "DB"]

# ---------------- violent-play regex (PRESPEC §3) ----------------
PF_RE = re.compile(r"roughing the passer|roughing the kicker|unnecessary roughness|lowering the head|face ?mask|"
                   r"horse collar|crackback|blindside", re.I)

# frozen prereg regex (prereg/final_run.py PAT) and the build's loose companion (build/apcommon.py PAT_LOOSE)
PAT = re.compile(r"([A-Z]{2,3})-(\d+)-([A-Z]\.[A-Za-z'\-\. ]+?) was injured")
PAT_LOOSE = re.compile(r"([A-Z]{2,3})-(\d+)-([A-Za-z][^\s(]*?(?: [A-Z][A-Za-z'\-\.]*)?) was injured")
TEAM_MAP = {"OAK": "LV", "SD": "LAC", "STL": "LA", "SL": "LA", "ARZ": "ARI", "HST": "HOU",
            "CLV": "CLE", "BLT": "BAL", "JAC": "JAX", "LAR": "LA"}


def guard(df, lo, hi=2023, col="season"):
    df = df[(df[col] >= lo) & (df[col] <= hi)].copy()
    assert len(df) and df[col].min() >= lo and df[col].max() <= 2023, "season guard failed"
    return df


def sealed(gid):
    """PRESPEC §1: SEALED iff int(sha256(game_id))%10 < 3."""
    return int(hashlib.sha256(gid.encode()).hexdigest(), 16) % 10 < 3


def load_split():
    sp = pd.read_csv(os.path.join(OUT, "split.csv"))
    return set(sp.loc[sp.split == "DEV", "game_id"]), set(sp.loc[sp.split == "SEALED", "game_id"])


def assert_dev(game_ids, dev):
    g = pd.unique(np.asarray(game_ids, dtype=object))
    bad = [x for x in g if x not in dev]
    assert not bad, f"non-DEV games in a DEV computation: {len(bad)}"
    assert all(not sealed(x) for x in g[:2000]), "hash check failed"
    return True


def pval(z):
    return math.erfc(abs(z) / math.sqrt(2)) if np.isfinite(z) else np.nan


# ---------------- verbatim from audit/common.py ----------------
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
# ---------------- end verbatim ----------------


# Saturated designs. Cells index: 2x2 -> b*2+v ; 2x2x2 -> h*4 + b*2 + v  (b = DECIDED, v = violent/label, h = group)
D2 = np.array([[1, v, b, v * b] for b in (0, 1) for v in (0, 1)], float)
D3 = np.array([[1, v, b, h, v * b, v * h, b * h, v * b * h] for h in (0, 1) for b in (0, 1) for v in (0, 1)], float)


def cr1_cells(cell, y, cl, D):
    """CR1 OLS of y on the saturated design D (rows = cells), computed from per-(cluster, cell) sums.
    Algebraically identical to cluster_ols on the row-level design (checked in a3_checks.py)."""
    cell = np.asarray(cell, np.int64); y = np.asarray(y, float)
    C, k = D.shape
    n_c = np.bincount(cell, minlength=C).astype(float)
    y_c = np.bincount(cell, weights=y, minlength=C)
    XtX = (D.T * n_c) @ D
    inv = np.linalg.inv(XtX)
    beta = inv @ (D.T @ y_c)
    fit = D @ beta
    clc = pd.factorize(np.asarray(cl))[0].astype(np.int64)
    G = int(clc.max()) + 1
    idx = clc * C + cell
    n_gc = np.bincount(idx, minlength=G * C).reshape(G, C)
    y_gc = np.bincount(idx, weights=y, minlength=G * C).reshape(G, C)
    S = (y_gc - n_gc * fit) @ D
    meat = S.T @ S
    n = len(y)
    c = (G / (G - 1)) * ((n - 1) / (n - k))
    V = c * inv @ meat @ inv
    return beta, np.sqrt(np.diag(V)), G


def did_cells(b, v, y):
    """e2b 2x2 cell DiD (DECIDED-CLOSE) x (v1-v0) with e2b's independent variance. b,v,y 0/1 arrays."""
    out = {}
    for bb in (0, 1):
        for vv in (0, 1):
            m = (b == bb) & (v == vv)
            n = int(m.sum())
            out[(bb, vv)] = (y[m].mean() if n else np.nan, n)
    if any(n == 0 for _, n in out.values()):
        return dict(did=np.nan, se=np.nan, z=np.nan, p=np.nan, cells={k: x[1] for k, x in out.items()},
                    rates={k: x[0] for k, x in out.items()})
    did = (out[(1, 1)][0] - out[(1, 0)][0]) - (out[(0, 1)][0] - out[(0, 0)][0])
    var = sum(p * (1 - p) / n for p, n in out.values())
    se = math.sqrt(var)
    z = did / se if se > 0 else np.nan
    return dict(did=did, se=se, z=z, p=pval(z), cells={k: x[1] for k, x in out.items()},
                rates={k: x[0] for k, x in out.items()})


def did_from_counts(c):
    """c: (..., 8) counts ordered [b][v][miss] -> DiD; nan if any cell empty (vectorised, as y2_stats)."""
    c = np.asarray(c, float)
    c = c.reshape(c.shape[:-1] + (2, 2, 2))
    n = c.sum(-1)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = c[..., 1] / n
    d = (r[..., 1, 1] - r[..., 1, 0]) - (r[..., 0, 1] - r[..., 0, 0])
    return np.where((n == 0).any(axis=(-1, -2)), np.nan, d)


def label(p_ind, p_cl, p_perm):
    ps = [p_ind, p_cl, p_perm]
    ps = [p for p in ps if p is not None and np.isfinite(p)]
    if len(ps) == 3 and all(p < 0.05 for p in ps):
        return "supported"
    if sum(p < 0.10 for p in ps) >= 2 or sum(p < 0.05 for p in ps) >= 1:
        return "suggestive"
    return "not detected"


def save_json(obj, name):
    with open(os.path.join(CACHE, name), "w") as f:
        json.dump(obj, f)


def load_json(name):
    p = os.path.join(CACHE, name)
    if os.path.exists(p):
        with open(p) as f:
            return json.load(f)
    return None


def tee(path):
    import sys
    class T:
        def __init__(self, f): self.f = open(f, "w"); self.o = sys.stdout
        def write(self, s): self.o.write(s); self.f.write(s)
        def flush(self): self.o.flush(); self.f.flush()
    sys.stdout = T(path)


# ---------------- player-game labels (PRESPEC §2) ----------------
CAT_ANY = ["headother_any", "lower_any", "upper_any", "torso_any", "residual_any"]
CAT_PRIM = ["headother", "lower", "upper", "torso", "residual"]
EP_CAT = {"HEAD-OTHER": "headother", "LOWER": "lower", "UPPER": "upper", "TORSO": "torso", "RESIDUAL": "residual"}


def episode_positions():
    """(gsis_id, season, attr_week_strict) -> listed position at the episode's first row.
    Priority: HEAD, then anyfield HEAD-OTHER/LOWER/UPPER/TORSO/RESIDUAL, then the same under primary."""
    ep = pd.read_parquet(os.path.join(TAB, "injury_episodes.parquet"),
                         columns=["spec", "category", "gsis_id", "position", "season", "attr_week_strict"])
    ep = guard(ep, 2009)
    order = [("anyfield", "HEAD")] + [("anyfield", c) for c in EP_CAT] + [("primary", c) for c in EP_CAT]
    pos = {}
    for spec, cat in order:
        e = ep[(ep.spec == spec) & (ep.category == cat)]
        for k, p in zip(zip(e.gsis_id, e.season, e.attr_week_strict), e.position):
            pos.setdefault(k, p)
    return pos


def dq_set(seasons):
    """(game_id, gsis_id) with the player's own Disqualification/Ejection in raw pbp (any play of the game)."""
    out = set()
    for y in seasons:
        assert 2016 <= y <= 2023
        p = pd.read_parquet(os.path.join(RAW, f"pbp_{y}.parquet"), columns=["game_id", "season", "penalty_type", "penalty_player_id"])
        p = guard(p, 2016)
        m = p.penalty_type.fillna("").str.contains("Disqualification|Ejection", case=False) & p.penalty_player_id.notna()
        out |= set(zip(p.game_id[m], p.penalty_player_id[m]))
    return out


def load_pg(lo=2016, games=None):
    """player_games (lo..2023) with group, labels, regular share. games: restrict to this set of game_ids."""
    cols = ["game_id", "season", "week", "season_type", "team", "gsis_id", "position", "in_part", "in_snaps",
            "offense_pct", "defense_pct", "offense_pct_prev4", "defense_pct_prev4", "prev4_n", "part_side",
            "part_started", "team_side_plays_after_last_part", "team_side_plays_after_last_all",
            "team_side_plays_part", "newep_next_head", "newep_bye_head"] + \
           [f"newep_next_{c}" for c in CAT_ANY + CAT_PRIM]
    pg = guard(pd.read_parquet(os.path.join(TAB, "player_games.parquet"), columns=cols), lo)
    if games is not None:
        pg = pg[pg.game_id.isin(games)].copy()
    for c in ["game_id", "team", "gsis_id", "position", "part_side", "season_type"]:
        pg[c] = pg[c].astype(str).replace({"None": None, "nan": None, "<NA>": None})
    pg = pg[pg.gsis_id.notna()].copy()
    for c in [c for c in pg.columns if c.startswith("newep_")]:
        pg[c] = pg[c].fillna(False).astype(bool)
    pg = pg.rename(columns={f"newep_next_{c}": c for c in CAT_ANY + CAT_PRIM})
    pg = pg.rename(columns={"newep_next_head": "conc", "newep_bye_head": "concbye"})
    epos = episode_positions()
    key = list(zip(pg.gsis_id, pg.season, pg.week))
    injured_any = pg.conc | pg[CAT_ANY].any(axis=1) | pg[CAT_PRIM].any(axis=1)
    pos = np.array([epos.get(k) if inj else None for k, inj in zip(key, injured_any)], dtype=object)
    pg["pos_src"] = np.where(pd.notna(pos), "episode", "roster")
    pg["pos_used"] = np.where(pd.notna(pos), pos, pg.position.values)
    pg["grp"] = pg.pos_used.map(GROUP_OF).fillna("EXCL")
    pg["in_part"] = pg.in_part.fillna(False).astype(bool)
    pg["part_started"] = pg.part_started.fillna(False).astype(bool)
    pg["prev4_n"] = pg.prev4_n.fillna(0)
    pg["share4"] = np.where(pg.part_side == "O", pg.offense_pct_prev4,
                            np.where(pg.part_side == "D", pg.defense_pct_prev4, np.nan)).astype(float)
    pg["post"] = pg.season_type == "POST"
    pg["uninj"] = ~pg.conc & ~pg[CAT_ANY].any(axis=1)                    # anyfield, PRESPEC §2
    pg["nonhead_any"] = ~pg.conc & ~pg.headother_any & pg[["lower_any", "upper_any", "torso_any", "residual_any"]].any(axis=1)
    pg["nonhead_prim"] = ~pg.conc & ~pg.headother & pg[["lower", "upper", "torso", "residual"]].any(axis=1)
    return pg


def is_regular(pg, cut=0.80):
    return pg.part_started & (pg.prev4_n >= 2) & (pg.share4 >= cut)
