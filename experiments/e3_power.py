#!/usr/bin/env python3
"""E3: E1 power-ups. Variants:
  A  last-violent-event anchor (vs E1's first-event)
  B  play-level regression, qb-game fixed effects, game-cluster bootstrap SE
  C  CPOE outcome (pass attempts only; decision/accuracy channel)
  D  pre-trend check (pre-event slope by group)
  E  negative control: lower-body-injury diagnosed games (should NOT show
     a head-specific excess decline)
"""
import os, glob, math
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db = pd.read_parquet(os.path.join(HERE, "tables", "qb_dropbacks.parquet"))
g = pd.read_parquet(os.path.join(HERE, "tables", "qb_games.parquet"))
MIN_SIDE = 3
gkey = ["game_id", "passer_player_id"]
db = db.sort_values(gkey + ["qb_db_idx"])
ginfo = g.set_index(gkey)

# ---- lower-body episodes for variant E ----
RAW = os.path.join(HERE, "data_raw", "nflverse")
inj = pd.concat([pd.read_parquet(f) for f in glob.glob(os.path.join(RAW, "injuries_*.parquet"))
                 if int(f[-12:-8]) <= 2023])
LOW = "nkle|nee|amstring|roin|alf|uadric|oot |oot$|oe"
is_low = (inj["report_primary_injury"].str.contains(LOW, na=False, regex=True)
          & ~inj["report_primary_injury"].str.contains("oncussion", na=False))
low = inj[is_low].sort_values(["gsis_id", "season", "week"]).copy()
low["gap"] = low.groupby(["gsis_id", "season"])["week"].diff().fillna(99)
low["ep"] = (low["gap"] > 2).cumsum()
lowep = low.groupby("ep").agg(gsis_id=("gsis_id", "first"), season=("season", "first"),
                              start_week=("week", "first"), position=("position", "first"))
lowqb = lowep[lowep["position"] == "QB"]
lowset = set()
for _, r in lowqb.iterrows():
    for off in (0, 1):
        lowset.add((r["gsis_id"], r["season"], r["start_week"] - off))

def classify(game_id, qb, season, week, diagnosed):
    if diagnosed:
        return "DIAG"
    if (qb, season, week) in lowset:
        return "LOWER"
    return "STAY"

def deltas(anchor):
    rows = []
    for (game_id, qb), plays in db.groupby(gkey):
        try:
            gi = ginfo.loc[(game_id, qb)]
        except KeyError:
            continue
        if isinstance(gi, pd.DataFrame):
            gi = gi.iloc[0]
        viol = plays[plays["violent"] == 1]
        if not len(viol):
            continue
        ev = viol.iloc[-1] if anchor == "last" else viol.iloc[0]
        pre = plays[plays["qb_db_idx"] < ev["qb_db_idx"]]
        post = plays[plays["qb_db_idx"] > ev["qb_db_idx"]]
        if len(pre) < MIN_SIDE or len(post) < MIN_SIDE:
            continue
        grp = classify(game_id, qb, gi["season"], gi["week"], gi["diagnosed"])
        rows.append(dict(group=grp, game_id=game_id, qb=qb,
                         delta=post["qb_epa"].mean() - pre["qb_epa"].mean(),
                         cpoe_delta=post["cpoe"].mean() - pre["cpoe"].mean(),
                         pre_n=len(pre), event_pos=ev["qb_db_idx"]))
    return pd.DataFrame(rows)

def summarize(res, col, label):
    print(f"\n--- {label} ---")
    t = res.groupby("group")[col].agg(["size", "mean", "sem"])
    print(t.round(4).to_string())
    for a in ("DIAG", "LOWER"):
        if a in t.index:
            xa, xb = res[res["group"] == a][col].dropna(), res[res["group"] == "STAY"][col].dropna()
            se = math.sqrt(xa.var()/len(xa) + xb.var()/len(xb))
            z = (xa.mean() - xb.mean()) / se
            print(f"  {a}-STAY: {xa.mean()-xb.mean():+.4f}  z={z:.2f}  p~{math.erfc(abs(z)/math.sqrt(2)):.4f}")

print("=== E3 (dev 2009-2023) ===")
resA = deltas("last")
summarize(resA, "delta", "A: last-violent-event anchor, EPA delta")
resF = deltas("first")
summarize(resF, "delta", "A': FIRST-event anchor, EPA delta (E1 spec + LOWER control)")
summarize(resF, "cpoe_delta", "C: first-event anchor, CPOE delta")
summarize(resA, "cpoe_delta", "C': last-event anchor, CPOE delta")

# ---- B: play-level FE regression, FIRST-event anchor (kept spec) ----
ev_pos = resF.set_index(["game_id", "qb"])[["event_pos", "group"]]
pl = db.merge(ev_pos, left_on=gkey, right_index=True)
pl = pl[pl["qb_db_idx"] != pl["event_pos"]].copy()
pl["post"] = (pl["qb_db_idx"] > pl["event_pos"]).astype(float)
pl["post_diag"] = pl["post"] * (pl["group"] == "DIAG")
pl["t"] = pl["qb_db_idx"].astype(float)
pl = pl.dropna(subset=["qb_epa"])
key = pl["game_id"].astype(str) + "|" + pl["passer_player_id"]
X = pl[["post", "post_diag", "t"]].copy()
X["y"] = pl["qb_epa"]
Xd = X - X.groupby(key.values).transform("mean")   # absorb qb-game FE
A = Xd[["post", "post_diag", "t"]].values
y = Xd["y"].values
beta = np.linalg.lstsq(A, y, rcond=None)[0]
rng = np.random.default_rng(7)
games = key.unique()
gidx = {k: np.flatnonzero(key.values == k) for k in games}
bs = []
for _ in range(500):
    draw = rng.choice(games, size=len(games), replace=True)
    idx = np.concatenate([gidx[k] for k in draw])
    bs.append(np.linalg.lstsq(A[idx], y[idx], rcond=None)[0])
bs = np.array(bs)
print("\n--- B: play-level FE regression (last-event anchor), cluster-bootstrap 500 ---")
for i, name in enumerate(["post (all)", "post x DIAG", "trend t"]):
    se = bs[:, i].std()
    z = beta[i] / se
    print(f"  {name}: b={beta[i]:+.4f}  se={se:.4f}  z={z:.2f}  p~{math.erfc(abs(z)/math.sqrt(2)):.4f}")

# ---- D: pre-trend ----
print("\n--- D: pre-event trend (slope of qb_epa on within-game dropback idx, pre-window) ---")
pre = db.merge(ev_pos, left_on=gkey, right_index=True)
pre = pre[pre["qb_db_idx"] < pre["event_pos"]].dropna(subset=["qb_epa"])
for grp_name, d in pre.groupby("group"):
    x, yv = d["qb_db_idx"].values.astype(float), d["qb_epa"].values
    slope = np.polyfit(x, yv, 1)[0]
    print(f"  {grp_name}: n_plays={len(d)}  pre-slope={slope:+.5f} EPA/dropback-index")

resA.to_csv(os.path.join(HERE, "results", "e3_deltas_last.csv"), index=False)
print("\nsaved results/e3_deltas_last.csv")
