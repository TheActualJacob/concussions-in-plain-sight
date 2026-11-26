#!/usr/bin/env python3
"""02: pre-snap feature table for every dropback. DEV 2009-2023 ONLY. No group labels are used here.

Three feature blocks (see PRESPEC.md for the reasoning):
  CTX  in-game state at the snap: down, distance, field position, nflverse EP, clock, score, timeouts.
  GAME pre-game facts: home/neutral, closing spread and total (nflverse spread_line: + = home favoured, checked
       below), implied team points, indoor, temperature, wind, grass, postseason, week, divisional game.
  FORM built ONLY from games played on an earlier date than the current game (never the current or a later game),
       the same way for every QB-game: exponentially decayed (per game, extra off-season decay) and shrunk sums of
       qb_epa and sacks for the passer, the offense, and the opposing defense; QB experience; QB share of his
       team's dropbacks; days since the QB's previous game; league mean qb_epa over the previous 365 days.
Excluded on purpose: shotgun, no_huddle, formation/personnel, xpass/pass_oe, anything about the play's outcome, and
any in-game history of the QB's or offense's own performance (sacks/EPA so far today), because they can carry the
effect being measured.
Writes out/features.parquet (game_id, play_id + features; ids only).
Usage: /usr/local/bin/python3 -B -W ignore explore_mlbaseline/02_features.py > explore_mlbaseline/out/02_features.log
"""
import sys

sys.dont_write_bytecode = True
import os  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mlcommon as mc  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

db = pd.read_parquet(os.path.join(mc.OUT, "dropbacks.parquet"))
mc.assert_dev(db)
db["date"] = pd.to_datetime(db.game_date)
db["y"] = db.qb_epa
db["has_y"] = db.y.notna().astype(float)
db["y0"] = db.y.fillna(0.0)

# ---------------- league environment: mean qb_epa over dropbacks dated in [date-365d, date)
byd = db.groupby("date").agg(s=("y0", "sum"), n=("has_y", "sum")).sort_index()
cs, cn = byd.s.cumsum().values, byd.n.cumsum().values
dates = byd.index.values
lo = np.searchsorted(dates, dates - np.timedelta64(365, "D"), side="left")
hi = np.arange(len(dates))                       # strictly before the current date
ps = np.where(hi > 0, cs[hi - 1], 0.0) - np.where(lo > 0, cs[lo - 1], 0.0)
pn = np.where(hi > 0, cn[hi - 1], 0.0) - np.where(lo > 0, cn[lo - 1], 0.0)
PRIOR0 = float(db[db.season == 2009].y.mean())   # used only where no earlier data exist (first weeks of 2009)
league = pd.Series(np.where(pn > 500, ps / np.maximum(pn, 1), PRIOR0), index=byd.index, name="league_epa")


def decayed(agg, ent, hl_games, offseason, cols):
    """agg: one row per (entity, game) with date, season and the columns to accumulate. Returns, per row, the decayed
    sum over STRICTLY EARLIER games of that entity (weight 1 for the previous game, lam per further game, and an
    extra factor `offseason` at each season change)."""
    lam = 0.5 ** (1.0 / hl_games)
    agg = agg.sort_values([ent, "date"]).reset_index(drop=True)
    out = np.zeros((len(agg), len(cols)))
    ents = agg[ent].values
    seas = agg.season.values
    X = agg[cols].values.astype(float)
    acc = np.zeros(len(cols))
    for i in range(len(agg)):
        if i == 0 or ents[i] != ents[i - 1]:
            acc = np.zeros(len(cols))
        else:
            f = lam * (offseason if seas[i] != seas[i - 1] else 1.0)
            acc = f * acc + X[i - 1]
        out[i] = acc
    res = agg[[ent, "game_id"]].copy()
    for j, c in enumerate(cols):
        res[c] = out[:, j]
    return res


def shrunk(s, n, prior, m0):
    return (s + m0 * prior) / (n + m0)


# ---------------- per-(entity, game) aggregates
def agg_by(keycol):
    a = (db.groupby([keycol, "game_id"])
         .agg(date=("date", "first"), season=("season", "first"), s=("y0", "sum"), n=("has_y", "sum"),
              k=("sack", "sum"), nd=("play_id", "size")).reset_index())
    assert a.groupby(keycol).date.apply(lambda x: x.is_unique).all()   # one game per entity per date
    return a


qa = agg_by("passer_player_id")
ta = agg_by("posteam")
da = agg_by("defteam")
qteam = db.drop_duplicates(["passer_player_id", "game_id"])[["passer_player_id", "game_id", "posteam"]]
qa = qa.merge(qteam, on=["passer_player_id", "game_id"], how="left")
qa = qa.merge(ta[["posteam", "game_id", "nd"]].rename(columns={"nd": "team_nd"}), on=["posteam", "game_id"], how="left")
qa["share"] = qa.nd / qa.team_nd
assert qa.share.between(0, 1).all()
qa["one"] = 1.0

F = []
q8 = decayed(qa, "passer_player_id", 8, 0.8, ["s", "n", "k"]).rename(columns={"s": "q8_s", "n": "q8_n", "k": "q8_k"})
q32 = decayed(qa, "passer_player_id", 32, 0.8, ["s", "n", "k"]).rename(columns={"s": "q32_s", "n": "q32_n", "k": "q32_k"})
qsh = decayed(qa, "passer_player_id", 4, 0.5, ["share", "one"]).rename(columns={"share": "qsh_s", "one": "qsh_n"})
qcar = decayed(qa, "passer_player_id", 1e9, 1.0, ["n"]).rename(columns={"n": "q_career_n"})
qa_sorted = qa.sort_values(["passer_player_id", "date"]).reset_index(drop=True)
qa_sorted["prev_date"] = qa_sorted.groupby("passer_player_id").date.shift(1)
qa_sorted["days_since"] = (qa_sorted.date - qa_sorted.prev_date).dt.days
t8 = decayed(ta, "posteam", 8, 0.5, ["s", "n", "k"]).rename(columns={"s": "t8_s", "n": "t8_n", "k": "t8_k"})
d8 = decayed(da, "defteam", 8, 0.5, ["s", "n", "k"]).rename(columns={"s": "d8_s", "n": "d8_n", "k": "d8_k"})
d24 = decayed(da, "defteam", 24, 0.5, ["s", "n", "k"]).rename(columns={"s": "d24_s", "n": "d24_n", "k": "d24_k"})

x = db[["game_id", "play_id", "season", "date", "passer_player_id", "posteam", "defteam"]].copy()
x = x.merge(q8, on=["passer_player_id", "game_id"], how="left").merge(q32, on=["passer_player_id", "game_id"], how="left")
x = x.merge(qsh, on=["passer_player_id", "game_id"], how="left").merge(qcar, on=["passer_player_id", "game_id"], how="left")
x = x.merge(qa_sorted[["passer_player_id", "game_id", "days_since"]], on=["passer_player_id", "game_id"], how="left")
x = x.merge(t8, on=["posteam", "game_id"], how="left")
x = x.merge(d8, on=["defteam", "game_id"], how="left").merge(d24, on=["defteam", "game_id"], how="left")
x["league_epa"] = league.reindex(x.date).values
assert len(x) == len(db) and (x.play_id.values == db.play_id.values).all() and (x.game_id.values == db.game_id.values).all()

L = x.league_epa
SACK0 = float(db[db.season == 2009].sack.mean())
feat = pd.DataFrame({"game_id": db.game_id.values, "play_id": db.play_id.values, "season": db.season.values})
# ---- CTX (in-game state at the snap)
for c in ["down", "ydstogo", "yardline_100", "goal_to_go", "ep", "qtr", "half_seconds_remaining",
          "game_seconds_remaining", "score_differential", "posteam_timeouts_remaining", "defteam_timeouts_remaining"]:
    feat[c] = db[c].astype(float).values
# ---- GAME (pre-game)
is_home = (db.posteam == db.home_team).values
neutral = (db.location == "Neutral").values
feat["home"] = np.where(neutral, 0.5, is_home.astype(float))
feat["spread_pos"] = np.where(is_home, db.spread_line, -db.spread_line)
feat["total_line"] = db.total_line.values
feat["implied_pts"] = (feat.total_line + feat.spread_pos) / 2
feat["indoor"] = db.roof.isin(["dome", "closed"]).astype(float).values
feat["temp"] = db.temp.astype(float).values
feat["wind"] = db.wind.astype(float).values
feat["grass"] = db.surface.str.strip().isin(["grass", "dessograss"]).astype(float).values
feat["post"] = (db.season_type == "POST").astype(float).values
feat["week"] = db.week.astype(float).values
feat["div_game"] = db.div_game.astype(float).values
# ---- FORM (strictly earlier games only)
feat["qb_epa8"] = shrunk(x.q8_s, x.q8_n, L, 100).values
feat["qb_epa32"] = shrunk(x.q32_s, x.q32_n, L, 150).values
feat["qb_sack32"] = shrunk(x.q32_k, x.q32_n, SACK0, 150).values
feat["qb_logn32"] = np.log1p(x.q32_n).values
feat["qb_log_career"] = np.log1p(x.q_career_n).values
feat["qb_share"] = shrunk(x.qsh_s, x.qsh_n, 0.5, 1.0).values
feat["qb_log_days"] = np.log1p(x.days_since.fillna(400).clip(upper=400)).values
feat["off_epa8"] = shrunk(x.t8_s, x.t8_n, L, 100).values
feat["off_sack8"] = shrunk(x.t8_k, x.t8_n, SACK0, 100).values
feat["def_epa8"] = shrunk(x.d8_s, x.d8_n, L, 100).values
feat["def_epa24"] = shrunk(x.d24_s, x.d24_n, L, 150).values
feat["def_sack8"] = shrunk(x.d8_k, x.d8_n, SACK0, 100).values
feat["league_epa"] = L.values
mc.assert_dev(feat)

CTX = ["down", "ydstogo", "yardline_100", "goal_to_go", "ep", "qtr", "half_seconds_remaining",
       "game_seconds_remaining", "score_differential", "posteam_timeouts_remaining", "defteam_timeouts_remaining"]
GAME = ["home", "spread_pos", "total_line", "implied_pts", "indoor", "temp", "wind", "grass", "post", "week", "div_game"]
FORM = ["qb_epa8", "qb_epa32", "qb_sack32", "qb_logn32", "qb_log_career", "qb_share", "qb_log_days", "off_epa8",
        "off_sack8", "def_epa8", "def_epa24", "def_sack8", "league_epa"]
assert set(CTX + GAME + FORM) == set(feat.columns) - {"game_id", "play_id", "season"}
feat.to_parquet(os.path.join(mc.OUT, "features.parquet"), index=False)

# ---------------- sanity checks (no group labels involved)
g = db.drop_duplicates("game_id")
print(f"{len(feat)} dropbacks, {len(CTX)} CTX + {len(GAME)} GAME + {len(FORM)} FORM features; seasons "
      f"{feat.season.min()}-{feat.season.max()}")
print("missing share per feature:\n" + feat[CTX + GAME + FORM].isna().mean().round(4).to_string())
print("\nfeature summary:\n" + feat[CTX + GAME + FORM].describe().T[["mean", "std", "min", "max"]].round(3).to_string())
# spread sign convention (+ = home favoured): the home side's score margin at each game's last dropback should rise
# with spread_line (data-convention check over all games; no group labels)
last = db.sort_values(["game_id", "play_id"]).groupby("game_id").tail(1)
home_margin = np.where(last.posteam == last.home_team, last.score_differential, -last.score_differential)
cr = np.corrcoef(last.spread_line, home_margin)[0, 1]
print(f"\nspread sign check ({len(last)} games): corr(spread_line, home margin at last dropback) = {cr:+.3f} "
      "(positive => + means home favoured, as assumed)")
assert cr > 0.2
# form features must not use the current game: first career game of every QB has zero prior dropbacks
first = x.groupby("passer_player_id").date.transform("min") == x.date
assert (x.loc[first, "q32_n"] == 0).all() and (x.loc[first, "q_career_n"] == 0).all()
print("checked: a QB's first game in the data has zero prior dropbacks in every FORM sum (no same-game leakage)")
