"""sb_common.py -- independent re-implementation for the scoreboard (S4) methods audit.

DEVELOPMENT WINDOW ONLY (2009-2023). Every loader reads data_raw/nflverse/{pbp,injuries}_{year}.parquet for
years 2009-2023 only and asserts season <= 2023 after the load. Nothing here reads tables/, prereg/ data, or any
2024/2025 file. Written from scratch (not copied from prepare.py / final_run.py / audit/common.py) so that
agreement with the project's numbers is an independent check.
"""
import os, math
import numpy as np, pandas as pd
import pyarrow.parquet as pq

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "data_raw", "nflverse")
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
DEV = list(range(2009, 2024))
os.makedirs(OUT, exist_ok=True)

PBP_COLS = ["game_id", "season", "season_type", "week", "game_date", "play_id", "order_sequence", "posteam",
            "defteam", "home_team", "away_team", "play_type", "play_type_nfl", "desc", "qtr", "time",
            "game_seconds_remaining", "half_seconds_remaining", "drive", "fixed_drive", "down",
            "qb_dropback", "qb_kneel", "qb_spike", "qb_scramble", "pass_attempt", "rush_attempt", "sack",
            "qb_hit", "pass", "rush", "special", "play", "two_point_attempt", "fumble", "fumble_lost", "interception",
            "penalty", "penalty_type", "penalty_team", "penalty_yards",
            "passer_player_id", "passer_player_name", "passer_id", "passer", "rusher_player_id", "rusher_id",
            "rusher", "receiver_player_id", "wp", "def_wp", "home_wp", "away_wp", "vegas_wp",
            "score_differential", "play_deleted", "aborted_play", "replay_or_challenge"]


def assert_dev(df, col="season"):
    assert len(df) > 0
    assert int(df[col].max()) <= 2023, "season > 2023 loaded"
    assert int(df[col].min()) >= 2009
    return df


def load_pbp(cols=PBP_COLS):
    fr = []
    for y in DEV:
        fn = os.path.join(RAW, f"pbp_{y}.parquet")
        have = set(pq.read_schema(fn).names)
        fr.append(pd.read_parquet(fn, columns=[c for c in cols if c in have]))
    p = pd.concat(fr, ignore_index=True)
    return assert_dev(p)


def pbp_cached():
    """Dev pbp subset; uses the scratch cache written by c1_reproduce.py when env SB_CACHE points to it,
    otherwise re-reads the raw 2009-2023 files. Asserts dev-only either way."""
    fn = os.environ.get("SB_CACHE")
    if fn and os.path.exists(fn):
        return assert_dev(pd.read_parquet(fn))
    return load_pbp()


def load_inj():
    inj = pd.concat([pd.read_parquet(os.path.join(RAW, f"injuries_{y}.parquet")) for y in DEV], ignore_index=True)
    inj["season"] = inj["season"].astype(int)
    inj["week"] = inj["week"].astype(int)
    return assert_dev(inj)


# ------------------------------------------------------------------ labels
FIELDS_PREREG = ["report_primary_injury", "report_secondary_injury", "practice_primary_injury"]
FIELDS_ALL = FIELDS_PREREG + ["practice_secondary_injury"]


def conc_mask(inj, fields=FIELDS_PREREG, pattern="oncussion", case=True):
    m = np.zeros(len(inj), bool)
    for f in fields:
        m |= inj[f].fillna("").str.contains(pattern, case=case, regex=True).values
    return m


def episodes(inj, mask, gap=2, pos_rule="first"):
    """Independent episode builder: per (gsis_id, season), sorted distinct listing weeks; a new episode starts
    when the week jump exceeds `gap`. pos_rule 'first' = position on the earliest listing row (ties by original
    row order); 'any' = QB if any listing row of the episode says QB."""
    c = inj.loc[mask, ["gsis_id", "season", "week", "position", "team", "game_type"]].copy()
    c = c[c["gsis_id"].notna()]
    c["_row"] = np.arange(len(c))
    rows = []
    for (pid, s), x in c.groupby(["gsis_id", "season"], sort=False):
        x = x.sort_values(["week", "_row"], kind="stable")
        wks = x["week"].values
        start = 0
        eps = []
        for i in range(1, len(wks) + 1):
            if i == len(wks) or wks[i] - wks[i - 1] > gap:
                eps.append((start, i))
                start = i
        for a, b in eps:
            xx = x.iloc[a:b]
            pos_first = xx["position"].iloc[0]
            rows.append(dict(gsis_id=pid, season=int(s), start_week=int(xx["week"].iloc[0]),
                             end_week=int(xx["week"].iloc[-1]), pos_first=pos_first,
                             pos_any_qb=bool((xx["position"] == "QB").any()),
                             teams="|".join(sorted(set(xx["team"].dropna()))),
                             game_type=xx["game_type"].iloc[0], n_rows=len(xx)))
    ep = pd.DataFrame(rows)
    ep["is_qb"] = (ep["pos_first"] == "QB") if pos_rule == "first" else ep["pos_any_qb"]
    return ep


def strict_keys(ep):
    q = ep[ep["is_qb"]]
    return set(zip(q["gsis_id"], q["season"].astype(int), (q["start_week"] - 1).astype(int)))


# ------------------------------------------------------------------ dropbacks
VIOL_PEN = "Roughing the Passer|Unnecessary Roughness|Lowering the Head"


def dropbacks(p, require_id=True, drop_noplay=False):
    d = p[p["qb_dropback"] == 1].copy()
    if require_id:
        d = d[d["passer_player_id"].notna()]
    if drop_noplay:
        d = d[d["play_type"] != "no_play"]
    pen = d["penalty_type"].fillna("").str.contains(VIOL_PEN, case=False, regex=True)
    d["rough_def"] = (pen & (d["penalty_team"] == d["defteam"])).astype(int)
    d["violent"] = ((d["sack"] == 1) | ((d["qb_hit"] == 1) & (d["rough_def"] == 1))).astype(int)
    d = d.sort_values(["game_id", "play_id"], kind="stable").reset_index(drop=True)
    return d


def add_removal(d, k=2, id_col="passer_player_id", order_col="play_id"):
    """Independent removal construction: for each (game, posteam) take the ordered passer-id array; a row is
    analysable iff >= k later team dropbacks exist; miss = own id absent from the next k ids."""
    d = d.sort_values(["game_id", "posteam", order_col], kind="stable").reset_index(drop=True)
    ids = d[id_col].astype(object).values
    key = (d["game_id"] + "|" + d["posteam"].fillna("")).values
    n = len(d)
    miss = np.full(n, -1, dtype=int)
    nleft = np.zeros(n, dtype=int)
    starts = np.r_[0, np.flatnonzero(key[1:] != key[:-1]) + 1, n]
    for a, b in zip(starts[:-1], starts[1:]):
        for i in range(a, b):
            nleft[i] = b - 1 - i
            if b - 1 - i >= k:
                miss[i] = int(all(ids[i] != ids[j] for j in range(i + 1, i + 1 + k)))
    d["n_left"] = nleft
    d["miss"] = miss
    return d


def band(wp, close=0.20, decided=0.35):
    lev = (wp - 0.5).abs()
    return np.where(lev <= close, "CLOSE", np.where(lev > decided, "DECIDED", "MID"))


# ------------------------------------------------------------------ statistics
CELLS = [("DECIDED", 1), ("DECIDED", 0), ("CLOSE", 1), ("CLOSE", 0)]
W = np.array([1.0, -1.0, -1.0, 1.0])


def did(x, cluster=None):
    """x: rows with band in {CLOSE, DECIDED}, violent, miss in {0,1}. Returns DiD, independent-binomial SE/p,
    and (if cluster given) CR1 SE/p computed from per-cluster residual sums of the saturated 4-cell model."""
    x = x[x["band"].isin(["CLOSE", "DECIDED"]) & (x["miss"] >= 0)]
    n, k, m = [], [], []
    for b, v in CELLS:
        c = x[(x["band"] == b) & (x["violent"] == v)]
        n.append(len(c)); k.append(int(c["miss"].sum())); m.append(c["miss"].mean() if len(c) else np.nan)
    n, k, m = np.array(n), np.array(k), np.array(m)
    est = float(W @ m)
    se_i = math.sqrt(float(np.sum(m * (1 - m) / n)))
    out = dict(did=est, se_indep=se_i, p_indep=pz(est / se_i) if se_i > 0 else np.nan,
               n={f"{b}-{'V' if v else 'Q'}": int(a) for (b, v), a in zip(CELLS, n)},
               k={f"{b}-{'V' if v else 'Q'}": int(a) for (b, v), a in zip(CELLS, k)}, rates=m)
    if cluster is not None:
        cid = pd.factorize(x[cluster])[0]
        G = cid.max() + 1
        ci = np.zeros(len(x), int)
        for j, (b, v) in enumerate(CELLS):
            ci[((x["band"] == b) & (x["violent"] == v)).values] = j
        u = x["miss"].values - m[ci]
        contrib = W[ci] / n[ci] * u
        S = np.bincount(cid, weights=contrib, minlength=G)
        N = len(x)
        c = (G / (G - 1)) * ((N - 1) / (N - 4))
        se_c = math.sqrt(c * float(np.sum(S ** 2)))
        out.update(se_cl=se_c, p_cl=pz(est / se_c), G=int(G))
    return out


def pz(z):
    return math.erfc(abs(z) / math.sqrt(2))


def fmt(r):
    s = (f"DiD {100*r['did']:+.1f} pp | indep p {r['p_indep']:.3f}")
    if "p_cl" in r:
        s += f" | game-cl p {r['p_cl']:.3f} (G={r['G']})"
    s += " | cells n/k " + ", ".join(f"{c}:{r['n'][c]}/{r['k'][c]}" for c in r["n"])
    return s


def build_dev(pos_rule="first", fields=FIELDS_PREREG, pattern="oncussion", case=True, gap=2, cache=None):
    """Full independent build. Returns (p, inj, ep, d) where d = dropbacks with miss, band, diag."""
    p = load_pbp() if cache is None else cache
    inj = load_inj()
    ep = episodes(inj, conc_mask(inj, fields, pattern, case), gap=gap, pos_rule=pos_rule)
    keys = strict_keys(ep)
    d = add_removal(dropbacks(p))
    d["band"] = band(d["wp"])
    d["diag"] = [int((a, int(s), int(w)) in keys) for a, s, w in zip(d["passer_player_id"], d["season"], d["week"])]
    return p, inj, ep, d
