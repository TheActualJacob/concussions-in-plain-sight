#!/usr/bin/env python3
"""q2_addendum.py — POST-HOC addendum to q1 (setup copied from q1). EXPLORATORY game-clock check of the QB removal statistics (plan: explore_timing_qb/PLAN.md).

DEV seasons 2009-2023 ONLY (read filter + asserts). Reads (never writes) tables/, explore_otherinj/ (code + y2_stats.csv),
data_raw/nflverse/pbp_{2009..2023}.parquet. Writes only explore_timing_qb/out/. Step 0 reproduction must pass first.
Run: /opt/homebrew/bin/python3 -I explore_timing_qb/q1_timing_qb.py"""
import sys, os, time, math
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(ROOT, "explore_otherinj"))
import numpy as np, pandas as pd
import pyarrow.dataset as pds
from qcommon import pval, cr1_cells, cr1_cells_V
import ycommon as yc                       # verbatim frozen e2b, cluster_ols, label_sets, removal_rows
from y2_stats import gameflag, with_flag   # read-only import (main guarded)

OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
SEASONS = list(range(2009, 2024))
assert max(SEASONS) <= 2023
SEED, B = 20261102, 2000
t0 = time.time()


class Tee:
    def __init__(self, p): self.f = open(p, "w"); self.o = sys.stdout
    def write(self, s): self.o.write(s); self.f.write(s)
    def flush(self): self.o.flush(); self.f.flush()


sys.stdout = Tee(os.path.join(OUT, "q2_log.txt"))
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)


def load(path, cols=None):
    f = (pds.field("season") >= 2009) & (pds.field("season") <= 2023)
    df = pds.dataset(path).to_table(columns=cols, filter=f).to_pandas()
    assert len(df) and df.season.min() >= 2009 and df.season.max() <= 2023, "data outside 2009-2023"
    return df


# ---------------- load (DEV only) ----------------
assert yc.verify_frozen_copies()
db = load(os.path.join(ROOT, "tables", "qb_dropbacks.parquet"))
db = db.drop(columns=[c for c in db.columns if c.startswith("__index")])
ga = load(os.path.join(ROOT, "tables", "qb_games.parquet"))
lab = yc.label_sets("primary", games=set(yc.gkey(ga)))
for c in ("HEAD", "ALL-NON-HEAD"):
    assert all(2009 <= k[1] <= 2023 for k in lab[c])
uninj = set(yc.gkey(ga)) - lab["ANY"]
pbp = pd.concat([load(os.path.join(ROOT, "data_raw", "nflverse", f"pbp_{y}.parquet"),
                      ["game_id", "play_id", "season", "qtr", "game_seconds_remaining"]) for y in SEASONS], ignore_index=True)
assert pbp.season.max() <= 2023
otmax = pbp[pbp.qtr == 5].groupby("game_id").game_seconds_remaining.max()
otL = {g: (600.0 if v <= 600 else 900.0) for g, v in otmax.items()}
print(f"DEV rows: dropbacks {len(db):,} ({db.season.min()}-{db.season.max()}), QB-games {len(ga):,}; "
      f"OT games {len(otL)} (L=600: {sum(v == 600 for v in otL.values())}); max qtr {db.qtr.max():.0f}")


def elapsed(gid, gsr, qtr):
    gsr = np.asarray(gsr, float); qtr = np.asarray(qtr, float)
    L = np.array([otL.get(g, 900.0) for g in gid])
    return np.where(qtr <= 4, 3600 - gsr, np.where(qtr == 5, 3600 + (L - gsr), np.nan))


db["t"] = elapsed(db.game_id.values, db.game_seconds_remaining.values, db.qtr.values)

# removal rows (frozen construction), flags
R = yc.removal_rows(db).reset_index(drop=True)
R["bcode"] = R["band"].map({"CLOSE": 0, "DECIDED": 1, "MID": 2}).values
F = {"HEAD": gameflag(R, ga, lab["HEAD"]), "ANH": gameflag(R, ga, lab["ALL-NON-HEAD"]), "UNINJ": gameflag(R, ga, uninj)}
first = db.sort_values(["game_id", "posteam", "team_db_idx"]).drop_duplicates(["game_id", "posteam"])
starters = set(zip(first.game_id, first.passer_player_id))
F["START_UNDIAG"] = np.array([k in starters for k in zip(R.game_id, R.passer_player_id)]) & ~F["HEAD"]
Y = R.miss.values.astype(np.int64); BC = R.bcode.values.astype(np.int64); V = R.violent.values.astype(np.int64)
QT = R.qtr.values.astype(float); GSR = R.game_seconds_remaining.values.astype(float); T = R.t.values.astype(float)
Q13 = (QT <= 3)
CLG = pd.factorize(R.game_id)[0]; CLQ = pd.factorize(R.passer_player_id)[0]
print(f"removal rows {len(R):,}; missing clock {int(np.isnan(T).sum())}; OT rows {int((QT == 5).sum())}")


# ---------------- POST-HOC addendum (logged as a deviation in RESULTS.md) ----------------
# 1) Linear game-clock adjustment that keeps every row (no bins dropped):
#    miss ~ X*d + X*tm + d*tm  (tm = elapsed minutes / 60 - mean),  3a: (v*d + v*tm + d*tm) * h.
#    Also a quadratic version (adds X*tm^2 + d*tm^2). CR1 by game and by QB (yc.cluster_ols).
H = F["HEAD"].astype(np.int64)
DEFS = {"S4": (F["HEAD"], V, None), "1-ANH": (F["ANH"], V, None), "2-HEAD": (F["HEAD"] | F["UNINJ"], H, None),
        "3b": (F["HEAD"] | F["ANH"], H, None), "3a": (F["HEAD"] | F["ANH"], V, H)}
OUTR = []
for name, (rows, Xv, hv) in DEFS.items():
    for q13 in (False, True):
        m = rows & (BC < 2) & np.isfinite(T)
        if q13:
            m &= Q13
        idx = np.flatnonzero(m)
        x = Xv[idx].astype(float); d = (BC[idx] == 1).astype(float); y = Y[idx].astype(float)
        tm = T[idx] / 60.0; tm = (tm - tm.mean()) / 60.0       # hours, centred
        for form in ("linear", "quadratic"):
            cols = [np.ones(len(idx)), x, d, x * d, tm, x * tm, d * tm]
            if form == "quadratic":
                cols += [tm ** 2, x * tm ** 2, d * tm ** 2]
            base = np.column_stack(cols)
            if hv is None:
                Xd = base; j = 3
            else:
                h = hv[idx].astype(float)
                Xd = np.column_stack([base, base * h[:, None]]); j = base.shape[1] + 3
            r = dict(stat=name, quarters="Q1-3" if q13 else "all", form=form, n_rows=len(idx))
            for cn, cl in (("game", CLG), ("qb", CLQ)):
                b, se, G = yc.cluster_ols(y, Xd, cl[idx])
                r["est"] = b[j]; r[f"se_{cn}"] = se[j]; r[f"p_{cn}"] = pval(b[j] / se[j]); r[f"G_{cn}"] = G
            r["ci_lo"] = r["est"] - 1.96 * r["se_game"]; r["ci_hi"] = r["est"] + 1.96 * r["se_game"]
            OUTR.append(r)
OUTR = pd.DataFrame(OUTR)
OUTR.to_csv(os.path.join(OUT, "q6_linear_clock.csv"), index=False)
print("[addendum 1] linear / quadratic clock adjustment, all rows kept:")
print(OUTR.round(4).to_string(index=False))

# 2) removal-rate slope over the game for violent vs quiet dropbacks (CLOSE+DEC rows), HEAD and ANH games,
#    and violent/quiet removal rate by half (t < 30 min vs >= 30 min) and band.
SL = []
for gname, gm in (("HEAD", F["HEAD"]), ("ANH", F["ANH"]), ("UNINJ", F["UNINJ"])):
    for xname, xm in (("violent", V == 1), ("quiet", V == 0)):
        m = gm & xm & (BC < 2) & np.isfinite(T)
        sl = np.polyfit(T[m] / 60, Y[m], 1)[0]
        r = dict(group=gname, dropbacks=xname, n=int(m.sum()), slope_per_10min=10 * sl, mean_minute=T[m].mean() / 60)
        for half, hm in (("1st half", T < 1800), ("2nd half+OT", T >= 1800)):
            for bn, bm in (("CLOSE", BC == 0), ("DEC", BC == 1)):
                mm = m & hm & bm
                r[f"rate {half} {bn}"] = Y[mm].mean() if mm.any() else np.nan
                r[f"n {half} {bn}"] = int(mm.sum())
        SL.append(r)
SL = pd.DataFrame(SL)
SL.to_csv(os.path.join(OUT, "q6_violent_slopes.csv"), index=False)
print("\n[addendum 2] removal slopes and half-by-band rates, violent vs quiet:")
print(SL.round(4).T.to_string())
print(f"\ndone ({time.time() - t0:.0f}s)")
