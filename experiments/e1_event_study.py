#!/usr/bin/env python3
"""E1: within-game post-hit performance event study (dev window).

For each QB-game, find the FIRST violent event (sack or penalty-flagged hit)
with >=3 QB dropbacks before and after. Delta = mean qb_epa AFTER minus
mean qb_epa BEFORE, excluding the event play itself (sack EPA is mechanically
negative). Placebo group: no-hit QB-games with a pseudo-event index drawn from
the real events' relative-position distribution (fixed seed).

Groups:
  DIAG   diagnosed==1  (QB on concussion report for this game week / next)
  STAY   diagnosed==0, >=1 violent event
  PLACEBO no hits at all, pseudo-event
"""
import os, numpy as np, pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db = pd.read_parquet(os.path.join(HERE, "tables", "qb_dropbacks.parquet"))
g = pd.read_parquet(os.path.join(HERE, "tables", "qb_games.parquet"))

MIN_SIDE = 3
rng = np.random.default_rng(20260807)

def game_delta(plays, event_pos):
    pre = plays[plays["qb_db_idx"] < event_pos]
    post = plays[plays["qb_db_idx"] > event_pos]
    if len(pre) < MIN_SIDE or len(post) < MIN_SIDE:
        return None
    return dict(delta=post["qb_epa"].mean() - pre["qb_epa"].mean(),
                pre=pre["qb_epa"].mean(), post=post["qb_epa"].mean(),
                n_pre=len(pre), n_post=len(post),
                rel_pos=event_pos / max(plays["qb_db_idx"].max(), 1))

rows = []
rel_positions = []
for (game_id, qb), plays in db.groupby(["game_id", "passer_player_id"]):
    plays = plays.sort_values("qb_db_idx")
    if len(plays) < 2 * MIN_SIDE + 1:
        continue
    ginfo = g[(g["game_id"] == game_id) & (g["passer_player_id"] == qb)]
    if ginfo.empty:
        continue
    ginfo = ginfo.iloc[0]
    viol = plays[plays["violent"] == 1]
    if len(viol):
        ev = viol.iloc[0]
        res = game_delta(plays, ev["qb_db_idx"])
        if res:
            rel_positions.append(res["rel_pos"])
            rows.append(dict(group="DIAG" if ginfo["diagnosed"] else "STAY",
                             game_id=game_id, qb=qb, season=ginfo["season"],
                             wp_at_event=ev["wp"], exited=ginfo["exited"], **res))
    elif plays["hit_any"].sum() == 0:
        rows.append(dict(group="PLACEBO_TBD", game_id=game_id, qb=qb,
                         season=ginfo["season"], wp_at_event=np.nan,
                         exited=ginfo["exited"], delta=np.nan, pre=np.nan, post=np.nan,
                         n_pre=0, n_post=0, rel_pos=np.nan))

res = pd.DataFrame(rows)

# placebo: assign pseudo-events matching real relative-position distribution
placebo_idx = res.index[res["group"] == "PLACEBO_TBD"]
rel_arr = np.array(rel_positions)
for i in placebo_idx:
    game_id, qb = res.at[i, "game_id"], res.at[i, "qb"]
    plays = db[(db["game_id"] == game_id) & (db["passer_player_id"] == qb)].sort_values("qb_db_idx")
    pos = int(rng.choice(rel_arr) * plays["qb_db_idx"].max())
    r = game_delta(plays, pos)
    if r:
        for k, v in r.items():
            res.at[i, k] = v
        res.at[i, "group"] = "PLACEBO"
res = res[res["group"] != "PLACEBO_TBD"].dropna(subset=["delta"])

print("=== E1: post-event EPA delta (per dropback), dev 2009-2023 ===")
summ = (res.groupby("group")
        .agg(n=("delta", "size"), mean_delta=("delta", "mean"),
             se=("delta", lambda x: x.std() / np.sqrt(len(x))),
             mean_pre=("pre", "mean"), mean_post=("post", "mean")))
print(summ.round(4).to_string())

# DIAG split: exited mid-game vs finished the game
d = res[res["group"] == "DIAG"]
print("\nDIAG by exit status:")
print(d.groupby("exited").agg(n=("delta", "size"), mean_delta=("delta", "mean"),
                              se=("delta", lambda x: x.std() / np.sqrt(len(x)))).round(4).to_string())

# Welch t-tests (normal approximation for p; df large enough)
import math
for a, b in [("DIAG", "STAY"), ("DIAG", "PLACEBO"), ("STAY", "PLACEBO")]:
    xa, xb = res[res["group"] == a]["delta"], res[res["group"] == b]["delta"]
    se = math.sqrt(xa.var() / len(xa) + xb.var() / len(xb))
    t = (xa.mean() - xb.mean()) / se
    p = math.erfc(abs(t) / math.sqrt(2))
    print(f"\n{a} vs {b}: diff={xa.mean()-xb.mean():+.4f}  t={t:.2f}  p~{p:.4f}")

res.to_csv(os.path.join(HERE, "results", "e1_game_deltas.csv"), index=False)
print("\nsaved results/e1_game_deltas.csv")
