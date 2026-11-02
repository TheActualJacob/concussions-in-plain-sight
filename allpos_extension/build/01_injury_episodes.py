#!/usr/bin/env python3
"""01_injury_episodes.py — all-position injury episodes 2009-2023 (DATA LAYER ONLY, no outcomes).

Categories: HEAD (frozen 3-field concussion flag + frozen collapse, prepare.py), HEAD-OTHER, LOWER,
UPPER, TORSO, RESIDUAL (explore_otherinj PRESPEC §1.2, classify() verbatim) and EXCLUDED
(explicit non-injury reasons). Two field specs: 'primary' (report_primary_injury only, non-HEAD)
and 'anyfield' (any of the three prepare.py fields, each classified separately). HEAD is the same
frozen set in both specs.

Attribution (PRESPEC §1.4 at the player level):
  strict W-1   game_id      = the player's team's game in week start_week-1 (team = his weekly-roster
                              team that week, else the listing team); null if that team had no game.
  BYE (a8)     game_id_bye  = game_id if not null; else, if the team had NO game in W-1, its game in W-2.
                              a8 additionally requires that the player appeared in the W-2 game; that
                              appearance flag is added by 05_linkage.py (appeared_bye).
Precedence HEAD > HEAD-OTHER > body (LOWER/UPPER/TORSO/RESIDUAL) on the attributed key
(gsis_id, season, attributed week), separately for strict and BYE. EXCLUDED is outside the hierarchy.
Check: QB HEAD episodes reproduce tables/conc_episodes.parquet (2009-2023 rows)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apcommon import *

tee(os.path.join(OUT, "01_injury_episodes.txt"))
verify_frozen()
inj = load_injuries()
print(f"injury rows 2009-2023: {len(inj):,}; seasons {inj.season.min()}-{inj.season.max()}")

FIELDS = {"primary": ["report_primary_injury"],
          "anyfield": ["report_primary_injury", "report_secondary_injury", "practice_primary_injury"]}


def first_strings(conc):
    f = conc.groupby("episode_id")[["report_primary_injury", "report_secondary_injury", "practice_primary_injury",
                                    "practice_status"]].first()
    return f.reset_index(drop=True)


def build(mask, cat, spec):
    ep, conc = collapse(inj[mask])
    fs = first_strings(conc)
    ep = pd.concat([ep, fs.rename(columns=lambda c: "first_" + c)], axis=1)
    # new-episode rule check (PRESPEC §1.3): start row <=> no same-category listing in W-1 or W-2
    wk = set(zip(conc.gsis_id, conc.season, conc.week))
    st = conc[conc.gap > 2]; co = conc[conc.gap <= 2]
    bad = sum(((r.gsis_id, r.season, r.week - 1) in wk) or ((r.gsis_id, r.season, r.week - 2) in wk) for r in st.itertuples())
    bad2 = sum(not (((r.gsis_id, r.season, r.week - 1) in wk) or ((r.gsis_id, r.season, r.week - 2) in wk)) for r in co.itertuples())
    assert bad == 0 and bad2 == 0, (cat, spec, bad, bad2)
    ep["category"], ep["spec"] = cat, spec
    return ep


parts = []
head = build(conc_mask(inj), "HEAD", "primary")
parts += [head, head.assign(spec="anyfield")]
for spec, fields in FIELDS.items():
    cls = {f: inj[f].map(classify) for f in fields}
    for c in CATS:
        m = np.logical_or.reduce([cls[f].map(lambda s, c=c: c in s).values for f in fields])
        parts.append(build(pd.Series(m, index=inj.index), c, spec))
    m = np.logical_or.reduce([inj[f].map(is_excluded).values for f in fields])
    parts.append(build(pd.Series(m, index=inj.index), "EXCLUDED", spec))
ep = pd.concat(parts, ignore_index=True)
for c in ["season", "start_week", "end_week", "n_weeks"]:
    ep[c] = ep[c].astype("int32")
ep["team"] = fix_team(ep["team"])
print("new-episode rule check passed for every category/spec")

# ---------------- QB HEAD reproduction ----------------
fz = load_frozen_conc_episodes()
key = ["gsis_id", "season", "start_week", "end_week", "n_weeks", "position"]
mine = head[key].copy(); mine[["season", "start_week", "end_week", "n_weeks"]] = mine[["season", "start_week", "end_week", "n_weeks"]].astype(int)
theirs = fz[key].copy(); theirs[["start_week", "end_week", "n_weeks"]] = theirs[["start_week", "end_week", "n_weeks"]].astype(int)
for lab, a, b in (("QB", mine[mine.position == "QB"], theirs[theirs.position == "QB"]), ("ALL", mine, theirs)):
    sa, sb = set(map(tuple, a.values)), set(map(tuple, b.values))
    print(f"HEAD reproduction [{lab}]: rebuilt {len(sa)} frozen {len(sb)} | only-rebuilt {len(sa - sb)} only-frozen {len(sb - sa)}")
    for x in sorted(sa - sb)[:20]: print("   only rebuilt:", x)
    for x in sorted(sb - sa)[:20]: print("   only frozen: ", x)
REPRO_QB = set(map(tuple, mine[mine.position == "QB"].values)) == set(map(tuple, theirs[theirs.position == "QB"].values))

# ---------------- schedule & roster team ----------------
pbp = load_pbp(cols=["game_id", "season", "week", "home_team", "away_team"]).drop_duplicates("game_id")
sched = pd.concat([pbp.rename(columns={"home_team": "team"})[["game_id", "season", "week", "team"]],
                   pbp.rename(columns={"away_team": "team"})[["game_id", "season", "week", "team"]]])
assert not sched.duplicated(["team", "season", "week"]).any()
tw = sched.set_index(["team", "season", "week"])["game_id"]
ros = load_rosters(cols=["season", "week", "gsis_id", "team"]).dropna(subset=["gsis_id"])
ros = ros.drop_duplicates(["gsis_id", "season", "week"], keep="last").set_index(["gsis_id", "season", "week"])["team"]


def roster_team(g, s, w, fallback):
    t = ros.get((g, s, w))
    return t if isinstance(t, str) else fallback


ep["team_w1"] = [roster_team(g, s, w - 1, t) for g, s, w, t in zip(ep.gsis_id, ep.season, ep.start_week, ep.team)]
ep["team_w1_from_roster"] = [isinstance(ros.get((g, s, w - 1)), str) for g, s, w in zip(ep.gsis_id, ep.season, ep.start_week)]
ep["game_id"] = [tw.get((t, s, w - 1)) for t, s, w in zip(ep.team_w1, ep.season, ep.start_week)]
ep["team_w2"] = [roster_team(g, s, w - 2, t) for g, s, w, t in zip(ep.gsis_id, ep.season, ep.start_week, ep.team_w1)]
w2 = [tw.get((t, s, w - 2)) for t, s, w in zip(ep.team_w2, ep.season, ep.start_week)]
ep["bye_applied"] = ep["game_id"].isna() & pd.Series([x is not None for x in w2]) & (ep.start_week >= 3)
ep["game_id_bye"] = np.where(ep["game_id"].notna(), ep["game_id"], np.where(ep["bye_applied"], pd.Series(w2, dtype=object), None))
ep["attr_week_strict"] = (ep.start_week - 1).astype("int32")
ep["attr_week_bye"] = np.where(ep.bye_applied, ep.start_week - 2, ep.start_week - 1).astype("int32")

# ---------------- precedence ----------------
for mode, wcol in (("strict", "attr_week_strict"), ("bye", "attr_week_bye")):
    col = f"superseded_{mode}"
    ep[col] = None
    for spec in FIELDS:
        s = ep.spec == spec
        hk = set(zip(ep.gsis_id[s & (ep.category == "HEAD")], ep.season[s & (ep.category == "HEAD")], ep[wcol][s & (ep.category == "HEAD")]))
        ok = set(zip(ep.gsis_id[s & (ep.category == "HEAD-OTHER")], ep.season[s & (ep.category == "HEAD-OTHER")], ep[wcol][s & (ep.category == "HEAD-OTHER")]))
        k = list(zip(ep.gsis_id, ep.season, ep[wcol]))
        inh = np.array([x in hk for x in k]); ino = np.array([x in ok for x in k])
        body = ep.category.isin(BODY).values
        ep.loc[s & (ep.category == "HEAD-OTHER") & inh, col] = "HEAD"
        ep.loc[s & body & inh, col] = "HEAD"
        ep.loc[s & body & ~inh & ino, col] = "HEAD-OTHER"

ep["pos_group"] = pos_group(ep["position"])
ep = ep.rename(columns={"full_name": "name"})
cols = ["spec", "category", "gsis_id", "name", "position", "pos_group", "team", "season", "start_week", "end_week",
        "n_weeks", "first_report_status", "first_practice_status", "first_report_primary_injury",
        "first_report_secondary_injury", "first_practice_primary_injury", "attr_week_strict", "team_w1",
        "team_w1_from_roster", "game_id", "bye_applied", "team_w2", "attr_week_bye", "game_id_bye",
        "superseded_strict", "superseded_bye"]
ep = ep[cols].sort_values(["spec", "category", "season", "start_week", "gsis_id"]).reset_index(drop=True)
for c in ["spec", "category", "position", "pos_group", "team", "team_w1", "team_w2", "first_report_status",
          "first_practice_status", "superseded_strict", "superseded_bye"]:
    ep[c] = ep[c].astype("category")
ep.to_parquet(os.path.join(TAB, "injury_episodes.parquet"), index=False)
print(f"\nwrote tables/injury_episodes.parquet: {len(ep):,} rows")

# ---------------- coverage diagnostics (counts only) ----------------
p = ep[ep.spec == "primary"]
print("\nEpisodes by category x position group (spec=primary):")
print(pd.crosstab(p.category, p.pos_group, margins=True).to_string())
print("\nEpisodes by category (spec=anyfield):")
print(ep[ep.spec == "anyfield"].category.value_counts().to_string())
h = p[p.category == "HEAD"]
print("\nHEAD episodes by position group x season:")
print(pd.crosstab(h.pos_group, h.season, margins=True).to_string())
print("\nHEAD episodes by raw listed position:")
print(h.position.value_counts().to_string())
print("\nAttribution coverage, spec=primary (share with a team game in W-1; BYE-extended):")
print(p.groupby("category", observed=True).agg(n=("gsis_id", "size"), has_w1_game=("game_id", lambda x: x.notna().mean()),
                                               bye_applied=("bye_applied", "sum"),
                                               has_game_bye=("game_id_bye", lambda x: x.notna().mean()),
                                               sup_strict=("superseded_strict", lambda x: x.notna().sum())).round(3).to_string())
print("\nHEAD episodes with no W-1 team game, by start_week:")
print(h[h.game_id.isna()].start_week.value_counts().sort_index().to_string())
print(f"\nteam_w1 taken from weekly roster: {p.team_w1_from_roster.mean():.3f}")
print(f"QB HEAD reproduces frozen conc_episodes (2009-2023): {REPRO_QB}")
pd.crosstab([h.pos_group], h.season).to_csv(os.path.join(OUT, "01_head_by_posgroup_season.csv"))
pd.crosstab(p.category, p.pos_group).to_csv(os.path.join(OUT, "01_episodes_by_category_posgroup.csv"))
