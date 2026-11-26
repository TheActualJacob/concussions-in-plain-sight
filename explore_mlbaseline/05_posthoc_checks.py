#!/usr/bin/env python3
"""05: POST HOC checks, NOT pre-specified (written after 04_estimates.py had run). DEV 2009-2023 ONLY.
  (1) Code check of the I1 permutation p: an independent, slow implementation (full shuffles with rng.permutation,
      5,000 shuffles, different seed) for P and the change score under (b+fixes) and (m).
  (2) Scale of the game-level component among STAY games under (b+fixes): cov(pre_res, post_res) estimates the
      variance of a QB-game "level" shared by the two windows (if it is constant within the game). Descriptive only.
Writes out/05_posthoc_checks.log (via stdout).
Usage: /usr/local/bin/python3 -B -W ignore explore_mlbaseline/05_posthoc_checks.py > explore_mlbaseline/out/05_posthoc_checks.log
"""
import sys

sys.dont_write_bytecode = True
import math  # noqa: E402
import os  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mlcommon as mc  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

db, fr, S, low, excl = mc.load_cached()
pr = pd.read_parquet(os.path.join(mc.OUT, "preds.parquet"))
assert (pr.play_id.values == db.play_id.values).all() and (pr.game_id.values == db.game_id.values).all()
R = pd.DataFrame({"game_id": db.game_id.values, "qb": db.passer_player_id.values, "idx": db.qb_db_idx.values,
                  "r": db.qb_epa.values - pr.pred_primary.values})
R = R.merge(fr[fr.in_primary][["game_id", "qb", "anchor_idx"]], on=["game_id", "qb"])
R["win"] = np.where(R.idx < R.anchor_idx, "pre", np.where(R.idx > R.anchor_idx, "post", "anchor"))
W = R[R.win != "anchor"].groupby(["game_id", "qb", "win"]).r.mean().unstack("win")
W = W.rename(columns={"pre": "res_pre", "post": "res_post"}).reset_index()
F = fr[fr.in_primary].merge(W, on=["game_id", "qb"])
mc.assert_dev(F)
assert len(F) == 5720
print("POST HOC (not pre-specified)\n")


def welch_t(a, b):
    return (a.mean() - b.mean()) / math.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))


print("(1) independent permutation check (rng.permutation full shuffles, 5,000, seed 7)")
for s in ("b_fixes", "m"):
    ds = F[F["g_" + s].isin(["DIAG", "STAY"])]
    isd = (ds["g_" + s] == "DIAG").values
    for lab, col in (("P", "res_post"), ("change score", "delta")):
        x = ds[col].values
        t0 = welch_t(x[isd], x[~isd])
        rng = np.random.default_rng(7)
        c = 0
        for _ in range(5000):
            lab_ = rng.permutation(isd)
            c += abs(welch_t(x[lab_], x[~lab_])) >= abs(t0)
        print(f"   {s:8s} {lab:13s} t {t0:+.3f}; permutation p {(1 + c) / 5001:.4f} ({c} of 5,000 at least as extreme)")

print("\n(2) game-level component among (b+fixes) STAY games (residuals from the primary model)")
st = F[F.g_b_fixes == "STAY"]
cv = np.cov(st.res_pre, st.res_post)[0, 1]
print(f"   n {len(st)}; SD pre_res {st.res_pre.std():.3f}; SD post_res {st.res_post.std():.3f}; cov {cv:+.4f}; "
      f"corr {st.res_pre.corr(st.res_post):+.3f}")
if cv > 0:
    sdu = math.sqrt(cv)
    print(f"   implied SD of a within-game-constant QB-game level u: {sdu:.3f} EPA/dropback")
    print(f"   for u alone to produce P = -0.241 under (b+fixes), the 43 DIAG games would have to average "
          f"{0.241 / sdu:.1f} SD of u below STAY games")
print("   Caveat: this bounds only a level that is shared by the pre- and post-hit windows. A difference that starts at "
      "the hit (for example, a pass rush that keeps winning after it) is not bounded by it, and the placebo cannot see it.")
