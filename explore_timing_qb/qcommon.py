"""qcommon.py — pval, cr1_cells, cr1_cells_V copied VERBATIM from explore_timing/tcommon.py (themselves verbatim
from allpos_extension/analysis/acommon.py), so explore_timing_qb imports nothing that could write elsewhere."""
import math
import numpy as np, pandas as pd

def pval(z):
    return math.erfc(abs(z) / math.sqrt(2)) if np.isfinite(z) else np.nan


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
