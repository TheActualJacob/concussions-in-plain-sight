#!/usr/bin/env python3
"""C2: concussion-label checks for S4 (DEV 2009-2023 only).
Text coverage, episode-gap rule, first-row position, W-1 mapping (byes, postseason, season edges, trades),
and the effect of each alternative on the S4 dev estimate.
Usage: /usr/local/bin/python3 audit/scoreboard_audit/c2_labels.py > audit/scoreboard_audit/out/c2_labels.txt"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sb_common import *

CACHE = os.environ.get("SB_CACHE")
p = pd.read_parquet(CACHE) if CACHE and os.path.exists(CACHE) else load_pbp()
assert_dev(p)
inj = load_inj()
d = add_removal(dropbacks(p))
d["band"] = band(d["wp"])
qbgames = d.groupby(["passer_player_id", "season", "week"]).agg(game_id=("game_id", "first"),
                                                                 posteam=("posteam", "first"),
                                                                 n_db=("play_id", "size")).reset_index()
qbg_keys = set(zip(qbgames.passer_player_id, qbgames.season, qbgames.week))
team_weeks = set(zip(p.home_team, p.season, p.week)) | set(
    zip(p.away_team, p.season, p.week))


def s4_for(keys, label, extra=""):
    x = d[[k in keys for k in zip(d.passer_player_id, d.season, d.week)]]
    x = x[x.miss >= 0]
    r = did(x, cluster="game_id")
    nq = x[["game_id", "passer_player_id"]].drop_duplicates().shape[0]
    print(f"  [{label}] QB-games with dropbacks {nq}: {fmt(r)} {extra}")
    return r


print("=== C2: concussion labels (DEV 2009-2023) ===")
print(f"injury rows {len(inj):,}; seasons {inj.season.min()}-{inj.season.max()}")
print("\n-- 1. text coverage --")
for f in FIELDS_ALL:
    s = inj[f].fillna("")
    print(f"  {f:28s} 'oncussion' {s.str.contains('oncussion').sum():5d} | case-insens 'concuss' "
          f"{s.str.contains('concuss', case=False).sum():5d} | exact 'Head' {(s == 'Head').sum():4d}")
qb_rows = inj[inj.position == "QB"]
for f in FIELDS_ALL:
    s = qb_rows[f].fillna("")
    print(f"  QB rows {f:28s} concussion {s.str.contains('oncussion').sum():4d} | Head {(s == 'Head').sum():3d}")

ep0 = episodes(inj, conc_mask(inj))
k0 = strict_keys(ep0)
print(f"\nprereg episodes (dev): {len(ep0)}; QB (first-row position) {int(ep0.is_qb.sum())}; "
      f"strict keys matching a QB-game with dropbacks: {len(k0 & qbg_keys)}")
base = s4_for(k0, "PREREG")

variants = {
    "add practice_secondary_injury": episodes(inj, conc_mask(inj, FIELDS_ALL)),
    "position = QB on ANY listing row": episodes(inj, conc_mask(inj), pos_rule="any"),
    "add 'Head'/'Headache' listings (all 4 fields)": episodes(
        inj, conc_mask(inj, FIELDS_ALL, r"oncussion|^Head$|^Headaches?$")),
    "gap rule > 1 week starts new episode": episodes(inj, conc_mask(inj), gap=1),
    "gap rule > 4 weeks starts new episode": episodes(inj, conc_mask(inj), gap=4),
    "one episode per player-season (first listing only)": episodes(inj, conc_mask(inj), gap=99),
}
print("\n-- 2. label variants: QB-games added/removed vs prereg, and S4 --")
var_rows = []
for name, ep in variants.items():
    k = strict_keys(ep)
    add = sorted((k - k0) & qbg_keys)
    rem = sorted((k0 - k) & qbg_keys)
    print(f"\n {name}: +{len(add)} / -{len(rem)} QB-games")
    for a in add:
        gi = qbgames[(qbgames.passer_player_id == a[0]) & (qbgames.season == a[1]) & (qbgames.week == a[2])]
        print(f"     + {a[0]} {gi.game_id.iloc[0]} n_db={gi.n_db.iloc[0]}")
    for a in rem:
        gi = qbgames[(qbgames.passer_player_id == a[0]) & (qbgames.season == a[1]) & (qbgames.week == a[2])]
        print(f"     - {a[0]} {gi.game_id.iloc[0]} n_db={gi.n_db.iloc[0]}")
    r = s4_for(k, name)
    var_rows.append(dict(variant=name, added=len(add), removed=len(rem), did=r["did"], p_indep=r["p_indep"],
                         p_cl=r["p_cl"], **{f"n_{c}": r["n"][c] for c in r["n"]}, **{f"k_{c}": r["k"][c] for c in r["k"]}))

# --- Head listings that precede a concussion listing (would move the episode start earlier)
print("\n-- 3. 'Head' listings for QBs immediately before a concussion episode start (start would move) --")
headm = conc_mask(inj, FIELDS_ALL, r"^Head$|^Headaches?$")
hq = inj[headm & (inj.position == "QB")][["gsis_id", "season", "week"]].drop_duplicates()
hq_set = set(zip(hq.gsis_id, hq.season, hq.week))
q0 = ep0[ep0.is_qb]
for r in q0.itertuples():
    prev = [w for w in (r.start_week - 1, r.start_week - 2) if (r.gsis_id, r.season, w) in hq_set]
    if prev:
        kk = (r.gsis_id, r.season, r.start_week - 1)
        print(f"  {r.gsis_id} season {r.season} conc start wk {r.start_week}; Head listed wk {prev}; "
              f"prereg-attributed QB-game exists: {kk in qbg_keys}")

# --- 4. W-1 mapping diagnostics for QB episodes
print("\n-- 4. W-1 mapping of the dev QB episodes --")
rows = []
for r in q0.itertuples():
    k1 = (r.gsis_id, r.season, r.start_week - 1)
    has1 = k1 in qbg_keys
    # team = the QB's own posteam in his most recent earlier game this season (pbp abbreviations; the injury
    # report uses legacy OAK/STL/SD codes that pbp maps to LV/LA/LAC)
    prev = qbgames[(qbgames.passer_player_id == r.gsis_id) & (qbgames.season == r.season) & (qbgames.week < r.start_week)]
    team = prev.sort_values("week").posteam.iloc[-1] if len(prev) else None
    team_played_w1 = (team, r.season, r.start_week - 1) in team_weeks
    has2 = (r.gsis_id, r.season, r.start_week - 2) in qbg_keys
    played_w = (r.gsis_id, r.season, r.start_week) in qbg_keys
    rows.append(dict(gsis_id=r.gsis_id, season=r.season, start_week=r.start_week, game_type=r.game_type,
                     teams=r.teams, qb_game_w1=has1, team_played_w1=team_played_w1, qb_game_w2=has2,
                     qb_played_listing_week=played_w))
M = pd.DataFrame(rows)
print(f"  QB episodes {len(M)} | with a W-1 QB-game (diagnosed) {int(M.qb_game_w1.sum())}")
print(f"  no W-1 QB-game: {int((~M.qb_game_w1).sum())}; of these team had no game in W-1 (bye/edge) "
      f"{int(((~M.qb_game_w1) & (~M.team_played_w1)).sum())}, and the QB had a W-2 game in that case "
      f"{int(((~M.qb_game_w1) & (~M.team_played_w1) & M.qb_game_w2).sum())}")
print(f"  start_week == 1 (no W-1 game possible): {int((M.start_week == 1).sum())}")
print("  episode start listing game_type:", M.game_type.value_counts().to_dict())
print("  diagnosed (W-1 game exists) by start listing game_type:", M[M.qb_game_w1].game_type.value_counts().to_dict())
print(f"  diagnosed QB-games where the QB also has dropbacks in the listing week W: "
      f"{int((M.qb_game_w1 & M.qb_played_listing_week).sum())}")
for r in M[M.qb_game_w1 & M.qb_played_listing_week].itertuples():
    gi = qbgames[(qbgames.passer_player_id == r.gsis_id) & (qbgames.season == r.season) & (qbgames.week == r.start_week)]
    g1 = qbgames[(qbgames.passer_player_id == r.gsis_id) & (qbgames.season == r.season) & (qbgames.week == r.start_week - 1)]
    print(f"     {r.gsis_id}: diagnosed game {g1.game_id.iloc[0]} (n_db {g1.n_db.iloc[0]}); "
          f"played listing-week game {gi.game_id.iloc[0]} (n_db {gi.n_db.iloc[0]})")
M.to_csv(os.path.join(OUT, "c2_qb_episode_mapping.csv"), index=False)

# postseason report coverage gaps
print("\n-- 5. injury-report coverage of postseason weeks (game_type x season present) --")
cov = inj.groupby("season").game_type.apply(lambda s: ",".join(sorted(s.unique())))
print("  " + "; ".join(f"{s}:{v}" for s, v in cov.items()))
print("  -> a concussion in a team's last game of a season, in the 2013 conference title games, or in 2023 "
      "WC/DIV/CON games can never be labelled (no next report).")

# --- 6. trades / two teams in one week / multiple rows per week
dup = inj[conc_mask(inj)].groupby(["gsis_id", "season", "week"]).team.nunique()
print(f"\n-- 6. concussion listings with >1 team in the same week: {int((dup > 1).sum())}")
qbd = inj[(inj.position == "QB") & conc_mask(inj)]
multi_team = qbd.groupby(["gsis_id", "season"]).team.nunique()
print(f"   QB player-seasons with concussion listings for >1 team: {int((multi_team > 1).sum())}")
# QB-game key uses passer id + season + week (team-free): check a diagnosed QB-game whose posteam differs
# from the listing team
for r in q0[[k in qbg_keys for k in zip(q0.gsis_id, q0.season, q0.start_week - 1)]].itertuples():
    gi = qbgames[(qbgames.passer_player_id == r.gsis_id) & (qbgames.season == r.season) & (qbgames.week == r.start_week - 1)]
    if r.teams and gi.posteam.iloc[0] not in r.teams.split("|"):
        print(f"   team mismatch: {r.gsis_id} listing team {r.teams} vs game {gi.game_id.iloc[0]} posteam {gi.posteam.iloc[0]}")

# --- 7. non-QB-position episodes whose player is a passer in W-1 (excluded by the position filter)
nq = ep0[~ep0.is_qb]
hits = [(r.gsis_id, r.season, r.start_week - 1, r.pos_first) for r in nq.itertuples()
        if (r.gsis_id, r.season, r.start_week - 1) in qbg_keys]
print(f"\n-- 7. non-QB-position episodes whose player has W-1 dropbacks as passer: {len(hits)}")
for h in hits:
    gi = qbgames[(qbgames.passer_player_id == h[0]) & (qbgames.season == h[1]) & (qbgames.week == h[2])]
    print(f"   {h[0]} pos={h[3]} {gi.game_id.iloc[0]} n_db={gi.n_db.iloc[0]}")

pd.DataFrame(var_rows).to_csv(os.path.join(OUT, "c2_label_variants_s4.csv"), index=False)
print("\nsaved out/c2_label_variants_s4.csv, out/c2_qb_episode_mapping.csv")
