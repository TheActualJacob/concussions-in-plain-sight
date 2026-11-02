"""ecommon.py — shared code for the OUTCOME-BLIND exposure refinement (allpos_extension/exposure_v2).

Hard boundaries (task brief, 2026-11-02):
  * DEV games only (allpos_extension/analysis/out/split.csv, split == "DEV"); every script calls assert_dev().
    SEALED games: counts of plays/players only.
  * Seasons 2016-2023 only; every loader filters at read time and asserts. No 2024+ file is opened.
  * No removal outcome (miss, did-not-return, next-drive absence, post-play snap share) and no wp/score band is
    ever constructed here. The loaders below deliberately drop every such column at read time.
  * Read-only inputs: allpos_extension/tables, data_raw/nflverse/pbp_{2016..2023}.parquet.
Definitions copied (not imported, so nothing is written into analysis/) from allpos_extension/analysis/acommon.py:
  GROUP_OF, sealed(), episode_positions(), dq_set(), load_pg() (minus outcome columns), is_regular()."""
import os, re, hashlib, math
import numpy as np, pandas as pd

EV = os.path.dirname(os.path.abspath(__file__))
AP = os.path.dirname(EV)
ROOT = os.path.dirname(AP)
TAB = os.path.join(AP, "tables")
RAW = os.path.join(ROOT, "data_raw", "nflverse")
OUT = os.path.join(EV, "out")
PRIV = os.path.join(OUT, "private")          # git-ignored, may hold names
CACHE = os.path.join(OUT, "cache")           # git-ignored
for d in (OUT, PRIV, CACHE):
    os.makedirs(d, exist_ok=True)

SEASONS = list(range(2016, 2024))
assert min(SEASONS) == 2016 and max(SEASONS) == 2023

GROUP_OF = {**{p: "SKILL" for p in ["RB", "WR", "TE", "FB"]},
            **{p: "OL" for p in ["T", "G", "C", "OL"]},
            **{p: "FRONT" for p in ["DE", "DT", "NT", "DL", "LB", "ILB", "OLB", "MLB"]},
            **{p: "DB" for p in ["CB", "S", "FS", "SS", "DB"]}}
G4 = ["SKILL", "OL", "FRONT", "DB"]
G3 = ["SKILL", "FRONT", "DB"]
SIDE_OF = {"SKILL": "O", "OL": "O", "FRONT": "D", "DB": "D"}

# Personal-foul regex of PRESPEC §3 (verbatim)
PF_RE = re.compile(r"roughing the passer|roughing the kicker|unnecessary roughness|lowering the head|face ?mask|"
                   r"horse collar|crackback|blindside", re.I)

# Outcome / band columns that must never be loaded here
FORBIDDEN = {"team_side_plays_after_last_part", "team_side_plays_after_last_all", "wp", "vegas_wp", "team_wp",
             "team_vegas_wp", "team_score_diff", "poss_wp", "poss_vegas_wp", "score_differential", "def_wp",
             "home_wp", "away_wp", "part_last_play_id", "part_last_gsr", "part_last_play_any", "miss"}


def no_forbidden(cols):
    bad = set(cols) & FORBIDDEN
    assert not bad, f"forbidden outcome/band columns requested: {bad}"
    return list(cols)


def guard(df, lo=2016, hi=2023, col="season"):
    df = df[(df[col] >= lo) & (df[col] <= hi)].copy()
    assert len(df) and df[col].min() >= lo and df[col].max() <= 2023, "season guard failed"
    return df


def sealed(gid):
    return int(hashlib.sha256(gid.encode()).hexdigest(), 16) % 10 < 3


def load_split():
    sp = pd.read_csv(os.path.join(AP, "analysis", "out", "split.csv"))
    dev = set(sp.loc[sp.split == "DEV", "game_id"])
    sea = set(sp.loc[sp.split == "SEALED", "game_id"])
    assert not (dev & sea)
    return dev, sea


def assert_dev(game_ids, dev):
    g = pd.unique(np.asarray(game_ids, dtype=object))
    bad = [x for x in g if x not in dev]
    assert not bad, f"non-DEV games in a DEV computation: {len(bad)}"
    assert all(not sealed(x) for x in g), "hash check failed: SEALED game present"
    return True


def read_pbp(y, cols, dev):
    """Raw pbp for one season, DEV games only, filtered before anything else."""
    assert 2016 <= y <= 2023, "season outside 2016-2023"
    cols = no_forbidden(sorted(set(cols) | {"game_id", "play_id", "season"}))
    p = pd.read_parquet(os.path.join(RAW, f"pbp_{y}.parquet"), columns=cols)
    p = guard(p)
    p = p[p.game_id.isin(dev)].copy()
    assert_dev(p.game_id, dev)
    return p


def read_pp(y, cols, dev):
    """player_plays for one season, DEV games only."""
    assert 2016 <= y <= 2023
    cols = no_forbidden(sorted(set(cols) | {"game_id", "play_id", "season", "gsis_id"}))
    pp = pd.read_parquet(os.path.join(TAB, "player_plays.parquet"), columns=cols, filters=[("season", "==", y)])
    pp = guard(pp)
    for c in pp.columns:
        if str(pp[c].dtype) == "category":
            pp[c] = pp[c].astype(object).where(pp[c].notna(), None)
    pp = pp[pp.game_id.isin(dev)].copy()
    assert_dev(pp.game_id, dev)
    return pp


# ---------------- player-game labels (copied from analysis/acommon.py; outcome columns removed) ----------------
CAT_ANY = ["headother_any", "lower_any", "upper_any", "torso_any", "residual_any"]
CAT_PRIM = ["headother", "lower", "upper", "torso", "residual"]
EP_CAT = {"HEAD-OTHER": "headother", "LOWER": "lower", "UPPER": "upper", "TORSO": "torso", "RESIDUAL": "residual"}


def episode_positions():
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


def dq_set(dev):
    out = set()
    for y in SEASONS:
        p = read_pbp(y, ["penalty_type", "penalty_player_id"], dev)
        m = p.penalty_type.fillna("").str.contains("Disqualification|Ejection", case=False) & p.penalty_player_id.notna()
        out |= set(zip(p.game_id[m], p.penalty_player_id[m]))
    return out


def load_pg(games):
    """player_games 2016-2023 restricted to `games`, with group, labels and the regulars inputs.
    NO outcome column (after-last-play counts, last play ids) is read."""
    cols = no_forbidden(["game_id", "season", "week", "season_type", "team", "gsis_id", "position", "in_part",
                         "offense_pct_prev4", "defense_pct_prev4", "prev4_n", "part_side", "part_started",
                         "part_n_off", "part_n_def", "part_n_st", "newep_next_head", "newep_bye_head"] +
                        [f"newep_next_{c}" for c in CAT_ANY + CAT_PRIM])
    pg = guard(pd.read_parquet(os.path.join(TAB, "player_games.parquet"), columns=cols), 2016)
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
    pg["uninj"] = ~pg.conc & ~pg[CAT_ANY].any(axis=1)
    return pg


def is_regular(pg, cut=0.80):
    return pg.part_started & (pg.prev4_n >= 2) & (pg.share4 >= cut)


def eligible(pg, dq):
    """PRESPEC §2 eligibility (non-QB groups, on field per participation, scrimmage side, no own DQ)."""
    isdq = np.array([k in dq for k in zip(pg.game_id, pg.gsis_id)], bool)
    return pg.in_part & pg.part_side.isin(["O", "D"]) & ~isdq & pg.grp.isin(G4)


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)
