"""common.py — shared code for explore_injmoment (see PLAN.md, written 2026-11-02T18:08:18Z).

EXPLORATORY. Seasons: non-QB 2016-2023, QB 2009-2023. Every loader generates file names from the season lists
(never globs) and asserts season <= 2023 after reading. Everything outside explore_injmoment/ is read-only.
cluster_ols is copied VERBATIM from allpos_extension/analysis/acommon.py (itself verbatim from audit/common.py);
verify_verbatim() checks the source text at run time.
"""
import os, re, math, ast, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "out")
WORK = os.path.join(OUT, "work")          # git-ignored (player ids)
PRIV = os.path.join(OUT, "private")       # git-ignored (names)
for d in (OUT, WORK, PRIV):
    os.makedirs(d, exist_ok=True)
RAW = os.path.join(ROOT, "data_raw", "nflverse")
APT = os.path.join(ROOT, "allpos_extension", "tables")
APRAW = os.path.join(ROOT, "allpos_extension", "data_raw")
PGV2 = os.path.join(ROOT, "allpos_extension", "sealed_v2", "cache", "analysis_POOLED_V2", "pg_dev.parquet")
FRAMES = os.path.join(ROOT, "explore_allplays", "out", "frames")
QB_SEASONS = list(range(2009, 2024))
NQ_SEASONS = list(range(2016, 2024))
assert max(QB_SEASONS) <= 2023 and max(NQ_SEASONS) <= 2023

TEAM_MAP = {"OAK": "LV", "SD": "LAC", "STL": "LA", "SL": "LA", "ARZ": "ARI", "HST": "HOU",
            "CLV": "CLE", "BLT": "BAL", "JAC": "JAX", "LAR": "LA"}
# frozen prereg regex and the build's loose companion (allpos_extension/build/apcommon.py)
PAT = re.compile(r"([A-Z]{2,3})-(\d+)-([A-Z]\.[A-Za-z'\-\. ]+?) was injured")
PAT_LOOSE = re.compile(r"([A-Z]{2,3})-(\d+)-([A-Za-z][^\s(]*?(?: [A-Z][A-Za-z'\-\.]*)?) was injured")
HEAD_RE = re.compile(r"concuss|\bhead\b|blow to the head|helmet", re.I)
STATUS_RE = re.compile(r"^\s*(?:during the play)?\.?\s*(He is Out|His return is (Questionable|Doubtful|Probable))", re.I)

ERAS = [("2009-10", 2009, 2010), ("2011-12", 2011, 2012), ("2013-15", 2013, 2015), ("2016-21", 2016, 2021),
        ("2022-23", 2022, 2023)]
GROUPS = ["CONC", "OTHER", "MINOR", "HEADOTHER"]
MODEL_GROUPS = ["CONC", "OTHER", "MINOR"]


def era_of(season):
    for lab, a, b in ERAS:
        if a <= season <= b:
            return lab
    raise ValueError(season)


def guard(df, lo, col="season"):
    df = df[(df[col] >= lo) & (df[col] <= 2023)].copy()
    assert len(df) and df[col].min() >= lo and df[col].max() <= 2023, "season guard failed"
    return df


def load_pbp(years, cols):
    for y in years:
        assert 2009 <= y <= 2023, "season outside 2009-2023 requested"
    fr = [pd.read_parquet(os.path.join(RAW, f"pbp_{y}.parquet"), columns=cols) for y in years]
    return guard(pd.concat(fr, ignore_index=True), min(years))


def band(wp):
    a = np.abs(np.asarray(wp, float) - 0.5)
    return np.where(np.isnan(a), None, np.where(a <= 0.20, "CLOSE", np.where(a > 0.35, "DECIDED", "MID")))


def elapsed(qtr, qsr):
    """(qtr-1)*900 + (900 - quarter seconds remaining) (PLAN §4)."""
    return (np.asarray(qtr, float) - 1) * 900 + (900 - np.asarray(qsr, float))


def clock_bin(qtr, el):
    qtr = np.asarray(qtr, float); el = np.asarray(el, float)
    b = np.clip(np.floor(el / 300), 0, 11)
    return np.where(qtr >= 5, 12, b).astype(int)


def pval(z):
    return math.erfc(abs(z) / math.sqrt(2)) if np.isfinite(z) else np.nan


# ---------------- verbatim from allpos_extension/analysis/acommon.py ----------------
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


def cluster_ols_V(y, X, clusters):
    """Same algebra as cluster_ols, returning the full CR1 covariance (needed for contrasts c'Vc).
    verify_verbatim() checks that its SEs equal cluster_ols's on test data."""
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
    return beta, V, G


def verify_verbatim():
    def src(path, name):
        s = open(path).read()
        for node in ast.parse(s).body:
            if isinstance(node, ast.FunctionDef) and node.name == name:
                return ast.get_source_segment(s, node)
        raise KeyError(name)
    a = src(os.path.join(ROOT, "allpos_extension", "analysis", "acommon.py"), "cluster_ols")
    b = src(os.path.abspath(__file__), "cluster_ols")
    assert a == b, "cluster_ols not verbatim"
    rng = np.random.default_rng(1)
    X = np.c_[np.ones(300), rng.normal(size=(300, 3))]; y = rng.normal(size=300); cl = rng.integers(0, 40, 300)
    _, se, _ = cluster_ols(y, X, cl); _, V, _ = cluster_ols_V(y, X, cl)
    assert np.allclose(se, np.sqrt(np.diag(V)), rtol=0, atol=1e-12)
    return True


def design(df, extra_fe=(), group_clock=False, ref_pos=None):
    """LPM design of PLAN §7. df needs: grp3 in MODEL_GROUPS, dec (0/1), cbin, posg (and era if 'era' in extra_fe).
    Returns X (ndarray), column names."""
    cols, names = [np.ones(len(df))], ["const"]
    conc = (df.grp3 == "CONC").values.astype(float); oth = (df.grp3 == "OTHER").values.astype(float)
    dec = df.dec.values.astype(float)
    for v, n in ((conc, "CONC"), (oth, "OTHER"), (dec, "DEC"), (conc * dec, "CONCxDEC"), (oth * dec, "OTHERxDEC")):
        cols.append(v); names.append(n)
    bins = sorted(df.cbin.unique())
    for b in bins[1:]:
        cols.append((df.cbin == b).values.astype(float)); names.append(f"bin{b}")
    if group_clock:
        for g, gv in (("CONC", conc), ("OTHER", oth)):
            for b in bins[1:]:
                col = gv * (df.cbin == b).values
                if col.sum() > 0:
                    cols.append(col); names.append(f"{g}xbin{b}")
    pos = sorted(df.posg.unique())
    if ref_pos is None:
        ref_pos = "QB" if "QB" in pos else pos[0]
    for p in pos:
        if p != ref_pos:
            cols.append((df.posg == p).values.astype(float)); names.append(f"pos{p}")
    for fe in extra_fe:
        lv = sorted(df[fe].unique())
        for l in lv[1:]:
            cols.append((df[fe] == l).values.astype(float)); names.append(f"{fe}{l}")
    X = np.column_stack(cols)
    keep = X.sum(0) > 0
    keep[0] = True
    return X[:, keep], [n for n, k in zip(names, keep) if k], [n for n, k in zip(names, keep) if not k]


def fit_theta(df, yname="ret", **kw):
    """Fit the PLAN §7 LPM; return dict with theta = b(OTHERxDEC) - b(CONCxDEC) and the group gaps (CLOSE - DECIDED)."""
    X, names, dropped = design(df, **kw)
    # drop exactly collinear columns (logged)
    r = np.linalg.matrix_rank(X)
    coll = []
    while r < X.shape[1]:
        for j in range(X.shape[1] - 1, 0, -1):
            Xj = np.delete(X, j, axis=1)
            if np.linalg.matrix_rank(Xj) == r and names[j] not in ("CONC", "OTHER", "DEC", "CONCxDEC", "OTHERxDEC"):
                coll.append(names[j]); X = Xj; names = names[:j] + names[j + 1:]
                break
        else:
            raise RuntimeError("rank deficiency in key columns")
        r = np.linalg.matrix_rank(X)
    beta, V, G = cluster_ols_V(df[yname].values, X, df.game_id.values)
    ix = {n: i for i, n in enumerate(names)}

    def contrast(w):
        c = np.zeros(len(names))
        for n, v in w.items():
            c[ix[n]] += v
        est = float(c @ beta); se = float(math.sqrt(c @ V @ c))
        z = est / se if se > 0 else np.nan
        return dict(est=est, se=se, lo=est - 1.96 * se, hi=est + 1.96 * se, p=pval(z))
    out = dict(n=len(df), G=int(G), k=X.shape[1], dropped=dropped + coll,
               theta=contrast({"OTHERxDEC": 1, "CONCxDEC": -1}),
               theta_minor=contrast({"CONCxDEC": -1}),
               gap_conc=contrast({"CONCxDEC": -1, "DEC": -1}),
               gap_other=contrast({"OTHERxDEC": -1, "DEC": -1}),
               gap_minor=contrast({"DEC": -1}))
    return out


def verdict(p):
    if not np.isfinite(p):
        return "n/a"
    return "Supported" if p < 0.05 else ("Suggestive" if p < 0.10 else "Not detected")


def tee(path):
    class T:
        def __init__(self, f): self.f = open(f, "w"); self.o = sys.stdout
        def write(self, s): self.o.write(s); self.f.write(s)
        def flush(self): self.o.flush(); self.f.flush()
    sys.stdout = T(path)
