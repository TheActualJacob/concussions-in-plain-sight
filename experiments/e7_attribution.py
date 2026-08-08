#!/usr/bin/env python3
"""E7: sensitivity of headline results to the diagnosed-attribution window.

Baseline attributes an episode starting week W to game weeks W and W-1.
Variants: W-1 only (report appears the week after the game; strictest),
W only. Recomputes: E1 first-anchor DIAG-STAY delta and the E2b diagnosed
DiD under each attribution.
"""
import os, math, glob
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db = pd.read_parquet(os.path.join(HERE, "tables", "qb_dropbacks.parquet"))
g = pd.read_parquet(os.path.join(HERE, "tables", "qb_games.parquet"))
ep = pd.read_parquet(os.path.join(HERE, "tables", "conc_episodes.parquet"))
qb_ep = ep[ep["position"] == "QB"]
MIN_SIDE = 3

def diag_set(offsets):
    s = set()
    for _, r in qb_ep.iterrows():
        for off in offsets:
            s.add((r["gsis_id"], r["season"], r["start_week"] - off))
    return s

def run(offsets, label):
    ds = diag_set(offsets)
    gg = g.copy()
    gg["diagnosed"] = [int((p, s, w) in ds) for p, s, w in
                       zip(gg["passer_player_id"], gg["season"], gg["week"])]
    # E1 first-anchor deltas
    ginfo = gg.set_index(["game_id", "passer_player_id"])["diagnosed"]
    deltas = {"DIAG": [], "STAY": []}
    for (gid, qb), plays in db.groupby(["game_id", "passer_player_id"]):
        plays = plays.sort_values("qb_db_idx")
        viol = plays[plays["violent"] == 1]
        if not len(viol):
            continue
        ev = viol.iloc[0]
        pre = plays[plays["qb_db_idx"] < ev["qb_db_idx"]]
        post = plays[plays["qb_db_idx"] > ev["qb_db_idx"]]
        if len(pre) < MIN_SIDE or len(post) < MIN_SIDE:
            continue
        try:
            d = ginfo.loc[(gid, qb)]
        except KeyError:
            continue
        if isinstance(d, pd.Series):
            d = d.iloc[0]
        deltas["DIAG" if d else "STAY"].append(post["qb_epa"].mean() - pre["qb_epa"].mean())
    xa, xb = pd.Series(deltas["DIAG"]), pd.Series(deltas["STAY"])
    se = math.sqrt(xa.var()/len(xa) + xb.var()/len(xb))
    z = (xa.mean() - xb.mean()) / se
    print(f"\n--- {label} ---")
    print(f"  E1 DIAG-STAY: {xa.mean()-xb.mean():+.4f} (nDIAG={len(xa)})  z={z:.2f}  p~{math.erfc(abs(z)/math.sqrt(2)):.4f}")
    # E2b diagnosed DiD
    d2 = db.sort_values(["game_id", "posteam", "team_db_idx"]).copy()
    grp = d2.groupby(["game_id", "posteam"])["passer_player_id"]
    d2["next1"], d2["next2"] = grp.shift(-1), grp.shift(-2)
    d2 = d2[d2["next2"].notna()]
    d2["miss_next"] = ((d2["passer_player_id"] != d2["next1"])
                       & (d2["passer_player_id"] != d2["next2"])).astype(int)
    levv = (d2["wp"] - 0.5).abs()
    d2["band"] = np.where(levv <= 0.20, "CLOSE", np.where(levv > 0.35, "DECIDED", "MID"))
    d2 = d2[d2["band"] != "MID"]
    d2["diagnosed"] = [int((p, s, w) in ds) for p, s, w in
                       zip(d2["passer_player_id"], d2["season"], d2["week"])]
    dd = d2[d2["diagnosed"] == 1]
    out = {}
    for b in ("CLOSE", "DECIDED"):
        for v in (0, 1):
            cell = dd[(dd["band"] == b) & (dd["violent"] == v)]
            out[(b, v)] = (cell["miss_next"].mean(), len(cell))
    did = (out[("DECIDED", 1)][0] - out[("DECIDED", 0)][0]) - (out[("CLOSE", 1)][0] - out[("CLOSE", 0)][0])
    var = sum(p * (1 - p) / n for p, n in out.values())
    z = did / math.sqrt(var)
    print(f"  E2b diagnosed DiD: {did:+.4f}  z={z:.2f}  p~{math.erfc(abs(z)/math.sqrt(2)):.4f}"
          f"  (violent cells n={out[('CLOSE',1)][1]}/{out[('DECIDED',1)][1]})")

print("=== E7: attribution sensitivity (dev) ===")
run((0, 1), "baseline: weeks W and W-1")
run((1,), "strict: W-1 only (report the week after the game)")
run((0,), "W only (same-week report)")
