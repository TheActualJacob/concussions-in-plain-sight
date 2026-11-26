#!/usr/bin/env python3
"""01: rebuild the S3 frame exactly as explore_bigscreen/r2_s3_robustness.py and assert the existing numbers.
DEV 2009-2023 ONLY. Only the change-score (existing, already-known) estimate is computed here.

Writes (ids only, no names):
  out/dropbacks.parquet   every dropback (qb_dropback==1, passer id) with pre-snap columns + qb_epa/sack/violent
  out/frame.parquet       every (game, QB) with a violent dropback: anchor, n_pre, n_post, pre/post/delta, groups
  out/sets.json           label sets (all of rc.build()["S"] and hc.Ctx.sets), LOWER keys, training-exclusion games
  out/01_changescore.csv  change-score R0 / era / DIAG-LOWER / leave-one-out for the reported sets
Usage: /usr/local/bin/python3 -B -W ignore explore_mlbaseline/01_reproduce.py > explore_mlbaseline/out/01_reproduce.log
"""
import sys

sys.dont_write_bytecode = True
import os  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mlcommon as mc  # noqa: E402

sys.path.insert(0, os.path.join(mc.ROOT, "explore_bigscreen"))
import r0_common as rc  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, os.path.join(mc.ROOT, "audit"))
import common as acommon  # noqa: E402  (lower_body_sets() only: dev raw injuries; load_tables() NOT used)

B = rc.build(extra_cols=mc.EXTRA_COLS, with_removal=False)
C, S = B["C"], B["S"]
db = C.d.sort_values(["game_id", "play_id"]).copy()
rc.hc.assert_dev(db)
mc.assert_dev(db)
db["qb_db_idx"] = db.groupby(["game_id", "passer_player_id"]).cumcount()
low_strict, _ = acommon.lower_body_sets()
assert all(2009 <= k[1] <= 2023 for k in low_strict)

# ---------------- frame (identical loop to r2; additionally keeps QB-games that fail the >=3 rule)
rows = []
for (gid, qb), plays in db.groupby(["game_id", "passer_player_id"]):
    viol = plays[plays.violent == 1]
    if not len(viol):
        continue
    ev = viol.iloc[0].qb_db_idx
    pre, post = plays[plays.qb_db_idx < ev].qb_epa, plays[plays.qb_db_idx > ev].qb_epa
    rows.append(dict(game_id=gid, qb=qb, season=int(plays.season.iloc[0]), week=int(plays.week.iloc[0]),
                     anchor_idx=int(ev), n_pre=len(pre), n_post=len(post),
                     pre=pre.mean() if len(pre) else np.nan, post=post.mean() if len(post) else np.nan))
fa = pd.DataFrame(rows)
fa["delta"] = fa.post - fa.pre
fa["in_primary"] = (fa.n_pre >= 3) & (fa.n_post >= 3)
fa["in_expanded"] = fa.n_post >= 3
mc.assert_dev(fa)
base = fa[fa.in_primary].reset_index(drop=True)
assert len(base) == 5720, len(base)
print(f"S3 frame: {len(base)} QB-games (asserted 5,720). Expanded frame (>=3 post only): {int(fa.in_expanded.sum())}")

ALLSETS = ["a", "b_fixes", "m", "d", "d_fix"]
for s in ALLSETS:
    fa["g_" + s] = mc.groups_for(fa, S[s], low_strict)
base = fa[fa.in_primary].reset_index(drop=True)

# ---------------- reproduce R0 (and era, DIAG-LOWER, leave-one-out) against r2_s3_robustness.csv
r2 = pd.read_csv(os.path.join(rc.OUT, "r2_s3_robustness.csv")).set_index(["set", "check"])
R = []
for s in ALLSETS:
    g = base["g_" + s]
    D, ST, LO = base[g == "DIAG"], base[g == "STAY"], base[g == "LOWER"]
    w = mc.welch(D.delta, ST.delta)
    wl = mc.welch(D.delta, LO.delta)
    assert abs(w["est"] - r2.loc[(s, "R0 base"), "est"]) < 1e-9, s
    assert abs(w["p"] - r2.loc[(s, "R0 base"), "p"]) < 1e-9, s
    assert w["n_a"] == r2.loc[(s, "R0 base"), "n_diag"], s
    assert abs(wl["est"] - r2.loc[(s, "R0 base"), "vs_lower"]) < 1e-9, s
    R.append(dict(set=s, check="base", est=w["est"], se=w["se"], lo=w["lo"], hi=w["hi"], p=w["p"], n_diag=w["n_a"],
                  n_stay=w["n_b"], n_lower=wl["n_b"], vs_lower=wl["est"], se_lower=wl["se"], p_lower=wl["p"]))
    print(f"{s:8s} change score DIAG-STAY {w['est']:+.3f} (SE {w['se']:.4f}; CI {w['lo']:+.3f} to {w['hi']:+.3f}; "
          f"p {w['p']:.4f}; n {w['n_a']} vs {w['n_b']}) | DIAG-LOWER {wl['est']:+.3f} (p {wl['p']:.3f}; n LOWER {wl['n_b']})")
    for era, sel in (("2009-2012", base.season <= 2012), ("2013-2023", base.season >= 2013)):
        bb = base[sel]
        gg = bb["g_" + s]
        we = mc.welch(bb[gg == "DIAG"].delta, bb[gg == "STAY"].delta)
        wle = mc.welch(bb[gg == "DIAG"].delta, bb[gg == "LOWER"].delta)
        assert abs(we["est"] - r2.loc[(s, f"R0 era {era}"), "est"]) < 1e-9, (s, era)
        R.append(dict(set=s, check=f"era {era}", est=we["est"], se=we["se"], lo=we["lo"], hi=we["hi"], p=we["p"],
                      n_diag=we["n_a"], n_stay=we["n_b"], vs_lower=wle["est"], p_lower=wle["p"]))
    loo = []
    for i in D.index:
        Dx = D.drop(i)
        loo.append((mc.welch(Dx.delta, ST.delta)["est"], D.loc[i, "game_id"]))
    L = pd.DataFrame(loo, columns=["est", "dropped"])
    assert abs(L.est.min() - r2.loc[(s, "R1 LOGO min"), "est"]) < 1e-9, s
    assert abs(L.est.max() - r2.loc[(s, "R1 LOGO max"), "est"]) < 1e-9, s
    R.append(dict(set=s, check="LOO min", est=L.est.min(), note=f"without {L.loc[L.est.idxmin(), 'dropped']}"))
    R.append(dict(set=s, check="LOO max", est=L.est.max(), note=f"without {L.loc[L.est.idxmax(), 'dropped']}"))
    for gid in mc.INFLUENTIAL:
        if gid in set(D.game_id):
            R.append(dict(set=s, check=f"without {gid}", est=float(L.loc[L.dropped == gid, "est"].iloc[0])))
bf = [r for r in R if r["set"] == "b_fixes" and r["check"] == "base"][0]
assert round(bf["est"], 3) == -0.257 and bf["n_diag"] == 43 and bf["n_stay"] == 5553
print("\nREPRODUCTION CHECK PASSED: frame 5,720; (b+fixes) -0.257, n 43 vs 5553; R0, era, DIAG-LOWER and "
      "leave-one-out min/max for (a), (b+fixes), (m), (d), (d-fix) equal r2_s3_robustness.csv to 1e-9.")
pd.DataFrame(R).to_csv(os.path.join(mc.OUT, "01_changescore.csv"), index=False)

# ---------------- training exclusion: union of every label set (rc.build()["S"] and hc.Ctx.sets) + LOWER
allkeys = set()
for v in list(S.values()) + list(C.sets.values()):
    allkeys |= set(v)
excl = set()
n_unmapped = 0
for k in allkeys | set(low_strict):
    if k in C.key2game:
        excl.add(C.key2game[k][0])
    else:
        n_unmapped += 1
assert all(k in C.key2game for k in allkeys)      # every diagnosed key has a QB-game
print(f"\ntraining exclusion: {len(allkeys)} diagnosed keys (union of {sorted(S)} and {sorted(C.sets)}), "
      f"{len(low_strict)} LOWER keys ({n_unmapped} LOWER keys have no QB-game); {len(excl)} game_ids excluded")
for s in mc.SETS:
    gids = {C.key2game[k][0] for k in S[s]}
    assert gids <= excl
print("sizes of the label sets:", {s: len(S[s]) for s in sorted(S)})

mc.save_json(dict(sets={s: mc.keys_to_list(v) for s, v in S.items()},
                  ctx_sets={s: mc.keys_to_list(v) for s, v in C.sets.items()},
                  lower_strict=mc.keys_to_list(low_strict), excluded_game_ids=sorted(excl)), "sets.json")

# ---------------- write dropbacks (no names / free text)
keep = ["game_id", "play_id", "season", "season_type", "week", "game_date", "posteam", "defteam", "home_team",
        "away_team", "passer_player_id", "qb_db_idx", "play_type", "violent", "sack", "qb_hit", "qb_scramble",
        "interception", "qb_epa", "down", "ydstogo", "yardline_100", "goal_to_go", "ep", "qtr",
        "half_seconds_remaining", "game_seconds_remaining", "score_differential", "posteam_timeouts_remaining",
        "defteam_timeouts_remaining", "spread_line", "total_line", "roof", "surface", "temp", "wind", "location",
        "div_game", "wp"]
assert not (set(keep) & mc.NAME_COLS)
out = db[keep].reset_index(drop=True)
mc.assert_dev(out)
out.to_parquet(os.path.join(mc.OUT, "dropbacks.parquet"), index=False)
fa.to_parquet(os.path.join(mc.OUT, "frame.parquet"), index=False)
print(f"wrote dropbacks.parquet ({len(out)} rows, seasons {out.season.min()}-{out.season.max()}) and frame.parquet "
      f"({len(fa)} QB-games with a violent dropback)")
print(f"qb_epa missing on {int(out.qb_epa.isna().sum())} dropbacks")
