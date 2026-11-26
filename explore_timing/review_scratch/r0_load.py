"""Scratch loader for the adversarial review (read-only on the cache; 2016-2023)."""
import os, numpy as np, pandas as pd
ROOT = "/Users/jacob/Documents/HeadQuarters Health/Research/concussions-in-plain-sight"
A = os.path.join(ROOT, "allpos_extension/sealed_v2/cache/analysis_POOLED_V2/")
SEASONS = range(2016, 2024)
G4 = ["SKILL", "OL", "FRONT", "DB"]

def load():
    pg = pd.read_parquet(A + "pg_dev.parquet")
    fr = pd.concat([pd.read_parquet(A + f"frame_{y}.parquet", columns=["pgid", "game_id", "play_id", "pos", "fixed_drive",
                    "game_seconds_remaining", "bcode", "q13", "miss"]) for y in SEASONS], ignore_index=True)
    elig = (pg.in_part & pg.part_side.isin(["O", "D"]) & ~pg.dq & pg.grp.isin(G4)).values
    reg = (pg.part_started & (pg.prev4_n >= 2) & (pg.share4 >= 0.80)).values
    base = elig & reg
    D = base & pg.conc.values.astype(bool); U = base & pg.uninj.values.astype(bool); NH = base & pg.nonhead_any.values.astype(bool)
    return pg, fr, D, U, NH

def paths_for(keys):
    """keys: set of (game_id, team, unit) -> dict of (gsr array, bcode array) sorted by pos"""
    out = {}
    for y in SEASONS:
        pa = pd.read_parquet(A + f"paths_{y}.parquet")
        pa["k"] = list(zip(pa.game_id.astype(str), pa.team.astype(str), pa.unit))
        pa = pa[pa.k.isin(keys)].sort_values(["k", "pos"])
        for k, v in pa.groupby("k", sort=False):
            out[k] = (v.game_seconds_remaining.values.astype(float), v.bcode.values.astype(int))
    return out
