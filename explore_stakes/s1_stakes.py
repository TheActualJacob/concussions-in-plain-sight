#!/usr/bin/env python3
"""s1_stakes.py — pre-game stakes per team-game, 2009-2023 (PLAN.md). Uses only final scores, weeks and spread_line
from pbp; no outcome of any player is read here. Writes explore_stakes/out/team_games.parquet and s1_validation.txt."""
import os, sys
import numpy as np, pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data_raw", "nflverse")
OUT = os.path.join(ROOT, "explore_stakes", "out")
SEASONS = list(range(2009, 2024))
assert max(SEASONS) <= 2023

LOG = open(os.path.join(OUT, "s1_validation.txt"), "w")


def P(*a):
    s = " ".join(str(x) for x in a)
    print(s); LOG.write(s + "\n"); LOG.flush()


DIV = {"AFC East": "BUF MIA NE NYJ", "AFC North": "BAL CIN CLE PIT", "AFC South": "HOU IND JAX TEN",
       "AFC West": "DEN KC LV LAC", "NFC East": "DAL NYG PHI WAS", "NFC North": "CHI DET GB MIN",
       "NFC South": "ATL CAR NO TB", "NFC West": "ARI LA SF SEA"}
DIV_OF = {t: d for d, ts in DIV.items() for t in ts.split()}
CONF_OF = {t: d[:3] for t, d in DIV_OF.items()}
assert len(DIV_OF) == 32

# ---------------- games ----------------
GC = ["game_id", "season", "week", "season_type", "game_date", "home_team", "away_team", "home_score", "away_score",
      "spread_line"]
games = []
for y in SEASONS:
    p = pd.read_parquet(os.path.join(RAW, f"pbp_{y}.parquet"), columns=GC)
    assert p.season.max() <= 2023 and p.season.min() == y
    g = p.groupby("game_id")[GC[1:]].nunique(dropna=False)
    assert (g <= 1).all().all(), f"non-constant game columns {y}"
    games.append(p.drop_duplicates("game_id"))
games = pd.concat(games, ignore_index=True)
assert games.season.max() <= 2023
assert set(games.home_team) | set(games.away_team) <= set(DIV_OF), set(games.home_team) - set(DIV_OF)
assert games.home_score.notna().all() and games.away_score.notna().all()
P(f"games: {len(games)} (REG {int((games.season_type == 'REG').sum())}, POST {int((games.season_type == 'POST').sum())}), "
  f"seasons {games.season.min()}-{games.season.max()}; spread_line missing {int(games.spread_line.isna().sum())}")

# team-game long table
tg = pd.concat([
    games.assign(team=games.home_team, opp=games.away_team, pf=games.home_score, pa=games.away_score, home=1),
    games.assign(team=games.away_team, opp=games.home_team, pf=games.away_score, pa=games.home_score, home=0)],
    ignore_index=True)
tg["res"] = np.sign(tg.pf - tg.pa).astype(int)                   # 1 win, 0 tie, -1 loss
tg["abs_spread"] = tg.spread_line.abs()
tg = tg.sort_values(["season", "team", "game_date", "week"]).reset_index(drop=True)
last = tg.groupby(["season", "team"]).game_id.transform("last")
tg["season_final"] = tg.game_id == last
post_teams = set(zip(tg.season[tg.season_type == "POST"], tg.team[tg.season_type == "POST"]))
tg["made_post"] = [k in post_teams for k in zip(tg.season, tg.team)]
reg = tg[tg.season_type == "REG"]
NREG = reg.groupby(["season", "team"]).size().rename("N")
tg = tg.merge(NREG.reset_index(), on=["season", "team"], how="left")
P("REG games per team-season:", NREG.value_counts().sort_index().to_dict())
LASTREG = reg.groupby("season").week.max()
P("last REG week by season:", LASTREG.to_dict())


def kspots(y):
    return 6 if y <= 2019 else 7


# ---------------- standings-based stakes, per (season, week) ----------------
rows = []
for y in SEASONS:
    r = reg[reg.season == y]
    k = kspots(y)
    for w in sorted(r.week.unique()):
        before = r[r.week < w]
        rec = pd.DataFrame({"team": sorted(DIV_OF)})
        agg = before.groupby("team").res.agg(W=lambda s: (s == 1).sum(), L=lambda s: (s == -1).sum(),
                                             Ti=lambda s: (s == 0).sum())
        rec = rec.merge(agg.reset_index(), on="team", how="left").fillna(0)
        rec["GP"] = rec.W + rec.L + rec.Ti
        rec = rec.merge(NREG.loc[y].reset_index(), on="team", how="left")
        rec["left"] = rec.N - rec.GP
        rec["We"] = rec.W + rec.Ti / 2; rec["Le"] = rec.L + rec.Ti / 2
        rec["pct"] = np.where(rec.GP > 0, rec.We / rec.GP.clip(lower=1), 0.5)
        rec["best"] = (rec.We + rec.left) / rec.N
        rec["worst"] = rec.We / rec.N
        rec["div"] = rec.team.map(DIV_OF); rec["conf"] = rec.team.map(CONF_OF)
        rec["leader"] = rec.pct == rec.groupby("div").pct.transform("max")
        out = {}
        for conf, c in rec.groupby("conf"):
            c = c.set_index("team")
            nonl = c[~c.leader].sort_values("pct", ascending=False)
            for t, row in c.iterrows():
                # games behind a playoff spot
                if row.leader:
                    gb = 0.0
                else:
                    d = c[(c["div"] == row["div"]) & c.leader].iloc[0]
                    gb_div = ((d.We - row.We) + (row.Le - d.Le)) / 2
                    others = nonl.drop(index=t)
                    line = others.iloc[k - 5] if len(others) >= k - 4 else None
                    if line is None or row.pct >= line.pct:
                        gb_wc = 0.0
                    else:
                        gb_wc = ((line.We - row.We) + (row.Le - line.Le)) / 2
                    gb = max(0.0, min(gb_div, gb_wc))
                # conservative clinch / elimination
                oth = c.drop(index=t)
                rivals = oth[oth["div"] == row["div"]]
                clinch_div = bool((row.worst > rivals.best).all())
                M = int((oth.best >= row.worst).sum())
                clinched = clinch_div or M <= k - 4
                above = oth[oth.worst > row.best]
                cant_div = bool((rivals.worst > row.best).any())
                eliminated = cant_div and (len(above) - above["div"].nunique() >= k - 4)
                assert not (clinched and eliminated)
                out[t] = (gb, row.W, row.L, row.Ti, row.left, clinched, eliminated)
        for t, v in out.items():
            rows.append((y, w, t) + v)
st = pd.DataFrame(rows, columns=["season", "week", "team", "gb", "W", "L", "Ti", "left", "clinched", "eliminated"])
tg = tg.merge(st, on=["season", "week", "team"], how="left")
assert tg[tg.season_type == "REG"].gb.notna().all()

isreg = tg.season_type == "REG"
tg["final_reg_week"] = isreg & (tg.week == tg.season.map(LASTREG))
# measure 1
tg["m1"] = np.where(isreg & (tg.week >= 10) & (tg.gb <= 1), "high",
                    np.where(isreg & (tg.week >= 10) & (tg.gb >= 3) & (tg.left <= 5), "low", None))
# measure 2
tg["m2"] = np.where(tg.season_type == "POST", "high", "low")
tg["m2s"] = np.where(tg.season_type == "POST", "high", np.where(isreg & (tg.week >= 10), "low", None))
# measure 3
tg["m3"] = np.where(tg.abs_spread <= 3, "high", np.where(tg.abs_spread >= 10, "low", None))
# measure 4
tg["settled"] = tg.clinched.fillna(False).astype(bool) | tg.eliminated.fillna(False).astype(bool)
tg["m4"] = np.where(tg.final_reg_week, np.where(tg.settled, "low", "high"), None)
opp_settled = tg.set_index(["game_id", "team"]).settled
tg["opp_settled"] = [opp_settled.get((g, o)) for g, o in zip(tg.game_id, tg.opp)]
tg["m4b"] = np.where(tg.final_reg_week & tg.settled & tg.opp_settled.astype(bool), "low",
                     np.where(tg.final_reg_week & ~tg.settled & ~tg.opp_settled.astype(bool), "high", None))

# ---------------- validation ----------------
P("\n=== Measure 1 validation (REG weeks >= 10) ===")
w10 = tg[isreg & (tg.week >= 10)]
for lab in ("high", "low"):
    x = w10[w10.m1 == lab]
    P(f"m1 {lab:4s}: team-games {len(x)}, share in team-seasons that made the postseason {x.made_post.mean():.3f} "
      f"({int(x.made_post.sum())}); distinct team-seasons {x.groupby(['season', 'team']).ngroups}")
mid = w10[w10.m1.isna()]
P(f"m1 excluded (middle): {len(mid)} team-games, made_post share {mid.made_post.mean():.3f}")
low = w10[w10.m1 == "low"]
crit_i = low.made_post.mean() < 0.05
crit_ii = w10[w10.m1 == "high"].made_post.mean() >= 0.50
P(f"credibility: (i) out-of-contention in postseason < 5%: {crit_i}; (ii) contending in postseason >= 50%: {crit_ii}")
if len(low[low.made_post]):
    P("out-of-contention team-games of postseason teams (season, week, team, record, gb, left):")
    for _, r in low[low.made_post].iterrows():
        P(f"  {r.season} W{r.week} {r.team} {int(r.W)}-{int(r.L)}-{int(r.Ti)} gb {r.gb} left {int(r.left)}")
P("m1 by season (high / low team-games):",
  w10.groupby("season").m1.apply(lambda s: f"{(s == 'high').sum()}/{(s == 'low').sum()}").to_dict())

P("\n=== Clinch / elimination flags vs actual postseason (all REG team-games) ===")
r_ = tg[isreg]
v1 = r_[r_.clinched.astype(bool) & ~r_.made_post]
v2 = r_[r_.eliminated.astype(bool) & r_.made_post]
P(f"team-games flagged clinched: {int(r_.clinched.sum())}; of teams that missed the postseason: {len(v1)}")
P(f"team-games flagged eliminated: {int(r_.eliminated.sum())}; of teams that reached the postseason: {len(v2)}")
for nm, v in (("clinched-but-missed", v1), ("eliminated-but-made", v2)):
    for _, r in v.iterrows():
        P(f"  VIOLATION {nm}: {r.season} W{r.week} {r.team} {int(r.W)}-{int(r.L)}-{int(r.Ti)} left {int(r.left)}")
flags_ok = len(v1) == 0 and len(v2) == 0
P(f"flags credible (zero violations): {flags_ok}")
P("eliminated-at-final-week vs actual: of non-postseason team-seasons, share flagged eliminated before their final REG "
  f"game: {r_[r_.final_reg_week & ~r_.made_post].eliminated.mean():.3f}; of postseason team-seasons, share flagged "
  f"clinched before their final REG game: {r_[r_.final_reg_week & r_.made_post].clinched.mean():.3f}")

P("\n=== Final REG week (measure 4) ===")
fw = tg[tg.final_reg_week]
P(f"final-week team-games: {len(fw)}; clinched {int(fw.clinched.sum())} ({fw.clinched.mean():.3f}), "
  f"eliminated {int(fw.eliminated.sum())} ({fw.eliminated.mean():.3f}), unsettled {int((~fw.settled).sum())} "
  f"({(~fw.settled).mean():.3f})")
P(f"final-week games: {fw.game_id.nunique()}; with >= 1 team settled: "
  f"{fw.groupby('game_id').settled.any().mean():.3f}; both settled {fw.groupby('game_id').settled.all().mean():.3f}")
for y in (2022, 2023):
    f = fw[fw.season == y]
    P(f"{y} final week clinched: {' '.join(sorted(f.team[f.clinched.astype(bool)]))}")
    P(f"{y} final week eliminated: {' '.join(sorted(f.team[f.eliminated.astype(bool)]))}")
    P(f"{y} final week unsettled: {' '.join(sorted(f.team[~f.settled]))}")
    P(f"{y} postseason teams: {' '.join(sorted(f.team[f.made_post]))}")

P("\n=== Measure 2 / 3 ===")
P(f"POST team-games {int((tg.season_type == 'POST').sum())}, of which not season-final {int(((tg.season_type == 'POST') & ~tg.season_final).sum())}")
P(f"m3: high (|spread| <= 3) {int((tg.m3 == 'high').sum())}, low (>= 10) {int((tg.m3 == 'low').sum())}, "
  f"missing spread {int(tg.abs_spread.isna().sum())}")
P(f"m3 vs m1 overlap (REG wk>=10): share high-m3 among m1 high {w10[w10.m1 == 'high'].m3.eq('high').mean():.3f}, "
  f"among m1 low {w10[w10.m1 == 'low'].m3.eq('high').mean():.3f}")
P(f"season-final team-games: {int(tg.season_final.sum())} (REG {int((tg.season_final & isreg).sum())}, POST "
  f"{int((tg.season_final & ~isreg).sum())})")

keep = ["game_id", "season", "week", "season_type", "team", "opp", "home", "pf", "pa", "abs_spread", "season_final",
        "made_post", "N", "gb", "W", "L", "Ti", "left", "clinched", "eliminated", "settled", "opp_settled",
        "final_reg_week", "m1", "m2", "m2s", "m3", "m4", "m4b"]
tg[keep].to_parquet(os.path.join(OUT, "team_games.parquet"), index=False)
P(f"\nsaved out/team_games.parquet ({len(tg)} team-games); measure-1 credible: {crit_i and crit_ii}; flags credible: {flags_ok}")
