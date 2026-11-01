#!/usr/bin/env python3
"""
final_run_cfb.py — pre-registered CFB replication runner. See PREREGISTRATION_CFB.md.

Runs C1-C4 on CFB 2014-2025 using e1()/e2b() copied verbatim from the frozen NFL runner (stats_frozen.py).
Env: PLUMBING=1 permutes every label across QB-games (seeded) to check the pipeline end to end; its numbers
are null by construction and reveal nothing about the real result. Default = OFFICIAL RUN (run once).
"""
import os, math
import numpy as np, pandas as pd
from stats_frozen import e1, e2b

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "..", "cache")
PLUMB = os.environ.get("PLUMBING") == "1"
print(f"=== {'PLUMBING CHECK (labels permuted; results meaningless)' if PLUMB else 'OFFICIAL CFB RUN'} ===")

db = pd.read_parquet(os.path.join(CACHE, "cfb_dropbacks.parquet"))
g = pd.read_parquet(os.path.join(CACHE, "cfb_games.parquet"))
if PLUMB:
    rng = np.random.default_rng(7)
    for c in ["diag_broad", "diag_strict", "lower_body"]:
        g[c] = rng.permutation(g[c].values)
print(f"seasons {int(db.season.min())}-{int(db.season.max())} | dropbacks {len(db):,} | QB-games {len(g):,}")

def with_diag(gx, col):
    gx = gx.copy(); gx["diag"] = gx[col]; return gx

def e1_season_fe(dbx, gx):
    """C3-FE: game-level E1 deltas regressed on diag + season fixed effects (OLS, HC1 SE).
    Deltas built exactly as in e1(): first violent event, >=3 dropbacks each side, event play excluded."""
    ginfo = gx.set_index(["game_id", "passer_player_id"])[["diag", "season"]]
    rows = []
    for (gid, qb), plays in dbx.groupby(["game_id", "passer_player_id"]):
        plays = plays.sort_values("qb_db_idx")
        viol = plays[plays["violent"] == 1]
        if not len(viol): continue
        ev = viol.iloc[0]
        pre, post = plays[plays.qb_db_idx < ev.qb_db_idx], plays[plays.qb_db_idx > ev.qb_db_idx]
        if len(pre) < 3 or len(post) < 3 or (gid, qb) not in ginfo.index: continue
        row = ginfo.loc[(gid, qb)]
        if isinstance(row, pd.DataFrame):   # same duplicate-key guard as e1()
            row = row.iloc[0]
        d, s = row["diag"], row["season"]
        rows.append((post.qb_epa.mean() - pre.qb_epa.mean(), int(d), int(s)))
    r = pd.DataFrame(rows, columns=["delta", "diag", "season"])
    X = pd.get_dummies(r.season, prefix="s", drop_first=True, dtype=float)
    X.insert(0, "diag", r.diag.astype(float)); X.insert(0, "const", 1.0)
    X, y = X.values, r.delta.values
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    e = y - X @ beta
    n, k = X.shape
    XtXi = np.linalg.inv(X.T @ X)
    V = XtXi @ (X.T * e**2) @ X @ XtXi * n / (n - k)
    b, se = beta[1], math.sqrt(V[1, 1])
    return dict(diff=b, se=se, z=b / se, p=math.erfc(abs(b / se) / math.sqrt(2)), n_diag=int(r.diag.sum()))

def e2b_ddd(dbx, gx):
    """C4-DDD: diagnosed-game DiD minus the same DiD in undiagnosed games (both via the frozen e2b),
    removing the population garbage-time removal pattern that CFB shows and the NFL did not."""
    a = e2b(dbx, gx, diag_only=True)
    gu = gx.copy(); gu["diag"] = 1 - gu["diag"]
    b = e2b(dbx, gu, diag_only=True)
    d = a["did"] - b["did"]
    se = math.sqrt((a["did"] / a["z"]) ** 2 + (b["did"] / b["z"]) ** 2)
    return dict(did=d, z=d / se, p=math.erfc(abs(d / se) / math.sqrt(2)), base=b["did"])

def fmt_e1(r):  return f"{r['diff']:+.4f} (n_diag={r['n_diag']})  z={r['z']:.2f}  p~{r['p']:.4f}"
def fmt_did(r): return f"{r['did']:+.4f}  z={r['z']:.2f}  p~{r['p']:.4f}  cells={r['cells']}"

for tier in ["diag_broad", "diag_strict"]:
    gx = with_diag(g, tier)
    d = gx[gx.diag == 1]
    fin = d[d.exited == 0]
    inj = db[db.has_injury_text].groupby(["game_id", "passer_player_id"]).size()
    no_ment = sum((k not in inj.index) for k in zip(d.game_id, d.passer_player_id))
    tag = "PRIMARY (broad)" if tier == "diag_broad" else "SENSITIVITY (strict)"
    print(f"\n--- {tag} ---")
    print(f"C1 labeled QB-games: {len(d)} | finished: {len(fin)} ({len(fin)/len(d):.1%})")
    print(f"C2 no in-game injury text in the QB's play-by-play: {no_ment}/{len(d)} ({no_ment/len(d):.1%})")
    print(f"C3 E1 DIAG-STAY delta: {fmt_e1(e1(db, gx))}")
    if tier == "diag_broad":
        r = e1_season_fe(db, gx)
        print(f"C3-FE E1 with season fixed effects: {r['diff']:+.4f} (n_diag={r['n_diag']})  z={r['z']:.2f}  p~{r['p']:.4f}")
    print(f"C4 diagnosed DiD: {fmt_did(e2b(db, gx, diag_only=True))}")
    if tier == "diag_broad":
        r = e2b_ddd(db, gx)
        print(f"C4-DDD diagnosed minus undiagnosed DiD: {r['did']:+.4f}  z={r['z']:.2f}  p~{r['p']:.4f}  (undiagnosed DiD {r['base']:+.4f})")

neg = with_diag(g[g.diag_broad == 0], "lower_body")
print(f"\n--- NEGATIVE CONTROL ---\nC3-NEG E1 LOWER-STAY delta (lower-body injury games vs hit-but-unlabeled): {fmt_e1(e1(db, neg))}")
print(f"C4-NULL all-games Q1-3 DiD: {fmt_did(e2b(db, with_diag(g, 'diag_broad'), diag_only=False, q13=True))}")
print("\nrun complete.")
