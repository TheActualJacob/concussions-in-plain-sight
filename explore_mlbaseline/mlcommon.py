"""mlcommon.py -- shared helpers for explore_mlbaseline (model-based baseline for S3). DEV 2009-2023 ONLY.

Data access goes only through the existing loaders (explore_bigscreen/r0_common -> explore_headlabels/hcommon ->
audit/scoreboard_audit/sb_common), which read data_raw/nflverse/{pbp,injuries}_{2009..2023}.parquet and assert
season <= 2023. LOWER comes from audit/common.lower_body_sets() (raw dev injuries only; load_tables() is never
called). Nothing here reads tables/, prereg/ data, or any 2024-25 file. Every file written goes to
explore_mlbaseline/out/ and carries ids only (game_id, gsis id), never player names.
Bytecode writing is disabled so that importing the shared modules does not create __pycache__ outside this folder.
"""
import sys

sys.dont_write_bytecode = True
import json  # noqa: E402
import math  # noqa: E402
import os  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
assert OUT.endswith(os.path.join("explore_mlbaseline", "out"))

SETS = ["a", "b_fixes", "m", "d_fix"]           # reported label sets; b_fixes is the main one
LBL = {"a": "(a) pre-registered", "b_fixes": "(b+fixes) main", "m": "(m) = (b+fixes)+split",
       "d_fix": "(d-fix) broader screen"}
INFLUENTIAL = ["2023_13_DET_NO", "2012_12_PIT_CLE"]

# pre-snap columns pulled in addition to sb_common.PBP_COLS
EXTRA_COLS = ("qb_epa", "yardline_100", "ydstogo", "goal_to_go", "ep", "spread_line", "total_line", "roof",
              "surface", "temp", "wind", "posteam_timeouts_remaining", "defteam_timeouts_remaining", "location",
              "div_game")
# columns that may carry names or free text: never written
NAME_COLS = {"passer_player_name", "passer", "desc", "rusher", "rusher_player_name", "receiver", "name",
             "passer_jersey_number", "rusher_jersey_number", "fantasy_player_name"}


def assert_dev(df, col="season"):
    assert len(df) > 0
    s = df[col].astype(int)
    assert s.min() >= 2009 and s.max() <= 2023, (s.min(), s.max())
    return df


def pz(z):
    return math.erfc(abs(z) / math.sqrt(2))


def welch(xa, xb):
    """Difference of means with Welch (unpooled) SE and two-sided normal p, as in r2_s3_robustness.py."""
    xa, xb = pd.Series(xa, dtype=float).dropna(), pd.Series(xb, dtype=float).dropna()
    dl = xa.mean() - xb.mean()
    se = math.sqrt(xa.var() / len(xa) + xb.var() / len(xb))
    return dict(est=dl, se=se, lo=dl - 1.96 * se, hi=dl + 1.96 * se, p=pz(dl / se), n_a=len(xa), n_b=len(xb))


def save_json(obj, name):
    with open(os.path.join(OUT, name), "w") as f:
        json.dump(obj, f, indent=1, sort_keys=True)


def load_json(name):
    with open(os.path.join(OUT, name)) as f:
        return json.load(f)


def keys_to_list(ks):
    return sorted([[k[0], int(k[1]), int(k[2])] for k in ks])


def list_to_keys(lst):
    return {(a, int(b), int(c)) for a, b, c in lst}


def groups_for(frame, ks, low_strict):
    """DIAG / LOWER / STAY exactly as r2_s3_robustness.groups()."""
    k = list(zip(frame.qb, frame.season, frame.week))
    return np.array(["DIAG" if x in ks else ("LOWER" if x in low_strict else "STAY") for x in k])


def load_cached():
    """Dropbacks (ids + pre-snap columns, no names), frame, sets, LOWER keys, exclusion game ids."""
    db = pd.read_parquet(os.path.join(OUT, "dropbacks.parquet"))
    assert_dev(db)
    fr = pd.read_parquet(os.path.join(OUT, "frame.parquet"))
    assert_dev(fr)
    js = load_json("sets.json")
    S = {s: list_to_keys(v) for s, v in js["sets"].items()}
    low = list_to_keys(js["lower_strict"])
    excl = set(js["excluded_game_ids"])
    return db, fr, S, low, excl
