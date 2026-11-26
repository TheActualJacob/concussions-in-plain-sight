"""Shared helpers for the robustness audit. DEV WINDOW ONLY (2009-2023).
Every loader filters to DEV at read time; nothing here can touch 2024-25.
Definitions are ported verbatim from prereg/final_run.py unless noted."""
import os, re, math, glob
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAB = os.path.join(HERE, "tables")
RAW = os.path.join(HERE, "data_raw", "nflverse")
OUT = os.path.join(HERE, "audit", "out")
DEV = list(range(2009, 2024))
os.makedirs(OUT, exist_ok=True)

PAT = re.compile(r"([A-Z]{2,3})-(\d+)-([A-Z]\.[A-Za-z'\-\. ]+?) was injured")
LOW = "nkle|nee|amstring|roin|alf|uadric|oot |oot$|oe"   # experiments/e3_power.py

def pval(z):
    return math.erfc(abs(z) / math.sqrt(2))

def load_tables():
    """Frozen tables/, filtered to DEV. Returns db, g (with strict 'diag'), qb_ep."""
    db = pd.read_parquet(os.path.join(TAB, "qb_dropbacks.parquet"))
    g = pd.read_parquet(os.path.join(TAB, "qb_games.parquet"))
    ep = pd.read_parquet(os.path.join(TAB, "conc_episodes.parquet"))
    db = db[db["season"].isin(DEV)].copy()
    g = g[g["season"].isin(DEV)].copy()
    ep = ep[ep["season"].isin(DEV)].copy()
    qb_ep = ep[ep["position"] == "QB"]
    strict = strict_set(qb_ep)
    g["diag"] = [int(k in strict) for k in zip(g["passer_player_id"], g["season"], g["week"])]
    return db, g, qb_ep

def strict_set(qb_ep):
    return set((r.gsis_id, r.season, r.start_week - 1) for r in qb_ep.itertuples())

def load_raw_pbp(cols=None):
    files = [os.path.join(RAW, f"pbp_{y}.parquet") for y in DEV]
    df = pd.concat([pd.read_parquet(f, columns=cols) for f in files], ignore_index=True)
    return df[df["season"].isin(DEV)].copy()

def load_raw_injuries():
    files = [os.path.join(RAW, f"injuries_{y}.parquet") for y in DEV]
    inj = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    return inj[inj["season"].isin(DEV)].copy()

# ---------------- S3 (E1) ----------------
def e1_deltas(dbx, labels, min_side=3, idx_col="qb_db_idx", qb_col="passer_player_id",
              epa_col="qb_epa", viol_col="violent"):
    """labels: dict (game_id, qb) -> group string. Returns DataFrame of first-event deltas."""
    rows = []
    for (gid, qb), plays in dbx.groupby(["game_id", qb_col]):
        plays = plays.sort_values(idx_col)
        viol = plays[plays[viol_col] == 1]
        if not len(viol):
            continue
        ev = viol.iloc[0]
        pre = plays[plays[idx_col] < ev[idx_col]]
        post = plays[plays[idx_col] > ev[idx_col]]
        if len(pre) < min_side or len(post) < min_side:
            continue
        grp = labels.get((gid, qb))
        if grp is None:
            continue
        rows.append(dict(game_id=gid, qb=qb, group=grp,
                         delta=post[epa_col].mean() - pre[epa_col].mean()))
    return pd.DataFrame(rows)

def diff_test(res, a, b="STAY"):
    xa, xb = res[res["group"] == a]["delta"].dropna(), res[res["group"] == b]["delta"].dropna()
    if len(xa) < 2:
        return dict(diff=np.nan, n=len(xa), z=np.nan, p=np.nan)
    se = math.sqrt(xa.var() / len(xa) + xb.var() / len(xb))
    z = (xa.mean() - xb.mean()) / se
    return dict(diff=xa.mean() - xb.mean(), n=len(xa), z=z, p=pval(z))

# ---------------- S4 (E2b) ----------------
def removal_frame(dbx, k=2, rest_of_game=False):
    """Play-level frame with miss outcome. k = number of following team dropbacks
    the QB must be absent from (prereg k=2). rest_of_game: QB never passes again."""
    d2 = dbx.sort_values(["game_id", "posteam", "team_db_idx"]).copy()
    grp = d2.groupby(["game_id", "posteam"])["passer_player_id"]
    if rest_of_game:
        d2["nextk"] = grp.shift(-k)          # still require k following dropbacks
        d2 = d2[d2["nextk"].notna()].copy()
        last_idx = d2.groupby(["game_id", "posteam", "passer_player_id"])["team_db_idx"].transform("max")
        # recompute against the full frame so "last" is the QB's true last dropback
        full_last = (dbx.groupby(["game_id", "posteam", "passer_player_id"])["team_db_idx"].max()
                     .rename("qb_last"))
        d2 = d2.merge(full_last, left_on=["game_id", "posteam", "passer_player_id"], right_index=True)
        d2["miss"] = (d2["team_db_idx"] == d2["qb_last"]).astype(int)
    else:
        nx = [grp.shift(-j) for j in range(1, k + 1)]
        d2 = d2[nx[-1].loc[d2.index].notna()].copy()
        miss = np.ones(len(d2), dtype=bool)
        for s in nx:
            miss &= (d2["passer_player_id"].values != s.loc[d2.index].values)
        d2["miss"] = miss.astype(int)
    return d2

def band(lev, close=0.20, decided=0.35):
    return np.where(lev <= close, "CLOSE", np.where(lev > decided, "DECIDED", "MID"))

def did_cells(d2):
    out = {}
    for b in ("CLOSE", "DECIDED"):
        for v in (0, 1):
            c = d2[(d2["band"] == b) & (d2["violent"] == v)]
            out[(b, v)] = (c["miss"].mean() if len(c) else np.nan, len(c))
    if any(n == 0 for _, n in out.values()):
        return dict(did=np.nan, se=np.nan, z=np.nan, p=np.nan, cells={k: v[1] for k, v in out.items()})
    did = (out[("DECIDED", 1)][0] - out[("DECIDED", 0)][0]) - (out[("CLOSE", 1)][0] - out[("CLOSE", 0)][0])
    var = sum(p * (1 - p) / n for p, n in out.values())
    se = math.sqrt(var)
    z = did / se if se > 0 else np.nan
    return dict(did=did, se=se, z=z, p=pval(z), cells={k: v[1] for k, v in out.items()},
                rates={k: v[0] for k, v in out.items()})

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

# ---------------- raw-pbp helpers (DEV only) ----------------
RAWCOLS = ["game_id", "season", "week", "season_type", "play_id", "posteam", "defteam", "home_team", "away_team",
           "play_type", "desc", "qtr", "time", "game_seconds_remaining", "drive",
           "passer_player_id", "passer_player_name", "passer_id", "passer", "passer_jersey_number",
           "rusher_player_id", "rusher_player_name", "rusher_id", "rusher", "rusher_jersey_number",
           "qb_kneel", "qb_spike", "qb_scramble", "qb_dropback", "pass_attempt", "sack", "qb_hit",
           "penalty", "penalty_type", "penalty_team", "epa", "qb_epa", "wp", "vegas_wp", "timeout", "timeout_team"]

def diag_games(g, qb_ep):
    """The DEV diagnosed QB-games (strict W-1), one row each, with full name + team."""
    d = g[g["diag"] == 1].drop_duplicates(["game_id", "passer_player_id"]).copy()
    nm = qb_ep.drop_duplicates(["gsis_id", "season"]).set_index(["gsis_id", "season"])["full_name"]
    d["full_name"] = [nm.get((p, s), "") for p, s in zip(d["passer_player_id"], d["season"])]
    return d.sort_values(["season", "week", "game_id"]).reset_index(drop=True)

def lower_body_sets():
    """Lower-body QB episodes (experiments/e3_power.py regex/collapse), DEV.
    Returns (strict set {(id, season, start_week-1)}, broad set incl. start_week)."""
    inj = load_raw_injuries()
    is_low = (inj["report_primary_injury"].str.contains(LOW, na=False, regex=True)
              & ~inj["report_primary_injury"].str.contains("oncussion", na=False))
    low = inj[is_low].sort_values(["gsis_id", "season", "week"]).copy()
    low["gap"] = low.groupby(["gsis_id", "season"])["week"].diff().fillna(99)
    low["ep"] = (low["gap"] > 2).cumsum()
    lowep = low.groupby("ep").agg(gsis_id=("gsis_id", "first"), season=("season", "first"),
                                  start_week=("week", "first"), position=("position", "first"))
    lq = lowep[lowep["position"] == "QB"]
    strict = set((r.gsis_id, r.season, r.start_week - 1) for r in lq.itertuples())
    broad = strict | set((r.gsis_id, r.season, r.start_week) for r in lq.itertuples())
    return strict, broad

def dropbacks_with_scrambles(pbp, scramble_violent=False):
    """DEV dropback table incl. scrambles (attributed via rusher_player_id when
    qb_scramble==1). Same violent definition as prepare.py; optionally also count a
    scramble as violent when it carries a defensive roughing/UR/lowering-head penalty."""
    x = pbp[pbp["qb_dropback"] == 1].copy()
    x["qb"] = x["passer_player_id"]
    sc = (x["qb_scramble"] == 1) & x["qb"].isna()
    x.loc[sc, "qb"] = x.loc[sc, "rusher_player_id"]
    x = x[x["qb"].notna()].copy()
    vp = x["penalty_type"].fillna("").str.contains("Roughing the Passer|Unnecessary Roughness|Lowering the Head", case=False)
    pod = x["penalty_team"] == x["defteam"]
    x["violent"] = ((x["sack"] == 1) | ((x["qb_hit"] == 1) & vp & pod)).astype(int)
    if scramble_violent:
        x["violent"] = (x["violent"] | ((x["qb_scramble"] == 1) & vp & pod)).astype(int)
    x = x.sort_values(["game_id", "play_id"])
    x["qb_db_idx"] = x.groupby(["game_id", "qb"]).cumcount()
    x["team_db_idx"] = x.groupby(["game_id", "posteam"]).cumcount()
    return x
