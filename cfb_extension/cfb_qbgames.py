#!/usr/bin/env python3
"""
cfb_qbgames.py — one row per FBS starter QB-game (2014–2025) from sportsdataverse espn_cfb_pbp.

Same definitions as the NFL work: dropback = pass attempt or sack with an identified passer;
violent event = sack, or a Roughing the Passer / Targeting / Unnecessary Roughness penalty on a
dropback; starter = QB on the team's first dropback; exited = last dropback >=2 team dropbacks
before the team's final dropback. FBS proxy = team appears in >=8 games that season.

Usage: cfb_qbgames.py <dir with play_by_play_YYYY.parquet> -> cache/cfb_qbgames.parquet
"""
import os, sys, glob
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
COLS = ["season", "week", "seasonType", "game_id", "game_play_number", "pos_team_id", "homeTeamId", "awayTeamId",
        "homeTeamName", "awayTeamName", "pass_attempt", "sack", "passer_player_id", "passer_player_name",
        "EPA", "wp_before", "penalty_detail", "text"]
HEAD = ["Roughing the Passer", "Targeting", "Unnecessary Roughness"]

out = []
for f in sorted(glob.glob(os.path.join(sys.argv[1], "play_by_play_*.parquet"))):
    df = pd.read_parquet(f, columns=COLS).sort_values(["game_id", "game_play_number"])
    names = pd.concat([df[["homeTeamId", "homeTeamName"]].set_axis(["tid", "tname"], axis=1),
                       df[["awayTeamId", "awayTeamName"]].set_axis(["tid", "tname"], axis=1)]).drop_duplicates("tid")
    ng = df.groupby("pos_team_id").game_id.nunique()
    fbs = set(ng[ng >= 8].index)
    db = df[((df.pass_attempt == True) | (df.sack == True)) & df.passer_player_id.notna()].copy()
    db["pid"] = db.passer_player_id.astype("int64")
    db["violent"] = (db.sack == True) | db.penalty_detail.isin(HEAD)
    db["targeting"] = db.penalty_detail.eq("Targeting") | db.text.str.contains("targeting", case=False, na=False)
    db["team_db_idx"] = db.groupby(["game_id", "pos_team_id"]).cumcount()
    db["team_db_n"] = db.groupby(["game_id", "pos_team_id"]).pid.transform("size")
    g = db.groupby(["season", "week", "game_id", "pos_team_id", "pid"]).agg(
        name=("passer_player_name", "first"), n_db=("pid", "size"), first_idx=("team_db_idx", "min"),
        last_idx=("team_db_idx", "max"), team_n=("team_db_n", "first"), n_violent=("violent", "sum"),
        n_target=("targeting", "sum")).reset_index()
    st = g[(g.first_idx == 0) & g.pos_team_id.isin(fbs)].copy()
    st["exited"] = st.last_idx <= st.team_n - 3
    last = db.merge(st[["game_id", "pos_team_id", "pid", "last_idx"]], on=["game_id", "pos_team_id", "pid"])
    last = last[last.team_db_idx == last.last_idx][["game_id", "pos_team_id", "wp_before"]]
    st = st.merge(last, on=["game_id", "pos_team_id"], how="left")
    st["close_exit"] = st.exited & ((st.wp_before - 0.5).abs() <= 0.35)
    order = df[df.pos_team_id.isin(fbs)][["pos_team_id", "game_id", "week", "seasonType"]].drop_duplicates(["pos_team_id", "game_id"])
    order = order.sort_values(["pos_team_id", "seasonType", "week", "game_id"])
    order["next_game"] = order.groupby("pos_team_id").game_id.shift(-1)
    st = st.merge(order[["pos_team_id", "game_id", "next_game"]], on=["pos_team_id", "game_id"], how="left")
    played = set(zip(db.game_id, db.pos_team_id, db.pid))
    st["missed_next"] = st.next_game.notna() & ~np.array(
        [(n, t, p) in played for n, t, p in zip(st.next_game, st.pos_team_id, st.pid)])
    gm = df.drop_duplicates("game_id").set_index("game_id")
    opp = np.where(gm.loc[st.game_id, "homeTeamId"].values == st.pos_team_id.values,
                   gm.loc[st.game_id, "awayTeamName"].values, gm.loc[st.game_id, "homeTeamName"].values)
    st["opponent"] = opp
    st = st.merge(names.rename(columns={"tid": "pos_team_id", "tname": "team"}), on="pos_team_id", how="left")
    out.append(st)
    print(f"{os.path.basename(f)}: {len(st)} starter QB-games, {int((st.n_violent > 0).sum())} with a violent hit", flush=True)

qg = pd.concat(out, ignore_index=True)
qg.to_parquet(os.path.join(HERE, "cache", "cfb_qbgames.parquet"))
print(f"TOTAL 2014-2025: {len(qg)} starter QB-games | {int((qg.n_violent > 0).sum())} with a violent hit")
