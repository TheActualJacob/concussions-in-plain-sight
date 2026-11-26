"""stcommon_cr1.py — copy of explore_timing/tcommon.py (itself VERBATIM copies) from allpos_extension/analysis/acommon.py (pval, cluster_ols, cr1_cells,
did_cells), so the timing check imports nothing from the pipeline (and writes nothing outside explore_timing/).
cr1_cells_V is the one addition: cr1_cells returning the full covariance matrix (same arithmetic)."""
import math
import numpy as np, pandas as pd

D2 = np.array([[1, v, b, v * b] for b in (0, 1) for v in (0, 1)], float)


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


def cr1_cells_V(cell, y, cl, D):
    """As cr1_cells, but returns (beta, V, G)."""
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
    return beta, V, G
