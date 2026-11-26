#!/usr/bin/env python3
"""d1_events.py — game-level event table (no outcomes). EXPLORATORY; plan: explore_decisive/PLAN.md.

Reads (read-only) allpos_extension/tables/team_plays.parquet (2009-2023) and data_raw/nflverse/pbp_{2009..2023}.parquet.
Writes explore_decisive/out/events.parquet (one row per game: forward crossing, reverse crossing, close-keeping score)
and explore_decisive/out/gameseq.parquet (game play sequence: game_id, play_id, t) for placebo/permutation events.
Run: /opt/homebrew/bin/python3 -I explore_decisive/d1_events.py"""
import sys, os, time
sys.dont_write_bytecode = True
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
SEASONS = list(range(2009, 2024))
assert max(SEASONS) <= 2023
t0 = time.time()

tp = pd.read_parquet(os.path.join(ROOT, "allpos_extension", "tables", "team_plays.parquet"),
                     columns=["game_id", "play_id", "season", "is_home", "play_type", "is_st", "qtr", "game_seconds_remaining", "wp"],
                     filters=[("season", ">=", 2009), ("season", "<=", 2023)])
assert tp.season.min() >= 2009 and tp.season.max() <= 2023
tp = tp[tp.is_home.astype(bool)].copy()
tp["game_id"] = tp.game_id.astype(str); tp["play_type"] = tp.play_type.astype(str)
assert not tp.duplicated(["game_id", "play_id"]).any()

FL = ["game_id", "play_id", "touchdown", "safety", "field_goal_result", "extra_point_result", "two_point_conv_result",
      "defensive_two_point_conv", "interception", "fumble_lost", "two_point_attempt"]
pb = []
for y in SEASONS:
    x = pd.read_parquet(os.path.join(ROOT, "data_raw", "nflverse", f"pbp_{y}.parquet"), columns=FL)
    pb.append(x)
pb = pd.concat(pb, ignore_index=True)
pb["game_id"] = pb.game_id.astype(str); pb["play_id"] = pb.play_id.astype(int)
f = lambda c: pb[c].fillna(0).astype(float) == 1
pb["score"] = (f("touchdown") | f("safety") | (pb.field_goal_result == "made") | (pb.extra_point_result == "good")
               | (pb.two_point_conv_result == "success") | f("defensive_two_point_conv"))
pb["score_main"] = f("touchdown") | f("safety") | (pb.field_goal_result == "made")     # TD / FG / safety (placebo 1)
pb["turnover"] = f("interception") | f("fumble_lost")
pb["try2"] = f("two_point_attempt")
pb = pb.drop_duplicates(["game_id", "play_id"])
n0 = len(tp)
tp = tp.merge(pb[["game_id", "play_id", "score", "score_main", "turnover", "try2"]], on=["game_id", "play_id"], how="left")
assert len(tp) == n0
print(f"sequence rows {len(tp):,}; unmatched to pbp flags {int(tp.score.isna().sum())}")
for c in ("score", "score_main", "turnover", "try2"):
    tp[c] = tp[c].fillna(False).astype(bool)

# elapsed time (as explore_timing/t1_timing.py)
otmax = tp[tp.qtr == 5].groupby("game_id").game_seconds_remaining.max()
otL = pd.Series(np.where(otmax <= 600, 600.0, 900.0), index=otmax.index)
gsr = tp.game_seconds_remaining.values.astype(float)
L = tp.game_id.map(otL).fillna(900.0).values
tp["t"] = np.where(tp.qtr <= 4, 3600 - gsr, np.where(tp.qtr == 5, 3600 + (L - gsr), np.nan))
tp = tp.sort_values(["game_id", "play_id"]).reset_index(drop=True)
print(f"missing t {int(tp.t.isna().sum())}; missing wp {int(tp.wp.isna().sum())}")
tp[["game_id", "play_id", "season", "qtr", "t", "is_st"]].to_parquet(os.path.join(OUT, "gameseq.parquet"), index=False)

ROWS = []
for gid, g in tp.groupby("game_id", sort=True):
    g = g.reset_index(drop=True)
    lev = (g.wp.values.astype(float) - 0.5).__abs__()
    fin = np.isfinite(lev)
    dec = fin & (lev > 0.35)
    r = dict(game_id=gid, season=int(g.season.iloc[0]), n_seq=len(g))
    # ---- forward crossing ----
    jj = np.flatnonzero(dec)
    j = int(jj[0]) if len(jj) else -1
    r["ever_decided"] = j >= 0
    if j >= 1:
        e = j - 1
        sc = bool(g.score[e]); to = bool(g.turnover[e])
        seq_sc = (g.play_type[e] in ("extra_point", "kickoff")) or bool(g.try2[e])
        prev_sc = bool(g.score.iloc[max(0, e - 2):e].any())
        cause = "score" if sc else ("turnover" if to else ("score_seq" if (seq_sc and prev_sc) else "other"))
        r.update(fw_pid=int(g.play_id[e]), fw_t=float(g.t[e]), fw_cause=cause, fw_primary=cause != "other",
                 fw_qtr=int(g.qtr[e]))
    else:
        r.update(fw_pid=-1, fw_t=np.nan, fw_cause="none" if j < 0 else "first_play", fw_primary=False, fw_qtr=-1)
    # ---- reverse crossing (first DECIDED -> not-decided after the forward crossing) ----
    r.update(rv_pid=-1, rv_t=np.nan, rv_cause="none", rv_qtr=-1)
    if j >= 1:
        fi = np.flatnonzero(fin)
        fi = fi[fi > j]
        prev = j
        for k in fi:
            if lev[k] <= 0.35 and lev[prev] > 0.35:
                e = k - 1
                sc = bool(g.score[e]); to = bool(g.turnover[e])
                prev_sc = bool(g.score.iloc[max(0, e - 2):e].any())
                seq_sc = (g.play_type[e] in ("extra_point", "kickoff")) or bool(g.try2[e])
                cause = "score" if sc else ("turnover" if to else ("score_seq" if (seq_sc and prev_sc) else "other"))
                r.update(rv_pid=int(g.play_id[e]), rv_t=float(g.t[e]), rv_cause=cause, rv_qtr=int(g.qtr[e]))
                break
            prev = k
    # ---- close-keeping score (last before first DECIDED play) ----
    r.update(cs_pid=-1, cs_t=np.nan, cs_qtr=-1)
    lim = j if j >= 0 else len(g)
    cand = []
    for s in np.flatnonzero(g.score_main.values[:lim]):
        ns = np.flatnonzero((~g.is_st.values.astype(bool)) & (np.arange(len(g)) > s))
        if not len(ns):
            continue
        q = int(ns[0])
        if q >= lim and j >= 0:
            continue                                  # a DECIDED play intervenes before the next non-ST play
        if dec[:q + 1].any():
            continue
        if fin[q] and lev[q] <= 0.20:
            cand.append(s)
    if cand:
        s = cand[-1]
        r.update(cs_pid=int(g.play_id[s]), cs_t=float(g.t[s]), cs_qtr=int(g.qtr[s]))
    ROWS.append(r)

ev = pd.DataFrame(ROWS)
assert ev.season.max() <= 2023
ev.to_parquet(os.path.join(OUT, "events.parquet"), index=False)
pd.set_option("display.width", 200)
print(f"games {len(ev):,}; ever DECIDED {ev.ever_decided.mean():.3f}")
print("forward-crossing cause:"); print(ev.fw_cause.value_counts().to_string())
print("reverse-crossing cause:"); print(ev.rv_cause.value_counts().to_string())
print(f"close-keeping score found in {int((ev.cs_pid >= 0).sum())} games")
for c in ("fw", "rv", "cs"):
    tt = ev[f"{c}_t"].dropna() / 60
    print(f"{c} event elapsed minutes: n {len(tt)}, quartiles {np.percentile(tt, [10, 25, 50, 75, 90]).round(1)}")
print(f"done {time.time() - t0:.0f}s")
