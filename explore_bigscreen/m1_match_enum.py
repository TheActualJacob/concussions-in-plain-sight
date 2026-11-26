#!/usr/bin/env python3
"""Match the independent news enumeration of QB concussions (enum/*.csv) to QB-games, and class each one
as already labelled, screened (with its news label) or new. Identity fields only: game_id from team + game
date, gsis_id from the passers in that game. DEV only (2009-2023).

Usage: /usr/local/bin/python3 explore_bigscreen/m1_match_enum.py
Writes explore_bigscreen/out/m1_enum_matched.csv and prints a recall table.
"""
import glob
import pathlib
import re
import unicodedata

import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
RAW = REPO / "data_raw" / "nflverse"
Y = range(2009, 2024)

cols = ["game_id", "season", "week", "game_date", "posteam", "home_team", "away_team", "qb_dropback",
        "passer_player_id", "passer_player_name", "passer"]
p = pd.concat([pd.read_parquet(RAW / f"pbp_{y}.parquet", columns=cols) for y in Y], ignore_index=True)
assert p.season.max() <= 2023
games = p.drop_duplicates("game_id")[["game_id", "season", "week", "game_date", "home_team", "away_team"]]
passers = (p[p.passer_player_id.notna()].groupby(["game_id", "posteam", "passer_player_id"])
           .agg(name=("passer_player_name", "first"), n=("qb_dropback", "sum")).reset_index())

# team codes drift across eras (STL/LA, SD/LAC, OAK/LV); accept any alias
ALIAS = {"LAR": {"LA", "STL", "LAR"}, "LA": {"LA", "STL", "LAR"}, "STL": {"LA", "STL", "LAR"},
         "LAC": {"LAC", "SD"}, "SD": {"LAC", "SD"}, "LV": {"LV", "OAK"}, "OAK": {"LV", "OAK"},
         "JAC": {"JAX", "JAC"}, "JAX": {"JAX", "JAC"}, "WSH": {"WAS", "WSH"}, "WAS": {"WAS", "WSH"}}


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]", "", s.lower())


def find_game(r):
    teams = ALIAS.get(r.team, {r.team})
    g = games[(games.season == r.season) & (games.home_team.isin(teams) | games.away_team.isin(teams))]
    if pd.notna(r.injury_game_date) and str(r.injury_game_date).strip():
        hit = g[g.game_date == str(r.injury_game_date)[:10]]
        if len(hit) == 1:
            return hit.iloc[0]
    try:
        hit = g[g.week == int(r.injury_week)]
        if len(hit) == 1:
            return hit.iloc[0]
    except (TypeError, ValueError):
        pass
    return None


def find_qb(gid, teams, full):
    c = passers[(passers.game_id == gid) & passers.posteam.isin(teams)]
    parts = str(full).replace(".", " ").split()
    last = norm(parts[-1]) if parts else ""
    if last in {"jr", "sr", "ii", "iii", "iv"} and len(parts) > 1:
        last = norm(parts[-2])
    first = norm(parts[0])[:1] if parts else ""
    m = c[[norm(n.split(".", 1)[-1]) == last for n in c.name]]
    if len(m) > 1:
        m = m[[norm(n)[:1] == first for n in m.name]]
    return m.iloc[0] if len(m) == 1 else None


enum = pd.concat([pd.read_csv(f).assign(src=pathlib.Path(f).stem) for f in sorted(glob.glob(str(HERE / "enum" / "*.csv")))],
                 ignore_index=True)
enum = enum[(enum.season >= 2009) & (enum.season <= 2023)]

labs = pd.read_csv(REPO / "explore_headlabels" / "out" / "h2_label_sets.csv")
in_a = set(zip(labs[labs.set == "a"].game_id, labs[labs.set == "a"].gsis_id))
in_b = set(zip(labs[labs.set == "b_fixes"].game_id, labs[labs.set == "b_fixes"].gsis_id))
in_any = set(zip(labs.game_id, labs.gsis_id))
cand = pd.read_csv(HERE / "candidates.csv")
news = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(str(HERE / "news" / "news_batch*.csv")))])
nlab = dict(zip(zip(news.game_id, news.gsis_id), news.label_class))
cset = set(zip(cand.game_id, cand.gsis_id))

out = []
for r in enum.itertuples():
    row = dict(src=r.src, season=r.season, season_type=r.season_type, injury_week=r.injury_week, team=r.team,
               injury_setting=r.injury_setting, finished_game=r.finished_game, when_identified=r.when_identified,
               confidence=r.confidence, how_reported=r.how_reported, game_id=None, gsis_id=None, qb_dropbacks=None, status=None)
    if str(r.injury_setting).strip().lower() != "game":
        row["status"] = "not_game"
        out.append(row)
        continue
    g = find_game(r)
    if g is None:
        row["status"] = "no_game_match"
        out.append(row)
        continue
    row["game_id"] = g.game_id
    q = find_qb(g.game_id, ALIAS.get(r.team, {r.team}), r.qb_full_name)
    if q is None:
        row["status"] = "no_dropback_or_name"
        out.append(row)
        continue
    k = (g.game_id, q.passer_player_id)
    row.update(gsis_id=q.passer_player_id, qb_dropbacks=int(q.n))
    if k in in_a:
        row["status"] = "in_a"
    elif k in in_b:
        row["status"] = "in_b_fixes_only"
    elif k in in_any:
        row["status"] = "in_other_headlabel_set"
    elif k in cset:
        row["status"] = "screened:" + str(nlab.get(k, "pending"))
    else:
        row["status"] = "new"
    out.append(row)

o = pd.DataFrame(out)
(HERE / "out").mkdir(exist_ok=True)
o.to_csv(HERE / "out" / "m1_enum_matched.csv", index=False)
print(pd.crosstab(o.status, o.confidence, margins=True).to_string())
print()
print(pd.crosstab(o.status, o.src).to_string())
