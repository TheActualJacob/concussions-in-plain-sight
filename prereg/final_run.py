#!/usr/bin/env python3
"""FROZEN pre-registered runner. See PREREGISTRATION.md. Runs S1-S4 on the
sealed seasons and pooled 2009-max. Self-contained; no experiment imports.
Env: PSEUDO_SEALED="2022,2023" runs the plumbing check on dev pseudo-sealed
seasons (permitted pre-unseal); default sealed = 2024,2025."""
import os, re, math
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEALED = [int(x) for x in os.environ.get("PSEUDO_SEALED", "2024,2025").split(",")]
MODE = "PLUMBING-CHECK (pseudo-sealed)" if "PSEUDO_SEALED" in os.environ else "OFFICIAL SEALED RUN"

db = pd.read_parquet(os.path.join(HERE, "tables", "qb_dropbacks.parquet"))
g = pd.read_parquet(os.path.join(HERE, "tables", "qb_games.parquet"))
ep = pd.read_parquet(os.path.join(HERE, "tables", "conc_episodes.parquet"))
print(f"=== {MODE} ===\nsealed seasons: {SEALED} | table seasons: {int(db['season'].min())}-{int(db['season'].max())}")

qb_ep = ep[ep["position"] == "QB"]
strict = set((r["gsis_id"], r["season"], r["start_week"] - 1) for _, r in qb_ep.iterrows())
g = g.copy()
g["diag"] = [int((p, s, w) in strict) for p, s, w in zip(g["passer_player_id"], g["season"], g["week"])]
PAT = re.compile(r"([A-Z]{2,3})-(\d+)-([A-Z]\.[A-Za-z'\-\. ]+?) was injured")

def mention(gi):
    plays = db[(db["game_id"] == gi["game_id"]) & (db["passer_player_id"] == gi["passer_player_id"])]
    return any(m.group(3).strip().lower() == str(gi["passer_player_name"]).lower()
               for _, p in plays.iterrows() for m in PAT.finditer(p["desc"] or ""))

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

for label, seasons in [("SEALED-ONLY", SEALED),
                       ("POOLED", sorted(db["season"].unique()))]:
    dbx = db[db["season"].isin(seasons)]
    gx = g[g["season"].isin(seasons)]
    d = gx[gx["diag"] == 1]
    fin = d[d["exited"] == 0]
    no_ment = sum(0 if mention(gi) else 1 for _, gi in d.iterrows())
    r1 = e1(dbx, gx)
    r4 = e2b(dbx, gx, diag_only=True)
    r4n = e2b(dbx, gx, diag_only=False, q13=True)
    print(f"\n--- {label} ({int(min(seasons))}-{int(max(seasons))}) ---")
    print(f"S1 diagnosed QB-games: {len(d)} | finished: {len(fin)} ({len(fin)/len(d):.1%} )" if len(d) else "S1: no diagnosed games")
    print(f"S2 no in-game mention: {no_ment}/{len(d)} ({no_ment/len(d):.1%})" if len(d) else "S2: n/a")
    print(f"S3 E1 DIAG-STAY delta: {r1['diff']:+.4f} (n_diag={r1['n_diag']})  z={r1['z']:.2f}  p~{r1['p']:.4f}")
    print(f"S4 diagnosed DiD: {r4['did']:+.4f}  z={r4['z']:.2f}  p~{r4['p']:.4f}  cells={r4['cells']}")
    print(f"S4-null all-games Q1-3 DiD: {r4n['did']:+.4f}  z={r4n['z']:.2f}  p~{r4n['p']:.4f}")
print("\nrun complete.")
