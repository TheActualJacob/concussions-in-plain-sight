#!/usr/bin/env python3
"""a2_frames.py — DEV play-level removal frames, 2016-2023 (PRESPEC §3). Resumable: one cache file per season.

Per season (DEV games only, filtered BEFORE any outcome column is built):
  side sequence  = team_plays: same team, unit == side, not ST, has_part; ordered by side_idx; pos = 0..n-1
  drive runs     = maximal runs of equal fixed_drive along that sequence
  miss (primary) = absent from every remaining play of the current drive AND every play of the next drive
                   on his side  <=>  next on-field pos > end of next run; censored (-1) if no next run
  miss_k         = next on-field pos > pos + k; censored if pos + k > last pos
  V_P / V_B / OL proxy per PRESPEC §3; band from possession-team wp (team_plays.wp).
Output rows: every non-ST player-play of DEV player-games with side == part_side (all groups kept; filters later).
Cache: out/cache/frame_{season}.parquet, out/cache/pg_dev.parquet, out/cache/paths_{season}.parquet (git-ignored)."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acommon import *

dev, sea = load_split()
PCOLS = ["game_id", "play_id", "season", "team", "side", "is_st", "gsis_id", "sack", "qb_hit", "is_rusher",
         "is_receiver", "complete_pass", "fumbled", "forced_fumble", "tfl", "sack_player", "qb_hit_player",
         "solo_tackle", "assist_tackle", "penalty_player", "penalty_type_own", "penalty_type", "penalty_by",
         "tackle_on_play"]
TCOLS = ["game_id", "play_id", "season", "season_type", "team", "unit", "is_st", "has_part", "fixed_drive", "side_idx",
         "wp", "qtr", "game_seconds_remaining"]

pg_path = os.path.join(CACHE, "pg_dev.parquet")
if not os.path.exists(pg_path):
    pg = load_pg(2016, games=dev)
    dq = dq_set(PLAY_SEASONS)
    pg["dq"] = [k in dq for k in zip(pg.game_id, pg.gsis_id)]
    pg = pg.reset_index(drop=True)
    pg["pgid"] = np.arange(len(pg), dtype=np.int32)
    assert_dev(pg.game_id, dev)
    pg.to_parquet(pg_path, index=False)
pg = pd.read_parquet(pg_path)
assert_dev(pg.game_id, dev)
pgkey = pg.set_index(["game_id", "gsis_id"])[["pgid", "part_side", "grp"]]


def build(y):
    t0 = time.time()
    tp = pd.read_parquet(os.path.join(TAB, "team_plays.parquet"), columns=TCOLS,
                         filters=[("season", "==", y)])
    tp = guard(tp, 2016)
    for c in ["game_id", "team", "unit", "season_type"]:
        tp[c] = tp[c].astype(str)
    tp = tp[tp.game_id.isin(dev)]                                  # DEV only, before anything else
    seq = tp[(~tp.is_st.fillna(False).astype(bool)) & tp.unit.isin(["O", "D"]) & tp.has_part.fillna(False).astype(bool)].copy()
    seq = seq.sort_values(["game_id", "team", "unit", "side_idx"]).reset_index(drop=True)
    gk = ["game_id", "team", "unit"]
    seq["pos"] = seq.groupby(gk).cumcount().astype(np.int32)
    seq["seqlen"] = seq.groupby(gk)["pos"].transform("size").astype(np.int32)
    newrun = (seq.fixed_drive != seq.groupby(gk).fixed_drive.shift(1)) | (seq.pos == 0)
    seq["run"] = newrun.groupby([seq.game_id, seq.team, seq.unit]).cumsum().astype(np.int32)
    runend = seq.groupby(gk + ["run"]).pos.max().rename("run_end").reset_index()
    nxt = runend.copy(); nxt["run"] = nxt["run"] - 1; nxt = nxt.rename(columns={"run_end": "next_end"})
    seq = seq.merge(runend, on=gk + ["run"], how="left").merge(nxt, on=gk + ["run"], how="left")
    seq["next_end"] = seq.next_end.fillna(-1).astype(np.int32)
    lev = (seq.wp - 0.5).abs()
    seq["bcode"] = np.where(lev <= 0.20, 0, np.where(lev > 0.35, 1, 2)).astype(np.int8)   # NaN -> MID
    seq[["game_id", "team", "unit", "pos", "game_seconds_remaining", "bcode", "play_id"]].to_parquet(
        os.path.join(CACHE, f"paths_{y}.parquet"), index=False)

    pp = pd.read_parquet(os.path.join(TAB, "player_plays.parquet"), columns=PCOLS, filters=[("season", "==", y)])
    pp = guard(pp, 2016)
    for c in ["game_id", "team", "side", "gsis_id", "penalty_type_own", "penalty_type", "penalty_by"]:
        pp[c] = pp[c].astype(object).where(pp[c].notna(), None)
    pp = pp[pp.game_id.isin(dev)]                                  # DEV only
    pp = pp[~pp.is_st.fillna(False).astype(bool) & pp.side.isin(["O", "D"])]
    # play-level opponent (defence) events: any TFL / forced fumble by a defender on the play
    dfl = pp[pp.side == "D"].groupby(["game_id", "play_id"]).agg(d_tfl=("tfl", "any"), d_ff=("forced_fumble", "any")).reset_index()
    pp = pp.merge(dfl, on=["game_id", "play_id"], how="left")
    pp["d_tfl"] = pp.d_tfl.fillna(False).astype(bool); pp["d_ff"] = pp.d_ff.fillna(False).astype(bool)
    # attach player-game, keep side == part_side
    pp = pp.merge(pgkey.reset_index(), on=["game_id", "gsis_id"], how="inner")
    pp = pp[pp.side == pp.part_side]
    n0 = len(pp)
    pp = pp.merge(seq[["game_id", "team", "unit", "play_id", "pos", "seqlen", "run_end", "next_end", "bcode", "qtr",
                       "game_seconds_remaining", "fixed_drive"]].rename(columns={"unit": "side"}),
                  on=["game_id", "team", "side", "play_id"], how="left")
    unmatched = int(pp.pos.isna().sum())
    pp = pp[pp.pos.notna()].copy()
    pp["pos"] = pp.pos.astype(np.int32)
    pp = pp.sort_values(["pgid", "pos"]).reset_index(drop=True)
    dup = int(pp.duplicated(["pgid", "pos"]).sum())
    assert dup == 0, f"duplicate player-play rows {dup}"
    nextpos = pp.groupby("pgid").pos.shift(-1).fillna(10 ** 6).astype(np.int64).values
    pos = pp.pos.values.astype(np.int64)
    ne = pp.next_end.values.astype(np.int64)
    pp["miss"] = np.where(ne < 0, -1, (nextpos > ne).astype(int)).astype(np.int8)
    for k in (2, 5, 10):
        pp[f"miss{k}"] = np.where(pos + k > pp.seqlen.values - 1, -1, (nextpos > pos + k).astype(int)).astype(np.int8)
    # exposures
    pf_opp = (pp.penalty_by == "opp") & pp.penalty_type.fillna("").str.contains(PF_RE)
    pf_own = pp.penalty_player.astype(bool) & pp.penalty_type_own.fillna("").str.contains(PF_RE)
    carrier = pp.is_rusher | (pp.is_receiver & pp.complete_pass)
    vp_off = (carrier & (pf_opp | (pp.fumbled & pp.d_ff) | (pp.is_rusher & pp.d_tfl))) | (pp.is_receiver & pf_opp)
    vp_def = pp.sack_player | pp.qb_hit_player | pp.forced_fumble | pp.tfl | pf_own
    vb_off = carrier & pp.tackle_on_play
    vb_def = pp.solo_tackle | pp.assist_tackle
    pp["vp"] = np.where(pp.grp == "SKILL", vp_off, np.where(pp.grp.isin(["FRONT", "DB"]), vp_def, False)).astype(np.int8)
    pp["vb"] = np.where(pp.grp == "SKILL", vb_off, np.where(pp.grp.isin(["FRONT", "DB"]), vb_def, False)).astype(np.int8)
    pp["olp"] = (pp.sack | pp.qb_hit).astype(np.int8)
    pp["q13"] = (pp.qtr <= 3).astype(np.int8)
    out = pp[["pgid", "game_id", "play_id", "pos", "fixed_drive", "game_seconds_remaining", "bcode", "q13", "vp", "vb",
              "olp", "miss", "miss2", "miss5", "miss10"]].copy()
    out["game_seconds_remaining"] = out.game_seconds_remaining.astype(np.float32)
    assert_dev(out.game_id, dev)
    out.to_parquet(os.path.join(CACHE, f"frame_{y}.parquet"), index=False)
    print(f"{y}: seq rows {len(seq):,}; player-play rows {n0:,} (unmatched to sequence {unmatched}); "
          f"kept {len(out):,}; miss censored {np.mean(out.miss < 0):.3f}; {time.time() - t0:.0f}s", flush=True)


for y in PLAY_SEASONS:
    if os.path.exists(os.path.join(CACHE, f"frame_{y}.parquet")):
        print(f"{y}: cached"); continue
    build(y)
print("done")
