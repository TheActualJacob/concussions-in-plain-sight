"""stats_frozen.py — e1() and e2b() copied VERBATIM from prereg/final_run.py (frozen NFL runner,
lines below unchanged). Imported by the CFB runner and by the NFL port check so both use identical code."""
import math
import numpy as np, pandas as pd

def e1(dbx, gx):
    ginfo = gx.set_index(["game_id", "passer_player_id"])["diag"]
    deltas = {1: [], 0: []}
    for (gid, qb), plays in dbx.groupby(["game_id", "passer_player_id"]):
        plays = plays.sort_values("qb_db_idx")
        viol = plays[plays["violent"] == 1]
        if not len(viol):
            continue
        ev = viol.iloc[0]
        pre = plays[plays["qb_db_idx"] < ev["qb_db_idx"]]
        post = plays[plays["qb_db_idx"] > ev["qb_db_idx"]]
        if len(pre) < 3 or len(post) < 3:
            continue
        try:
            d = ginfo.loc[(gid, qb)]
        except KeyError:
            continue
        if isinstance(d, pd.Series):
            d = d.iloc[0]
        deltas[int(d)].append(post["qb_epa"].mean() - pre["qb_epa"].mean())
    xa, xb = pd.Series(deltas[1], dtype=float), pd.Series(deltas[0], dtype=float)
    if len(xa) < 2:
        return dict(diff=np.nan, n_diag=len(xa), z=np.nan, p=np.nan)
    se = math.sqrt(xa.var() / len(xa) + xb.var() / len(xb))
    z = (xa.mean() - xb.mean()) / se
    return dict(diff=xa.mean() - xb.mean(), n_diag=len(xa), z=z, p=math.erfc(abs(z) / math.sqrt(2)))

def e2b(dbx, gx, diag_only, q13=False):
    d2 = dbx.sort_values(["game_id", "posteam", "team_db_idx"]).copy()
    grp = d2.groupby(["game_id", "posteam"])["passer_player_id"]
    d2["next1"], d2["next2"] = grp.shift(-1), grp.shift(-2)
    d2 = d2[d2["next2"].notna()]
    d2["miss"] = ((d2["passer_player_id"] != d2["next1"]) & (d2["passer_player_id"] != d2["next2"])).astype(int)
    lev = (d2["wp"] - 0.5).abs()
    d2["band"] = np.where(lev <= 0.20, "CLOSE", np.where(lev > 0.35, "DECIDED", "MID"))
    d2 = d2[d2["band"] != "MID"]
    dg = gx.set_index(["game_id", "passer_player_id"])["diag"]
    key = list(zip(d2["game_id"], d2["passer_player_id"]))
    d2["diag"] = [int(dg.get(k, 0)) if not isinstance(dg.get(k, 0), pd.Series) else int(dg.get(k, 0).iloc[0]) for k in key]
    if diag_only:
        d2 = d2[d2["diag"] == 1]
    if q13:
        d2 = d2[d2["qtr"] <= 3]
    out = {}
    for b in ("CLOSE", "DECIDED"):
        for v in (0, 1):
            c = d2[(d2["band"] == b) & (d2["violent"] == v)]
            out[(b, v)] = (c["miss"].mean() if len(c) else np.nan, len(c))
    if any(n == 0 for _, n in out.values()):
        return dict(did=np.nan, z=np.nan, p=np.nan, cells={k: v[1] for k, v in out.items()})
    did = (out[("DECIDED", 1)][0] - out[("DECIDED", 0)][0]) - (out[("CLOSE", 1)][0] - out[("CLOSE", 0)][0])
    var = sum(p * (1 - p) / n for p, n in out.values() if n > 0 and not math.isnan(p))
    z = did / math.sqrt(var)
    return dict(did=did, z=z, p=math.erfc(abs(z) / math.sqrt(2)), cells={k: v[1] for k, v in out.items()})

