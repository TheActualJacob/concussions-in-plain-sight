#!/usr/bin/env python3
"""03_player_plays.py — one row per player per play on the field, 2016-2023 (participation x pbp).
DATA LAYER ONLY, no outcomes. Written as one parquet file, one row group per season.

Role flags come from the pbp *_player_id columns. Injury mention:
  inj_mention        frozen prereg regex PAT ('TEAM-##-F.Last was injured') on this play's desc, with the
                     captured name equal (lower-case) to this player's pbp-style name — the S2 approach of
                     prereg/final_run.py::mention(), applied to every player on the field.
                     pbp-style name = most frequent *_player_name paired with his gsis id in 2016-2023 pbp;
                     fallback first initial + '.' + last name from the weekly roster.
  inj_mention_jersey looser regex (also catches 'Jos.Allen'-style names) matched on team code + jersey
                     number (weekly roster jersey) instead of name."""
import sys, os
import pyarrow as pa, pyarrow.parquet as pq
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apcommon import *

tee(os.path.join(OUT, "03_player_plays.txt"))
verify_frozen()
ROLES = {
    "is_passer": ["passer_player_id"], "is_rusher": ["rusher_player_id"], "is_receiver": ["receiver_player_id"],
    "is_lateral_carrier": ["lateral_rusher_player_id", "lateral_receiver_player_id"],
    "solo_tackle": ["solo_tackle_1_player_id", "solo_tackle_2_player_id"],
    "assist_tackle": ["assist_tackle_1_player_id", "assist_tackle_2_player_id", "assist_tackle_3_player_id",
                      "assist_tackle_4_player_id", "tackle_with_assist_1_player_id", "tackle_with_assist_2_player_id"],
    "tfl": ["tackle_for_loss_1_player_id", "tackle_for_loss_2_player_id"],
    "sack_player": ["sack_player_id", "half_sack_1_player_id", "half_sack_2_player_id"],
    "qb_hit_player": ["qb_hit_1_player_id", "qb_hit_2_player_id"],
    "forced_fumble": ["forced_fumble_player_1_player_id", "forced_fumble_player_2_player_id"],
    "fumbled": ["fumbled_1_player_id", "fumbled_2_player_id"],
    "interception": ["interception_player_id"],
    "pass_defense": ["pass_defense_1_player_id", "pass_defense_2_player_id"],
    "penalty_player": ["penalty_player_id"],
    "kick_returner": ["kickoff_returner_player_id"], "punt_returner": ["punt_returner_player_id"],
}
IDCOLS = sorted({c for v in ROLES.values() for c in v})
NAMECOLS = [c.replace("_player_id", "_player_name") for c in IDCOLS]
BASE = ["game_id", "play_id", "season", "week", "posteam", "defteam", "play_type", "special_teams_play", "qtr",
        "game_seconds_remaining", "down", "ydstogo", "score_differential", "wp", "vegas_wp", "sack", "qb_hit",
        "penalty", "penalty_type", "penalty_team", "desc", "fixed_drive", "complete_pass", "touchdown",
        "out_of_bounds", "fumble", "yards_gained"]

pl_all = pd.read_parquet(os.path.join(OUT, "_part_long.parquet"))
pl_all = guard(pl_all)
tp = pd.read_parquet(os.path.join(TAB, "team_plays.parquet"),
                     columns=["game_id", "play_id", "team", "unit", "is_st", "st_role", "team_wp", "team_vegas_wp",
                              "team_score_diff"])
tp = tp[tp.game_id.str[:4].astype(int) >= 2016]
ros = load_rosters(years=PART_SEASONS, cols=["season", "week", "gsis_id", "team", "position", "jersey_number",
                                             "first_name", "last_name", "football_name"]).dropna(subset=["gsis_id"])
rw = ros.drop_duplicates(["gsis_id", "season", "week"], keep="last")
rpos_season = ros.groupby(["gsis_id", "season"]).position.agg(lambda s: s.mode().iloc[0] if s.notna().any() else None)
players = load_players().set_index("gsis_id")

# ---- pbp-style names (2016-2023) ----
pbp_names = load_pbp(years=PART_SEASONS, cols=IDCOLS + NAMECOLS + ["season"])
nm = pd.concat([pbp_names[[i, n]].rename(columns={i: "gsis_id", n: "nm"}) for i, n in zip(IDCOLS, NAMECOLS)]).dropna()
nmap = nm.groupby("gsis_id").nm.agg(lambda s: s.mode().iloc[0])
del pbp_names, nm
fb = rw.drop_duplicates("gsis_id", keep="last").set_index("gsis_id")
fallback_nm = (fb.football_name.fillna(fb.first_name).str[0] + "." + fb.last_name)
name_of = nmap.combine_first(fallback_nm).str.lower()
print(f"pbp-style names: {len(nmap):,} from pbp, {len(fallback_nm.index.difference(nmap.index)):,} roster-fallback")

writer, total, diag = None, 0, []
for y in PART_SEASONS:
    pbp = load_pbp(years=[y], cols=BASE + IDCOLS)
    pl = pl_all[pl_all.season == y].drop(columns=["season", "week"])
    x = pl.merge(pbp[BASE].drop(columns=["defteam"]), on=["game_id", "play_id"], how="inner")
    x = x.merge(tp, on=["game_id", "play_id", "team"], how="left")
    # roles
    rl = pd.concat([pbp[["game_id", "play_id", c]].rename(columns={c: "gsis_id"}).assign(role=r)
                    for r, cs in ROLES.items() for c in cs]).dropna(subset=["gsis_id"]).drop_duplicates()
    rl["v"] = True
    rf = rl.pivot_table(index=["game_id", "play_id", "gsis_id"], columns="role", values="v", aggfunc="any", fill_value=False)
    x = x.merge(rf, left_on=["game_id", "play_id", "gsis_id"], right_index=True, how="left")
    for r in ROLES:
        x[r] = x[r].fillna(False).astype(bool) if r in x else False
    # role ids not found among on-field ids (linkage diagnostic)
    onf = set(zip(x.game_id, x.play_id, x.gsis_id))
    rl_part = rl[rl.set_index(["game_id", "play_id"]).index.isin(pd.MultiIndex.from_arrays([x.game_id, x.play_id]))]
    miss = sum(k not in onf for k in zip(rl_part.game_id, rl_part.play_id, rl_part.gsis_id))
    x["sack"] = x["sack"].fillna(0).astype(bool); x["qb_hit"] = x["qb_hit"].fillna(0).astype(bool)
    x["sacked_qb"] = x.is_passer & x.sack
    x["passer_hit"] = x.is_passer & x.qb_hit
    x["penalty_type_own"] = np.where(x.penalty_player, x.penalty_type, None)
    x["penalty_on_team"] = (x.penalty == 1) & (fix_team(x.penalty_team) == x.team)
    x["penalty_by"] = np.where(x.penalty != 1, None, np.where(fix_team(x.penalty_team) == x.team, "own", "opp"))
    tk = pbp[["game_id", "play_id"]].copy()
    tk["tackle_on_play"] = pbp[ROLES["solo_tackle"] + ROLES["assist_tackle"]].notna().any(axis=1)
    x = x.merge(tk, on=["game_id", "play_id"], how="left")
    for c in ["complete_pass", "touchdown", "out_of_bounds", "fumble"]:
        x[c] = x[c].fillna(0).astype(bool)
    # position
    x = x.merge(rw[rw.season == y][["gsis_id", "week", "position", "jersey_number"]], on=["gsis_id", "week"], how="left")
    ps = x.position.isna()
    x.loc[ps, "position"] = [rpos_season.get((g, y)) for g in x.gsis_id[ps]]
    ps = x.position.isna()
    x.loc[ps, "position"] = x.gsis_id[ps].map(players.position)
    x["pos_group"] = pos_group(x.position)
    # injury mention
    d = pbp[pbp.desc.fillna("").str.contains("was injured")][["game_id", "play_id", "desc"]]
    m1 = [(g, p, mm.group(3).strip().lower()) for g, p, s in zip(d.game_id, d.play_id, d.desc) for mm in PAT.finditer(s)]
    m2 = [(g, p, TEAM_MAP.get(mm.group(1), mm.group(1)), int(mm.group(2))) for g, p, s in zip(d.game_id, d.play_id, d.desc)
          for mm in PAT_LOOSE.finditer(s)]
    s1, s2 = set(m1), set(m2)
    x["pbp_name"] = x.gsis_id.map(name_of)
    x["inj_mention"] = [(g, p, n) in s1 for g, p, n in zip(x.game_id, x.play_id, x.pbp_name)]
    jn = x.jersey_number.fillna(-1).astype(int)
    x["inj_mention_jersey"] = [(g, p, t, j) in s2 for g, p, t, j in zip(x.game_id, x.play_id, x.team, jn)]
    pk = set(zip(x.game_id, x.play_id))
    hit1 = set(zip(x.game_id[x.inj_mention], x.play_id[x.inj_mention], x.pbp_name[x.inj_mention]))
    hit2 = set(zip(x.game_id[x.inj_mention_jersey], x.play_id[x.inj_mention_jersey], x.team[x.inj_mention_jersey],
                   jn[x.inj_mention_jersey]))
    diag.append(dict(season=y, plays_with_injured_text=len(d), loose_matches=len(s2),
                     loose_on_part_play=sum((g, p) in pk for g, p, _, _ in s2), loose_matched_jersey=len(hit2),
                     pat_matches=len(s1), pat_on_part_play=sum((g, p) in pk for g, p, _ in s1), pat_matched_name=len(hit1),
                     role_ids_on_part_plays=len(rl_part), role_ids_not_on_field=miss,
                     rows=len(x), pos_missing=int(x.position.isna().sum())))
    x["side"] = np.where(x.team == x.posteam, "O", np.where(x.posteam.isna(), None, "D"))
    x["poss_wp"], x["poss_vegas_wp"] = x.wp, x.vegas_wp
    cols = (["game_id", "play_id", "season", "week", "team", "side", "is_st", "st_role", "gsis_id", "position", "pos_group",
             "play_type", "qtr", "game_seconds_remaining", "down", "ydstogo", "posteam", "poss_wp", "poss_vegas_wp",
             "team_wp", "team_vegas_wp", "team_score_diff", "sack", "qb_hit", "sacked_qb", "passer_hit"]
            + list(ROLES) + ["penalty_type_own", "penalty_on_team", "penalty_type", "penalty_by", "fixed_drive",
                             "complete_pass", "touchdown", "out_of_bounds", "fumble", "yards_gained", "tackle_on_play",
                             "inj_mention", "inj_mention_jersey", "team_src"])
    x = x[cols].sort_values(["game_id", "play_id", "team", "gsis_id"]).reset_index(drop=True)
    x["season"] = x.season.astype("int32"); x["week"] = x.week.astype("int16"); x["play_id"] = x.play_id.astype("int32")
    x["qtr"] = x.qtr.astype("int8"); x["is_st"] = x.is_st.fillna(False).astype(bool)
    x["fixed_drive"] = x.fixed_drive.astype("Int16")
    x["tackle_on_play"] = x.tackle_on_play.fillna(False).astype(bool)
    for c in ["yards_gained", "game_seconds_remaining", "down", "ydstogo", "poss_wp", "poss_vegas_wp", "team_wp", "team_vegas_wp", "team_score_diff"]:
        x[c] = x[c].astype("float32")
    for c in ["game_id", "team", "side", "st_role", "gsis_id", "position", "pos_group", "play_type", "posteam",
              "penalty_type_own", "penalty_type", "penalty_by", "team_src"]:
        x[c] = x[c].astype(str).replace({"None": None, "nan": None})
        x[c] = x[c].astype("category")
    t = pa.Table.from_pandas(x, preserve_index=False)
    t = t.cast(pa.schema([pa.field(f.name, pa.dictionary(pa.int32(), pa.string())) if pa.types.is_dictionary(f.type) else f
                          for f in t.schema]))
    if writer is None:
        schema = t.schema
        writer = pq.ParquetWriter(os.path.join(TAB, "player_plays.parquet"), schema, compression="zstd")
    writer.write_table(t.cast(schema))
    total += len(x)
    print(f"{y}: {len(x):,} player-play rows")
writer.close()
print(f"\nwrote tables/player_plays.parquet: {total:,} rows, "
      f"{os.path.getsize(os.path.join(TAB, 'player_plays.parquet')) / 1e6:.1f} MB")
dg = pd.DataFrame(diag)
print("\nlinkage diagnostics (no outcome content):")
print(dg.to_string(index=False))
dg.to_csv(os.path.join(OUT, "03_linkage.csv"), index=False)
