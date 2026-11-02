#!/usr/bin/env python3
"""02_team_plays.py — per-team, per-play sequence 2009-2023 + exploded participation (2016-2023).
DATA LAYER ONLY, no outcomes.

team_plays.parquet: two rows per pbp play with a non-null play_type (one per team in the game).
  unit        'O' if team == pbp posteam else 'D' (null if posteam missing)
  is_st       kickoff / punt / field_goal / extra_point, or special_teams_play == 1
  st_role     'kick' (kicking team) / 'return' for ST plays. Kickoff kicking team = pbp defteam
              (pbp posteam is the receiving team on kickoffs); punt/FG/XP kicking team = posteam.
  team_play_idx   order of the play within the team's game (all rows)
  side_idx        order within the team's non-ST plays on that unit (O or D); null for ST rows
  st_idx          order within the team's ST plays
  has_part        participation lists >= 1 gsis id for this team on this play
  n_part          number of gsis ids listed for this team on this play
Also writes out/_part_long.parquet (one row per player-id per participation play, with the
player's team) for 03_player_plays.py."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apcommon import *

tee(os.path.join(OUT, "02_team_plays.txt"))
PCOLS = ["game_id", "play_id", "season", "week", "season_type", "home_team", "away_team", "posteam", "defteam",
         "play_type", "special_teams_play", "qtr", "game_seconds_remaining", "down", "ydstogo", "fixed_drive",
         "score_differential", "wp", "vegas_wp", "desc"]
pbp = load_pbp(cols=PCOLS)
pbp = pbp[pbp.play_type.notna()].copy()
print(f"pbp rows with play_type 2009-2023: {len(pbp):,}")
ST_TYPES = {"kickoff", "punt", "field_goal", "extra_point"}
pbp["is_st"] = pbp.play_type.isin(ST_TYPES) | (pbp.special_teams_play == 1)
kick_team = np.where(pbp.play_type == "kickoff", pbp.defteam,
                     np.where(pbp.play_type == "no_play", np.where(pbp.desc.fillna("").str.contains(r" kicks ", regex=True),
                                                                   pbp.defteam, pbp.posteam), pbp.posteam))
pbp["kick_team"] = np.where(pbp.is_st, kick_team, None)

# ---------------- exploded participation (2016-2023) ----------------
part = load_participation(cols=["nflverse_game_id", "play_id", "possession_team", "offense_players", "defense_players"])
part = part.rename(columns={"nflverse_game_id": "game_id"})
part["possession_team"] = fix_team(part["possession_team"].replace("", np.nan))
g2 = pbp.drop_duplicates("game_id").set_index("game_id")[["home_team", "away_team", "week"]]
part = part[part.game_id.isin(g2.index)].copy()
print(f"participation rows 2016-2023 (games in pbp): {len(part):,}")
longs = []
for unit in ("offense_players", "defense_players"):
    x = part[["game_id", "play_id", "season", "possession_team", unit]].copy()
    x["gsis_id"] = x[unit].fillna("").str.split(";")
    x = x.drop(columns=unit).explode("gsis_id")
    x = x[x.gsis_id.notna() & (x.gsis_id.str.len() > 0)]
    x["unit_list"] = "O" if unit.startswith("off") else "D"
    longs.append(x)
pl = pd.concat(longs, ignore_index=True)
pl = pl.drop_duplicates(["game_id", "play_id", "gsis_id"])
pl["week"] = pl.game_id.map(g2.week).astype(int)
pl["home_team"] = pl.game_id.map(g2.home_team); pl["away_team"] = pl.game_id.map(g2.away_team)
ros = load_rosters(years=PART_SEASONS, cols=["season", "week", "gsis_id", "team", "position", "jersey_number"]).dropna(subset=["gsis_id"])
rw = ros.drop_duplicates(["gsis_id", "season", "week"], keep="last")
pl = pl.merge(rw[["gsis_id", "season", "week", "team"]].rename(columns={"team": "ros_team"}), on=["gsis_id", "season", "week"], how="left")
rs = ros.groupby(["gsis_id", "season"]).team.agg(lambda s: s.mode().iloc[0]).rename("ros_team_season")
pl = pl.merge(rs, left_on=["gsis_id", "season"], right_index=True, how="left")
in_game = lambda t: (t == pl.home_team) | (t == pl.away_team)
pl["ind_team"] = np.where(in_game(pl.ros_team), pl.ros_team, np.where(in_game(pl.ros_team_season), pl.ros_team_season, None))
# unit majority team among ids whose individual team is known
um = (pl.dropna(subset=["ind_team"]).groupby(["game_id", "play_id", "unit_list"]).ind_team
      .agg(lambda s: s.mode().iloc[0]).rename("unit_team"))
pl = pl.merge(um, left_on=["game_id", "play_id", "unit_list"], right_index=True, how="left")
other = lambda t: np.where(t == pl.home_team, pl.away_team, pl.home_team)
pos_fallback = np.where(pl.unit_list == "O", pl.possession_team, other(pl.possession_team))
pl["team"] = np.where(pl.ind_team.notna(), pl.ind_team, np.where(pl.unit_team.notna(), pl.unit_team, pos_fallback))
pl["team_src"] = np.where(pl.ind_team.notna(), "roster", np.where(pl.unit_team.notna(), "unit_majority", "possession_team"))
print("\nplayer-team source on exploded participation:")
print(pl.team_src.value_counts(normalize=True).round(4).to_string())
pure = pl.dropna(subset=["ind_team", "unit_team"])
print(f"unit purity (individual roster team == unit majority): {(pure.ind_team == pure.unit_team).mean():.4f}")
print(f"player rows with team not in game: {(~in_game(pl.team)).sum()}")
pl = pl[in_game(pl.team)].copy()
pl[["game_id", "play_id", "season", "week", "gsis_id", "team", "team_src", "unit_list"]].to_parquet(
    os.path.join(OUT, "_part_long.parquet"), index=False)
print(f"exploded participation rows: {len(pl):,}")

# ---------------- team_plays ----------------
rows = []
for t, other_t in (("home_team", "away_team"), ("away_team", "home_team")):
    x = pbp.copy(); x["team"] = x[t]; x["opp"] = x[other_t]; x["is_home"] = t == "home_team"
    rows.append(x)
tp = pd.concat(rows, ignore_index=True)
tp["unit"] = np.where(tp.posteam.isna(), None, np.where(tp.team == tp.posteam, "O", "D"))
tp["st_role"] = np.where(tp.is_st, np.where(tp.team == tp.kick_team, "kick", "return"), None)
isp = tp.team == tp.posteam
tp["team_wp"] = np.where(tp.posteam.isna(), np.nan, np.where(isp, tp.wp, 1 - tp.wp))
tp["team_vegas_wp"] = np.where(tp.posteam.isna(), np.nan, np.where(isp, tp.vegas_wp, 1 - tp.vegas_wp))
tp["team_score_diff"] = np.where(tp.posteam.isna(), np.nan, np.where(isp, tp.score_differential, -tp.score_differential))
cnt = pl.groupby(["game_id", "play_id", "team"]).size().rename("n_part")
tp = tp.merge(cnt, left_on=["game_id", "play_id", "team"], right_index=True, how="left")
tp["n_part"] = tp.n_part.fillna(0).astype("int16")
tp["has_part"] = tp.n_part > 0
pkeys = set(zip(part.game_id, part.play_id))
tp["part_row"] = [k in pkeys for k in zip(tp.game_id, tp.play_id)]
tp = tp.sort_values(["game_id", "team", "play_id"]).reset_index(drop=True)
tp["team_play_idx"] = tp.groupby(["game_id", "team"]).cumcount().astype("int32")
scr = ~tp.is_st & tp.unit.notna()
tp["side_idx"] = pd.Series(pd.NA, index=tp.index, dtype="Int32")
tp.loc[scr, "side_idx"] = tp[scr].groupby(["game_id", "team", "unit"]).cumcount().astype("int32")
tp["st_idx"] = pd.Series(pd.NA, index=tp.index, dtype="Int32")
tp.loc[tp.is_st, "st_idx"] = tp[tp.is_st].groupby(["game_id", "team"]).cumcount().astype("int32")
keep = ["game_id", "play_id", "season", "week", "season_type", "team", "opp", "is_home", "posteam", "unit", "is_st",
        "st_role", "play_type", "qtr", "fixed_drive", "game_seconds_remaining", "down", "ydstogo", "wp", "vegas_wp", "team_wp",
        "team_vegas_wp", "team_score_diff", "team_play_idx", "side_idx", "st_idx", "part_row", "has_part", "n_part"]
tp = tp[keep]
for c in ["season", "week", "play_id", "qtr"]:
    tp[c] = tp[c].astype("int32")
tp["fixed_drive"] = tp["fixed_drive"].astype("Int16")
for c in ["season_type", "team", "opp", "posteam", "unit", "st_role", "play_type"]:
    tp[c] = tp[c].astype("category")
for c in ["wp", "vegas_wp", "team_wp", "team_vegas_wp", "game_seconds_remaining", "team_score_diff", "down", "ydstogo"]:
    tp[c] = tp[c].astype("float32")
tp.to_parquet(os.path.join(TAB, "team_plays.parquet"), index=False)
print(f"\nwrote tables/team_plays.parquet: {len(tp):,} rows ({tp.game_id.nunique():,} games)")

# ---------------- participation coverage (plays, both teams counted once) ----------------
one = tp[tp.is_home & (tp.season >= 2016)].copy()
one["both"] = one.has_part & tp[~tp.is_home & (tp.season >= 2016)].set_index(["game_id", "play_id"]).has_part.reindex(
    list(zip(one.game_id, one.play_id))).values
print("\nparticipation coverage 2016-2023: share of plays with gsis ids for BOTH teams, by play type x season")
cov = one.pivot_table(index="play_type", columns="season", values="both", aggfunc="mean", observed=True).round(3)
cov["n_2016_23"] = one.groupby("play_type", observed=True).size()
print(cov.to_string())
allp = one.groupby("season").both.mean().round(4)
print("\nall play types:", allp.to_dict())
scrim = one[one.play_type.isin(["pass", "run"])].groupby("season").both.mean().round(4)
print("pass+run only:", scrim.to_dict())
cov.to_csv(os.path.join(OUT, "02_participation_coverage.csv"))
print("\nmean n_part per team on pass/run plays with participation:",
      round(tp[tp.has_part & tp.play_type.isin(["pass", "run"])].n_part.mean(), 3))
