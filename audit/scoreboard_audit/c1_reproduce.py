#!/usr/bin/env python3
"""C1: independent reproduction of the S4 development estimate from raw nflverse (2009-2023 only).
Usage: /usr/local/bin/python3 -I audit/scoreboard_audit/c1_reproduce.py > audit/scoreboard_audit/out/c1_reproduce.txt
Also writes a scratch cache of the dev pbp subset (scratch path from env SB_CACHE, if set)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sb_common import *

p, inj, ep, d = build_dev()
assert p.season.max() <= 2023 and d.season.max() <= 2023 and inj.season.max() <= 2023
cache = os.environ.get("SB_CACHE")
if cache:
    p.to_parquet(cache)

print("=== C1: independent reproduction, DEV 2009-2023 ===")
print(f"pbp rows {len(p):,} | dropbacks (qb_dropback==1 & passer id) {len(d):,} | violent {int(d.violent.sum()):,}")
print(f"concussion episodes (all positions) {len(ep):,} | QB episodes (first-row position) {int(ep.is_qb.sum())}")
diag_games = d.loc[d.diag == 1, ["game_id", "passer_player_id"]].drop_duplicates()
print(f"diagnosed QB-games with >=1 dropback: {len(diag_games)} in {diag_games.game_id.nunique()} games")

x = d[(d.diag == 1) & (d.miss >= 0)]
r = did(x, cluster="game_id")
print("\nS4 (diagnosed, all quarters):", fmt(r))
rq = did(x, cluster="passer_player_id")
print(f"   clustered by QB: p {rq['p_cl']:.4f} (G={rq['G']})")
print(f"   raw: did {r['did']:.6f} se_indep {r['se_indep']:.6f} p_indep {r['p_indep']:.4f} se_cl {r['se_cl']:.6f} p_cl {r['p_cl']:.4f}")
print("   rates (DV, DQ, CV, CQ):", ", ".join(f"{v:.4f}" for v in r["rates"]))
expect = {"DECIDED-V": (31, 7), "DECIDED-Q": (311, 10), "CLOSE-V": (81, 5), "CLOSE-Q": (916, 21)}
got = {c: (r["n"][c], r["k"][c]) for c in r["n"]}
print("   matches paper cells:", got == expect)

a = d[(d.qtr <= 3) & (d.miss >= 0)]
ra = did(a, cluster="game_id")
print("\nAll-QB check, quarters 1-3:", fmt(ra))
a4 = d[(d.miss >= 0)]
print("All-QB, all quarters:", fmt(did(a4, cluster="game_id")))

# rows by band including MID, and how many diag rows lack 2 following dropbacks
dd = d[d.diag == 1]
print("\nDiagnosed-game dropbacks by band (incl. MID and truncated rows):")
print(pd.crosstab([dd.band, dd.violent], dd.miss.clip(lower=-1).map({-1: "truncated(<2 left)", 0: "stay", 1: "removed"})))
print("\nwp NaN among diagnosed dropbacks:", int(dd.wp.isna().sum()), "| among all dropbacks:", int(d.wp.isna().sum()))
# duplicate checks
print("duplicate (game_id, play_id) in pbp:", int(p.duplicated(["game_id", "play_id"]).sum()))
print("duplicate (game_id, play_id) in dropbacks:", int(d.duplicated(["game_id", "play_id"]).sum()))
print("games in pbp:", p.game_id.nunique(), "| duplicate game_id across seasons:",
      int(p.groupby("game_id").season.nunique().gt(1).sum()))
