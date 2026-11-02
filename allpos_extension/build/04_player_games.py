#!/usr/bin/env python3
"""04_player_games.py — one row per player-game, 2012-2023. DATA LAYER ONLY, no outcomes.

Base rows = PFR snap counts (nflverse snap_counts; 2012 file is empty, so 2013-2023) UNION participation
player-games 2016-2023 that have no snap-count row. Flags in_snaps / in_part.

Linkage pfr_player_id -> gsis_id: (1) players.parquet pfr_id, (2) weekly-roster pfr_id, (3) normalised
full name + team + season against the weekly roster (unique match only).

Building blocks stored, NOT summarised by injury status or game state (pre-spec comes first):
  snap counts and shares; team total snaps; prior-4-games snap-share baselines (shifted, no leakage);
  participation first/last on-field play, plays-after-last on his side; injury-report status in weeks
  G and G+1; next-week new-episode flags per category (strict W-1 key = frozen rule) and BYE flags."""
import sys, os, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apcommon import *

tee(os.path.join(OUT, "04_player_games.txt"))

# ---------------- snap counts + linkage ----------------
snap = load_snaps()
print(f"snap_counts rows: {len(snap):,}; per season: {snap.season.value_counts().sort_index().to_dict()}")
players = load_players()
m1 = players.dropna(subset=["pfr_id"]).set_index("pfr_id").gsis_id
ros = load_rosters(cols=["season", "week", "gsis_id", "team", "pfr_id", "full_name", "first_name", "last_name",
                         "football_name", "position", "depth_chart_position", "jersey_number"]).dropna(subset=["gsis_id"])
r2 = ros.dropna(subset=["pfr_id"]).drop_duplicates("pfr_id", keep="last").set_index("pfr_id").gsis_id


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[\.\'\-,]", "", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


rn = ros[["gsis_id", "season", "team", "full_name", "first_name", "football_name", "last_name"]].drop_duplicates()
cand = pd.concat([rn.assign(n=rn.full_name.map(norm)),
                  rn.assign(n=(rn.first_name.fillna("") + " " + rn.last_name.fillna("")).map(norm)),
                  rn.assign(n=(rn.football_name.fillna("") + " " + rn.last_name.fillna("")).map(norm))])
cand = cand[["n", "team", "season", "gsis_id"]].drop_duplicates()
uniq = cand.groupby(["n", "team", "season"]).gsis_id.agg(lambda s: s.iloc[0] if s.nunique() == 1 else None).dropna()

snap["gsis_id"] = snap.pfr_player_id.map(m1)
snap["link_method"] = np.where(snap.gsis_id.notna(), "players_pfr", None)
f = snap.gsis_id.isna()
snap.loc[f, "gsis_id"] = snap.pfr_player_id[f].map(r2)
snap.loc[f & snap.gsis_id.notna(), "link_method"] = "roster_pfr"
f = snap.gsis_id.isna()
snap.loc[f, "gsis_id"] = [uniq.get((norm(n), t, s)) for n, t, s in zip(snap.player[f], snap.team[f], snap.season[f])]
snap.loc[f & snap.gsis_id.notna(), "link_method"] = "name_team_season"
snap["link_method"] = snap.link_method.fillna("unlinked")
snap["pos_snap"] = snap.position.str.split("/").str[0]
snap["pos_group_snap"] = pos_group(snap.pos_snap)
print("\nlink method shares:", snap.link_method.value_counts(normalize=True).round(4).to_dict())
mr = snap.assign(linked=snap.gsis_id.notna()).pivot_table(index="pos_group_snap", columns="season", values="linked", aggfunc="mean").round(4)
mr["ALL"] = snap.assign(linked=snap.gsis_id.notna()).groupby("pos_group_snap").gsis_id.apply(lambda s: s.notna().mean()).round(4)
print("\nsnap-count -> gsis match rate by position group x season:")
print(mr.to_string())
print("overall:", round(snap.gsis_id.notna().mean(), 4))
mr.to_csv(os.path.join(OUT, "04_snap_link_rate.csv"))
dup = snap.dropna(subset=["gsis_id"]).duplicated(["game_id", "gsis_id"]).sum()
print(f"duplicate (game_id, gsis_id) after linkage: {dup}")
if dup:
    lk = snap[snap.gsis_id.notna()].sort_values("link_method").drop_duplicates(["game_id", "gsis_id"], keep="first")
    snap = pd.concat([lk, snap[snap.gsis_id.isna()]], ignore_index=True)

# team totals: mode of round(snaps / pct) over rows with pct >= 0.2
for u in ("offense", "defense", "st"):
    k = snap[snap[f"{u}_pct"] >= 0.2]
    est = (k[f"{u}_snaps"] / k[f"{u}_pct"]).round()
    tt = est.groupby([k.game_id, k.team]).agg(lambda s: s.mode().iloc[0]).rename(f"team_{u}_snaps")
    snap = snap.merge(tt, left_on=["game_id", "team"], right_index=True, how="left")

# prior-4 baselines (games he played = his snap-count rows, ordered by season, week)
snap["pkey"] = snap.gsis_id.fillna("pfr:" + snap.pfr_player_id)
snap = snap.sort_values(["pkey", "season", "week"]).reset_index(drop=True)
for u in ("offense", "defense", "st"):
    g = snap.groupby("pkey")[f"{u}_pct"]
    snap[f"{u}_pct_prev4"] = g.transform(lambda s: s.shift(1).rolling(4, min_periods=1).mean()).astype("float32")
    gs = snap.groupby(["pkey", "season"])[f"{u}_pct"]
    snap[f"{u}_pct_prev4_ss"] = gs.transform(lambda s: s.shift(1).rolling(4, min_periods=1).mean()).astype("float32")
snap["prev4_n"] = snap.groupby("pkey").cumcount().clip(upper=4).astype("int8")
snap["prev4_ss_n"] = snap.groupby(["pkey", "season"]).cumcount().clip(upper=4).astype("int8")
snap["in_snaps"] = True

# ---------------- participation player-games ----------------
pp = pd.read_parquet(os.path.join(TAB, "player_plays.parquet"),
                     columns=["game_id", "play_id", "season", "week", "team", "side", "is_st", "gsis_id",
                              "game_seconds_remaining"])
pp = guard(pp)
for c in ["game_id", "team", "side", "gsis_id"]:
    pp[c] = pp[c].astype(str)
pp["unit"] = np.where(pp.is_st, "ST", pp.side)
cnt = pp.pivot_table(index=["game_id", "gsis_id", "team", "season", "week"], columns="unit", values="play_id",
                     aggfunc="size", fill_value=0)
cnt = cnt.rename(columns={"O": "part_n_off", "D": "part_n_def", "ST": "part_n_st"}).reset_index()
for c in ["part_n_off", "part_n_def", "part_n_st"]:
    if c not in cnt: cnt[c] = 0
cnt["part_side"] = np.where((cnt.part_n_off == 0) & (cnt.part_n_def == 0), "ST",
                            np.where(cnt.part_n_off >= cnt.part_n_def, "O", "D"))
pp = pp.merge(cnt[["game_id", "gsis_id", "part_side"]], on=["game_id", "gsis_id"])
sel = pp[pp.unit == pp.part_side]
fl = sel.sort_values("play_id").groupby(["game_id", "gsis_id"]).agg(
    part_first_play_id=("play_id", "first"), part_last_play_id=("play_id", "last"),
    part_first_gsr=("game_seconds_remaining", "first"), part_last_gsr=("game_seconds_remaining", "last")).reset_index()
fa = pp.groupby(["game_id", "gsis_id"]).play_id.agg(part_first_play_any="min", part_last_play_any="max").reset_index()
cnt = cnt.merge(fl, on=["game_id", "gsis_id"]).merge(fa, on=["game_id", "gsis_id"])
# team plays on his side after his last play on that side
tp = pd.read_parquet(os.path.join(TAB, "team_plays.parquet"),
                     columns=["game_id", "play_id", "team", "unit", "is_st", "has_part", "season"])
tp = tp[tp.season >= 2016].copy()
for c in ["game_id", "team", "unit"]:
    tp[c] = tp[c].astype(str)
tp["u"] = np.where(tp.is_st, "ST", tp.unit)
tp = tp[tp.u.isin(["O", "D", "ST"])]
seq = {k: (v.play_id.values, v.has_part.values) for k, v in tp.sort_values("play_id").groupby(["game_id", "team", "u"])}
after_all, after_part, tot_all, tot_part, started = [], [], [], [], []
for r in cnt.itertuples():
    pid, hp = seq.get((r.game_id, r.team, r.part_side), (np.array([]), np.array([], bool)))
    a = pid > r.part_last_play_id
    after_all.append(int(a.sum())); after_part.append(int((a & hp).sum()))
    tot_all.append(len(pid)); tot_part.append(int(hp.sum()))
    fp = pid[hp][0] if hp.any() else -1
    started.append(bool(r.part_first_play_id == fp) if r.part_side in ("O", "D") else False)
cnt["team_side_plays_after_last_all"] = np.array(after_all, dtype="int16")
cnt["team_side_plays_after_last_part"] = np.array(after_part, dtype="int16")
cnt["team_side_plays_all"] = np.array(tot_all, dtype="int16")
cnt["team_side_plays_part"] = np.array(tot_part, dtype="int16")
cnt["part_started"] = started
cnt["in_part"] = True
del pp, sel

# ---------------- union ----------------
sk = snap.rename(columns={"position": "pos_snap_raw"})
pg = sk.merge(cnt.drop(columns=["season", "week"]).rename(columns={"team": "team_part"}),
              on=["game_id", "gsis_id"], how="outer")
pg["in_snaps"] = pg.in_snaps.fillna(False).astype(bool); pg["in_part"] = pg.in_part.fillna(False).astype(bool)
pg["team"] = pg.team.fillna(pg.team_part)
gm = load_pbp(cols=["game_id", "season", "week", "season_type", "home_team", "away_team"]).drop_duplicates("game_id").set_index("game_id")
pg["opponent"] = pg.opponent.fillna(pd.Series(np.where(pg.team == pg.game_id.map(gm.home_team), pg.game_id.map(gm.away_team),
                                                       pg.game_id.map(gm.home_team)), index=pg.index))
pg["player"] = pg.player.fillna(pg.gsis_id.map(ros.drop_duplicates("gsis_id", keep="last").set_index("gsis_id").full_name))
pg["season"] = pg.game_id.map(gm.season).astype("int32"); pg["week"] = pg.game_id.map(gm.week).astype("int16")
pg["season_type"] = pg.game_id.map(gm.season_type)
pg = guard(pg)
print(f"\nplayer-games: {len(pg):,} | snaps-only {(pg.in_snaps & ~pg.in_part).sum():,} | part-only "
      f"{(~pg.in_snaps & pg.in_part).sum():,} | both {(pg.in_snaps & pg.in_part).sum():,}")
print("team disagreement snaps vs participation (both present):",
      int(((pg.team_part.notna()) & pg.in_snaps & (pg.team != pg.team_part)).sum()))

# positions
rw = ros.drop_duplicates(["gsis_id", "season", "week"], keep="last")
pg = pg.merge(rw[["gsis_id", "season", "week", "position", "depth_chart_position"]].rename(
    columns={"position": "pos_roster", "depth_chart_position": "pos_depth_chart"}),
              on=["gsis_id", "season", "week"], how="left")
rs = ros.groupby(["gsis_id", "season"]).position.agg(lambda s: s.mode().iloc[0] if s.notna().any() else None)
f = pg.pos_roster.isna() & pg.gsis_id.notna()
pg.loc[f, "pos_roster"] = [rs.get((g, s)) for g, s in zip(pg.gsis_id[f], pg.season[f])]
pg["position"] = pg.pos_roster.fillna(pg.pos_snap).fillna(pg.gsis_id.map(players.set_index("gsis_id").position))
pg["pos_group"] = pos_group(pg.position)

# injury report status weeks G and G+1
inj = load_injuries()
iw = inj.drop_duplicates(["gsis_id", "season", "week"], keep="last").set_index(["gsis_id", "season", "week"])
for tag, off in (("w", 0), ("next", 1)):
    k = list(zip(pg.gsis_id, pg.season, pg.week + off))
    sub = iw.reindex(k)
    pg[f"inj_listed_{tag}"] = sub.report_status.notna().values | sub.practice_status.notna().values | sub.report_primary_injury.notna().values
    pg[f"inj_game_status_{tag}"] = sub.report_status.values
    pg[f"inj_practice_status_{tag}"] = sub.practice_status.values
    pg[f"inj_primary_{tag}"] = sub.report_primary_injury.values

# next-week new-episode flags
ep = pd.read_parquet(os.path.join(TAB, "injury_episodes.parquet"))
CATN = {"HEAD": "head", "HEAD-OTHER": "headother", "LOWER": "lower", "UPPER": "upper", "TORSO": "torso",
        "RESIDUAL": "residual", "EXCLUDED": "excluded"}
k = list(zip(pg.gsis_id, pg.season, pg.week))
for spec, sfx in (("primary", ""), ("anyfield", "_any")):
    for cat, cn in CATN.items():
        e = ep[(ep.spec == spec) & (ep.category == cat)]
        ks = set(zip(e.gsis_id, e.season, e.attr_week_strict))
        pg[f"newep_next_{cn}{sfx}"] = [x in ks for x in k]
        if spec == "primary":
            eb = e[e.bye_applied]
            kb = set(zip(eb.gsis_id, eb.season, eb.attr_week_bye))
            pg[f"newep_bye_{cn}"] = [x in kb for x in k]
pg["attr_top_strict"] = np.select(
    [pg.newep_next_head, pg.newep_next_headother,
     pg.newep_next_lower | pg.newep_next_upper | pg.newep_next_torso | pg.newep_next_residual, pg.newep_next_excluded],
    ["HEAD", "HEAD-OTHER", "BODY", "EXCLUDED"], default="NONE")

cols = (["game_id", "season", "week", "season_type", "team", "opponent", "gsis_id", "pfr_player_id", "player", "link_method",
         "pos_snap", "pos_roster", "pos_depth_chart", "position", "pos_group", "in_snaps", "in_part",
         "offense_snaps", "offense_pct", "defense_snaps", "defense_pct", "st_snaps", "st_pct",
         "team_offense_snaps", "team_defense_snaps", "team_st_snaps",
         "offense_pct_prev4", "defense_pct_prev4", "st_pct_prev4", "prev4_n",
         "offense_pct_prev4_ss", "defense_pct_prev4_ss", "st_pct_prev4_ss", "prev4_ss_n",
         "part_n_off", "part_n_def", "part_n_st", "part_side", "part_started", "part_first_play_id", "part_last_play_id",
         "part_first_gsr", "part_last_gsr", "part_first_play_any", "part_last_play_any",
         "team_side_plays_all", "team_side_plays_part", "team_side_plays_after_last_all", "team_side_plays_after_last_part",
         "inj_listed_w", "inj_game_status_w", "inj_practice_status_w", "inj_primary_w",
         "inj_listed_next", "inj_game_status_next", "inj_practice_status_next", "inj_primary_next"]
        + [c for c in pg.columns if c.startswith("newep_")] + ["attr_top_strict"])
pg = pg[cols].sort_values(["season", "week", "game_id", "team", "gsis_id"]).reset_index(drop=True)
for c in ["season_type", "team", "opponent", "link_method", "pos_snap", "pos_roster", "pos_depth_chart", "position", "pos_group", "part_side",
          "inj_game_status_w", "inj_practice_status_w", "inj_game_status_next", "inj_practice_status_next", "attr_top_strict"]:
    pg[c] = pg[c].astype("category")
for c in ["offense_snaps", "defense_snaps", "st_snaps", "team_offense_snaps", "team_defense_snaps", "team_st_snaps",
          "part_n_off", "part_n_def", "part_n_st", "part_first_play_id", "part_last_play_id", "part_first_play_any",
          "part_last_play_any", "team_side_plays_all", "team_side_plays_part", "team_side_plays_after_last_all",
          "team_side_plays_after_last_part"]:
    pg[c] = pg[c].astype("Int32")
for c in ["offense_pct", "defense_pct", "st_pct", "part_first_gsr", "part_last_gsr"]:
    pg[c] = pg[c].astype("float32")
pg["part_started"] = pg.part_started.astype("boolean")
pg.to_parquet(os.path.join(TAB, "player_games.parquet"), index=False)
print(f"\nwrote tables/player_games.parquet: {len(pg):,} rows, "
      f"{os.path.getsize(os.path.join(TAB, 'player_games.parquet')) / 1e6:.1f} MB")
print("rows by season:", pg.season.value_counts().sort_index().to_dict())
print("gsis_id missing:", int(pg.gsis_id.isna().sum()))
print("position group (all rows):", pg.pos_group.value_counts().to_dict())
miss = pg.isna().mean().round(3)
print("\nmissingness (share NA) for columns with any NA:")
print(miss[miss > 0].to_string())
