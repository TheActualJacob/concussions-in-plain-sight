#!/usr/bin/env python3
"""05_linkage.py — linkage/coverage diagnostics + appearance columns on injury_episodes. NO OUTCOMES.

Adds to tables/injury_episodes.parquet (rewritten in place, same rows):
  appeared_w1 / appeared_bye   the player appears at all in game_id / game_id_bye (any source below)
  appear_src_w1                'participation' (2016+), 'snap_counts' (2013+), 'pbp_role' (named in any pbp
                               *_player_id column; the only source for 2009-2012), or None
  full_roster_source_w1        a source that lists every player who took a snap exists for that game (season >= 2013)
  game_id_a8                   faithful audit/a8 rule: game_id_bye when bye_applied AND appeared_bye, else game_id
Appearance is a yes/no linkage check only: no snap counts, exit timing or removal are read here."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apcommon import *

tee(os.path.join(OUT, "05_linkage.txt"))
ep = pd.read_parquet(os.path.join(TAB, "injury_episodes.parquet"))
ep = ep.drop(columns=[c for c in ep.columns if c.startswith("appear") or c in ("full_roster_source_w1", "game_id_a8")])

# appearance sources (yes/no only)
pg = pd.read_parquet(os.path.join(TAB, "player_games.parquet"),
                     columns=["game_id", "gsis_id", "in_snaps", "in_part", "offense_snaps", "defense_snaps", "st_snaps"])
pg = pg.dropna(subset=["gsis_id"])
snapped = (pg.offense_snaps.fillna(0) + pg.defense_snaps.fillna(0) + pg.st_snaps.fillna(0)) > 0
A_part = set(zip(pg.game_id[pg.in_part], pg.gsis_id[pg.in_part]))
A_snap = set(zip(pg.game_id[pg.in_snaps & snapped], pg.gsis_id[pg.in_snaps & snapped]))
idc = [c for c in pd.read_parquet(os.path.join(RAW_OLD, "pbp_2016.parquet")).columns if c.endswith("_player_id")]
pbp = load_pbp(cols=["game_id", "season"] + idc)
A_role = set()
for c in idc:
    x = pbp[["game_id", c]].dropna()
    A_role |= set(zip(x.game_id, x[c]))
del pbp


def src(g, p):
    if g is None or (isinstance(g, float) and np.isnan(g)):
        return None
    if (g, p) in A_part: return "participation"
    if (g, p) in A_snap: return "snap_counts"
    if (g, p) in A_role: return "pbp_role"
    return None


ep["appear_src_w1"] = [src(g, p) for g, p in zip(ep.game_id, ep.gsis_id)]
ep["appeared_w1"] = ep.appear_src_w1.notna()
ep["appeared_bye"] = [src(g, p) is not None for g, p in zip(ep.game_id_bye, ep.gsis_id)]
ep["full_roster_source_w1"] = ep.game_id.notna() & (ep.season >= 2013)
ep["part_data_w1"] = ep.game_id.notna() & (ep.season >= 2016)
ep["game_id_a8"] = np.where(ep.bye_applied & ep.appeared_bye, ep.game_id_bye, ep.game_id)
ep["appear_src_w1"] = ep.appear_src_w1.astype("category")
ep.to_parquet(os.path.join(TAB, "injury_episodes.parquet"), index=False)
print(f"rewrote tables/injury_episodes.parquet with appearance columns: {len(ep):,} rows")

p = ep[ep.spec == "primary"].copy()
p["era"] = np.select([p.season <= 2012, p.season <= 2015], ["2009-12 (pbp roles only)", "2013-15 (snap counts)"],
                     "2016-23 (participation)")
h = p[p.category == "HEAD"]

print("\n=== HEAD (concussion) episodes, linkage to the W-1 game (counts/shares only) ===")
t = h.groupby(["era"]).agg(episodes=("gsis_id", "size"), w1_team_game=("game_id", lambda s: s.notna().sum()),
                           appeared_w1=("appeared_w1", "sum"))
t["share_appeared_of_w1"] = (t.appeared_w1 / t.w1_team_game).round(3)
print(t.to_string())
print("\nby position group, 2016-2023 (participation era):")
h16 = h[h.season >= 2016]
t2 = h16.groupby("pos_group", observed=True).agg(
    episodes=("gsis_id", "size"), w1_team_game=("game_id", lambda s: s.notna().sum()),
    appeared_w1_any=("appeared_w1", "sum"),
    on_field_w1_participation=("appear_src_w1", lambda s: (s == "participation").sum()),
    a8_bye_added=("bye_applied", lambda s: int((s & h16.loc[s.index, "appeared_bye"]).sum())))
t2.loc["ALL"] = t2.sum()
t2["share_on_field_of_episodes"] = (t2.on_field_w1_participation / t2.episodes).round(3)
print(t2.to_string())
t2.to_csv(os.path.join(OUT, "05_head_linkage_2016_2023.csv"))
print("\nby position group, 2013-2023 (snap-count era, appeared in snap counts or participation):")
h13 = h[h.season >= 2013]
t3 = h13.groupby("pos_group", observed=True).agg(episodes=("gsis_id", "size"), w1_team_game=("game_id", lambda s: s.notna().sum()),
                                                 appeared_w1=("appeared_w1", "sum"))
t3.loc["ALL"] = t3.sum()
print(t3.to_string())
print("\nby position group, 2009-2023 (all; 2009-12 appearance from pbp roles only, undercounts linemen):")
t4 = h.groupby("pos_group", observed=True).agg(episodes=("gsis_id", "size"), w1_team_game=("game_id", lambda s: s.notna().sum()),
                                               appeared_w1=("appeared_w1", "sum"))
t4.loc["ALL"] = t4.sum()
print(t4.to_string())

print("\nHEAD episodes 2016-2023 appearing in W-1 game (participation), by position group x season:")
print(pd.crosstab(h16[h16.appear_src_w1 == "participation"].pos_group,
                  h16[h16.appear_src_w1 == "participation"].season, margins=True).to_string())

print("\n=== all categories (spec=primary), 2016-2023: episodes / W-1 team game / appeared (not superseded) ===")
c16 = p[(p.season >= 2016)]
t5 = c16.groupby("category", observed=True).agg(
    episodes=("gsis_id", "size"), w1_team_game=("game_id", lambda s: s.notna().sum()),
    appeared_w1=("appeared_w1", "sum"),
    appeared_not_superseded=("appeared_w1", lambda s: int((s & c16.loc[s.index, "superseded_strict"].isna()).sum())))
print(t5.to_string())
print("\nby category x position group (appeared in W-1 game, 2016-2023, not superseded):")
ok = c16[c16.appeared_w1 & c16.superseded_strict.isna()]
print(pd.crosstab(ok.category, ok.pos_group, margins=True).to_string())

# ---------------- ID match rates ----------------
print("\n=== ID linkage ===")
inj = load_injuries()
ros = load_rosters(cols=["season", "week", "gsis_id"])
rk = set(zip(ros.gsis_id, ros.season))
pl = load_players()
inj["in_roster_season"] = [(g, s) in rk for g, s in zip(inj.gsis_id, inj.season)]
inj["in_players"] = inj.gsis_id.isin(set(pl.gsis_id))
inj["pos_group"] = pos_group(inj.position)
print("injury-report gsis_id found in weekly rosters (same season), by position group:")
print(inj.groupby("pos_group").in_roster_season.mean().round(4).to_string())
print(f"overall roster {inj.in_roster_season.mean():.4f} | players.parquet {inj.in_players.mean():.4f}")
pp = pd.read_parquet(os.path.join(TAB, "player_plays.parquet"), columns=["gsis_id", "season", "team_src", "position"])
print(f"participation gsis ids with a weekly-roster team: {(pp.team_src == 'roster').mean():.4f}; "
      f"position missing: {pp.position.isna().mean():.4f}")
print("participation gsis ids found in players.parquet:", round(pp.gsis_id.astype(str).isin(set(pl.gsis_id)).mean(), 4))
