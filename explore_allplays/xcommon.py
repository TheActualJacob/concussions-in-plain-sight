"""xcommon.py — shared code for the EXPLORATORY all-QB-plays analysis (see PRESPEC.md).

Frozen statistical code: e1() and e2b() are copied VERBATIM from cfb_extension/prereg_cfb/stats_frozen.py,
and e1_season_fe() / e2b_ddd() VERBATIM from cfb_extension/prereg_cfb/final_run_cfb.py. verify_frozen_copies()
diff-checks the source text at run time. e1_minside() is e1() with the literal 3 parameterized (PRESPEC §0);
assert_minside_equivalence() checks it equals e1() at min_side=3.

NFL: seasons 2009-2023 ONLY. Every NFL loader filters and asserts.
"""
import os, re, math, inspect, ast
import numpy as np, pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XDIR = os.path.join(ROOT, "explore_allplays")
OUT = os.path.join(XDIR, "out")
FRAMES = os.path.join(OUT, "frames")
TAB = os.path.join(ROOT, "tables")
NFLRAW = os.path.join(ROOT, "data_raw", "nflverse")
CFBDIR = os.path.join(ROOT, "cfb_extension")
CFBCACHE = os.path.join(CFBDIR, "cache")
NFL_SEASONS = list(range(2009, 2024))
CFB_SEASONS = list(range(2014, 2026))
assert max(NFL_SEASONS) <= 2023
os.makedirs(FRAMES, exist_ok=True)


def nfl_guard(df, col="season"):
    df = df[df[col].isin(NFL_SEASONS)].copy()
    assert df[col].max() <= 2023 and df[col].min() >= 2009, "NFL data outside 2009-2023"
    return df


def pval(z):
    return math.erfc(abs(z) / math.sqrt(2))


# ============ FROZEN CODE: verbatim copy of stats_frozen.py e1() and e2b() ============
def e1(dbx, gx):
    ginfo = gx.set_index(["game_id", "passer_player_id"])["diag"]
    deltas = {1: [], 0: []}
    for (gid, qb), plays in dbx.groupby(["game_id", "passer_player_id"]):
        plays = plays.sort_values("qb_db_idx")
        viol = plays[plays["violent"] == 1]
        if not len(viol):
            continue
        ev = viol.iloc[0]
        pre = plays[plays["qb_db_idx"] < ev["qb_db_idx"]]
        post = plays[plays["qb_db_idx"] > ev["qb_db_idx"]]
        if len(pre) < 3 or len(post) < 3:
            continue
        try:
            d = ginfo.loc[(gid, qb)]
        except KeyError:
            continue
        if isinstance(d, pd.Series):
            d = d.iloc[0]
        deltas[int(d)].append(post["qb_epa"].mean() - pre["qb_epa"].mean())
    xa, xb = pd.Series(deltas[1], dtype=float), pd.Series(deltas[0], dtype=float)
    if len(xa) < 2:
        return dict(diff=np.nan, n_diag=len(xa), z=np.nan, p=np.nan)
    se = math.sqrt(xa.var() / len(xa) + xb.var() / len(xb))
    z = (xa.mean() - xb.mean()) / se
    return dict(diff=xa.mean() - xb.mean(), n_diag=len(xa), z=z, p=math.erfc(abs(z) / math.sqrt(2)))

def e2b(dbx, gx, diag_only, q13=False):
    d2 = dbx.sort_values(["game_id", "posteam", "team_db_idx"]).copy()
    grp = d2.groupby(["game_id", "posteam"])["passer_player_id"]
    d2["next1"], d2["next2"] = grp.shift(-1), grp.shift(-2)
    d2 = d2[d2["next2"].notna()]
    d2["miss"] = ((d2["passer_player_id"] != d2["next1"]) & (d2["passer_player_id"] != d2["next2"])).astype(int)
    lev = (d2["wp"] - 0.5).abs()
    d2["band"] = np.where(lev <= 0.20, "CLOSE", np.where(lev > 0.35, "DECIDED", "MID"))
    d2 = d2[d2["band"] != "MID"]
    dg = gx.set_index(["game_id", "passer_player_id"])["diag"]
    key = list(zip(d2["game_id"], d2["passer_player_id"]))
    d2["diag"] = [int(dg.get(k, 0)) if not isinstance(dg.get(k, 0), pd.Series) else int(dg.get(k, 0).iloc[0]) for k in key]
    if diag_only:
        d2 = d2[d2["diag"] == 1]
    if q13:
        d2 = d2[d2["qtr"] <= 3]
    out = {}
    for b in ("CLOSE", "DECIDED"):
        for v in (0, 1):
            c = d2[(d2["band"] == b) & (d2["violent"] == v)]
            out[(b, v)] = (c["miss"].mean() if len(c) else np.nan, len(c))
    if any(n == 0 for _, n in out.values()):
        return dict(did=np.nan, z=np.nan, p=np.nan, cells={k: v[1] for k, v in out.items()})
    did = (out[("DECIDED", 1)][0] - out[("DECIDED", 0)][0]) - (out[("CLOSE", 1)][0] - out[("CLOSE", 0)][0])
    var = sum(p * (1 - p) / n for p, n in out.values() if n > 0 and not math.isnan(p))
    z = did / math.sqrt(var)
    return dict(did=did, z=z, p=math.erfc(abs(z) / math.sqrt(2)), cells={k: v[1] for k, v in out.items()})
# ============ END FROZEN e1/e2b ============


# ============ FROZEN CODE: verbatim copy of final_run_cfb.py e1_season_fe() and e2b_ddd() ============
def e1_season_fe(dbx, gx):
    """C3-FE: game-level E1 deltas regressed on diag + season fixed effects (OLS, HC1 SE).
    Deltas built exactly as in e1(): first violent event, >=3 dropbacks each side, event play excluded."""
    ginfo = gx.set_index(["game_id", "passer_player_id"])[["diag", "season"]]
    rows = []
    for (gid, qb), plays in dbx.groupby(["game_id", "passer_player_id"]):
        plays = plays.sort_values("qb_db_idx")
        viol = plays[plays["violent"] == 1]
        if not len(viol): continue
        ev = viol.iloc[0]
        pre, post = plays[plays.qb_db_idx < ev.qb_db_idx], plays[plays.qb_db_idx > ev.qb_db_idx]
        if len(pre) < 3 or len(post) < 3 or (gid, qb) not in ginfo.index: continue
        row = ginfo.loc[(gid, qb)]
        if isinstance(row, pd.DataFrame):   # same duplicate-key guard as e1()
            row = row.iloc[0]
        d, s = row["diag"], row["season"]
        rows.append((post.qb_epa.mean() - pre.qb_epa.mean(), int(d), int(s)))
    r = pd.DataFrame(rows, columns=["delta", "diag", "season"])
    X = pd.get_dummies(r.season, prefix="s", drop_first=True, dtype=float)
    X.insert(0, "diag", r.diag.astype(float)); X.insert(0, "const", 1.0)
    X, y = X.values, r.delta.values
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    e = y - X @ beta
    n, k = X.shape
    XtXi = np.linalg.inv(X.T @ X)
    V = XtXi @ (X.T * e**2) @ X @ XtXi * n / (n - k)
    b, se = beta[1], math.sqrt(V[1, 1])
    return dict(diff=b, se=se, z=b / se, p=math.erfc(abs(b / se) / math.sqrt(2)), n_diag=int(r.diag.sum()))

def e2b_ddd(dbx, gx):
    """C4-DDD: diagnosed-game DiD minus the same DiD in undiagnosed games (both via the frozen e2b),
    removing the population garbage-time removal pattern that CFB shows and the NFL did not."""
    a = e2b(dbx, gx, diag_only=True)
    gu = gx.copy(); gu["diag"] = 1 - gu["diag"]
    b = e2b(dbx, gu, diag_only=True)
    d = a["did"] - b["did"]
    se = math.sqrt((a["did"] / a["z"]) ** 2 + (b["did"] / b["z"]) ** 2)
    return dict(did=d, z=d / se, p=math.erfc(abs(d / se) / math.sqrt(2)), base=b["did"])
# ============ END FROZEN e1_season_fe/e2b_ddd ============


def e1_minside(dbx, gx, min_side):
    """e1() verbatim, with the literal 3 replaced by min_side (PRESPEC §0). Returns e1's dict plus n_stay."""
    ginfo = gx.set_index(["game_id", "passer_player_id"])["diag"]
    deltas = {1: [], 0: []}
    for (gid, qb), plays in dbx.groupby(["game_id", "passer_player_id"]):
        plays = plays.sort_values("qb_db_idx")
        viol = plays[plays["violent"] == 1]
        if not len(viol):
            continue
        ev = viol.iloc[0]
        pre = plays[plays["qb_db_idx"] < ev["qb_db_idx"]]
        post = plays[plays["qb_db_idx"] > ev["qb_db_idx"]]
        if len(pre) < min_side or len(post) < min_side:
            continue
        try:
            d = ginfo.loc[(gid, qb)]
        except KeyError:
            continue
        if isinstance(d, pd.Series):
            d = d.iloc[0]
        deltas[int(d)].append(post["qb_epa"].mean() - pre["qb_epa"].mean())
    xa, xb = pd.Series(deltas[1], dtype=float), pd.Series(deltas[0], dtype=float)
    if len(xa) < 2:
        return dict(diff=np.nan, n_diag=len(xa), z=np.nan, p=np.nan, n_stay=len(xb))
    se = math.sqrt(xa.var() / len(xa) + xb.var() / len(xb))
    z = (xa.mean() - xb.mean()) / se
    return dict(diff=xa.mean() - xb.mean(), n_diag=len(xa), z=z, p=math.erfc(abs(z) / math.sqrt(2)), n_stay=len(xb))


def _func_src(path, name):
    src = open(path).read()
    tree = ast.parse(src)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return ast.get_source_segment(src, node)
    raise KeyError(name)


def verify_frozen_copies():
    """Diff-check the verbatim copies against their frozen source files."""
    me = os.path.abspath(__file__)
    sf = os.path.join(CFBDIR, "prereg_cfb", "stats_frozen.py")
    fr = os.path.join(CFBDIR, "prereg_cfb", "final_run_cfb.py")
    for path, name in [(sf, "e1"), (sf, "e2b"), (fr, "e1_season_fe"), (fr, "e2b_ddd")]:
        assert _func_src(path, name) == _func_src(me, name), f"{name} is not a verbatim copy"
    # e1_minside must differ from e1 only by the min_side parameterization (and the n_stay return field)
    a = _func_src(me, "e1").replace("def e1(dbx, gx):", "").replace("< 3", "< min_side")
    b = _func_src(me, "e1_minside")
    b = b.split('"""', 2)[2]  # drop signature + docstring
    b = b.replace(", n_stay=len(xb))", ")")
    assert a.strip() == b.strip(), "e1_minside deviates from e1 beyond the min_side parameter"
    return True


def assert_minside_equivalence(dbx, gx):
    a, b = e1(dbx, gx), e1_minside(dbx, gx, 3)
    for k in ("diff", "n_diag", "z", "p"):
        assert (a[k] == b[k]) or (isinstance(a[k], float) and math.isnan(a[k]) and math.isnan(b[k])), (k, a[k], b[k])


def with_diag(gx, col):
    gx = gx.copy(); gx["diag"] = gx[col]; return gx


def set_violent(frame, col):
    f = frame.copy(); f["violent"] = f[col].astype(int); return f


def component_frame(frame, keep_mask):
    """Anchor row (first violent of the QB-game in `frame`) + rows matching keep_mask (PRESPEC §1.5)."""
    f = frame.sort_values(["game_id", "passer_player_id", "qb_db_idx"])
    first = f[f["violent"] == 1].drop_duplicates(["game_id", "passer_player_id"])
    anchor_ix = set(first.index)
    keep = keep_mask.reindex(f.index).fillna(False).values | f.index.isin(anchor_ix)
    out = f[keep].copy()
    # non-anchor violent rows of the kept type cannot precede the anchor (it is the first violent play),
    # but zero them so e1 can only ever pick the all-plays anchor
    out.loc[~out.index.isin(anchor_ix), "violent"] = 0
    return out


# ---------------- lower-body QB episodes (copied from audit/common.py::lower_body_sets; DEV only) ----------------
LOW = "nkle|nee|amstring|roin|alf|uadric|oot |oot$|oe"   # experiments/e3_power.py

def lower_body_strict_set():
    files = [os.path.join(NFLRAW, f"injuries_{y}.parquet") for y in NFL_SEASONS]
    inj = nfl_guard(pd.concat([pd.read_parquet(f) for f in files], ignore_index=True))
    is_low = (inj["report_primary_injury"].str.contains(LOW, na=False, regex=True)
              & ~inj["report_primary_injury"].str.contains("oncussion", na=False))
    low = inj[is_low].sort_values(["gsis_id", "season", "week"]).copy()
    low["gap"] = low.groupby(["gsis_id", "season"])["week"].diff().fillna(99)
    low["ep"] = (low["gap"] > 2).cumsum()
    lowep = low.groupby("ep").agg(gsis_id=("gsis_id", "first"), season=("season", "first"),
                                  start_week=("week", "first"), position=("position", "first"))
    lq = lowep[lowep["position"] == "QB"]
    return set((r.gsis_id, r.season, r.start_week - 1) for r in lq.itertuples())


def nfl_strict_set():
    ep = nfl_guard(pd.read_parquet(os.path.join(TAB, "conc_episodes.parquet")))
    qb = ep[ep["position"] == "QB"]
    return set((r.gsis_id, r.season, r.start_week - 1) for r in qb.itertuples())


def fmt_e1(r):
    return f"{r['diff']:+.4f} (n_diag={r['n_diag']})  z={r['z']:.2f}  p~{r['p']:.4f}"


def fmt_did(r):
    return f"{r['did']:+.4f}  z={r['z']:.2f}  p~{r['p']:.4f}  cells={r.get('cells')}"


def clock_to_sec(s):
    try:
        m, ss = str(s).strip().split(":")
        return int(m) * 60 + int(ss)
    except Exception:
        return np.nan
