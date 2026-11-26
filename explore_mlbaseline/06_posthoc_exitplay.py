#!/usr/bin/env python3
"""06 (POST HOC, not in PRESPEC.md; written by the reviewing session after 04 was seen). DEV 2009-2023 ONLY.

Question: how much of the post-hit gap sits on the play that ended the QB's day? The anchor is the FIRST violent
dropback, which is usually not the injury play. For a QB hurt later and pulled, the post-hit window then contains
the injury play itself (often a sack or a hit, so a bad play by construction) and stops right after it. An
undiagnosed QB's window runs to the end of the game. That can make the diagnosed post-hit mean low with no change
in how the QB was playing.

Uses only the cached files written by 01-03 (out/dropbacks.parquet, frame.parquet, preds.parquet, sets.json).
Same frame, same groups, same primary residual (qb_epa - pred_primary) as 04_estimates.py.
  C0  primary as reported (check)
  C1  post window without the QB's last dropback of the game            (all groups)
  C2  post window without his last two dropbacks                         (all groups)
  C3  post window without violent dropbacks                              (all groups)
  C4  post window without any sack                                       (all groups)
  C5  C1 and C4 together
  C6  DIAG split by whether the QB left early (paper rule: his last dropback came >= 2 team dropbacks before
      the team's last) vs finished; each against all STAY, and finished DIAG against finished STAY
  D   descriptives of the last dropback
Usage: /usr/local/bin/python3 -W ignore explore_mlbaseline/06_posthoc_exitplay.py > explore_mlbaseline/out/06_posthoc_exitplay.log
"""
import numpy as np
import pandas as pd

import mlcommon as mc

db, fr, S, low, excl = mc.load_cached()
pr = pd.read_parquet(mc.os.path.join(mc.OUT, "preds.parquet"))
mc.assert_dev(pr)
assert (pr.game_id.values == db.game_id.values).all() and (pr.play_id.values == db.play_id.values).all()
db = db.assign(res=db.qb_epa.values - pr.pred_primary.values, qb=db.passer_player_id.values)

# left early (paper rule), from team dropback order
db = db.sort_values(["game_id", "play_id"]).reset_index(drop=True)
db["team_idx"] = db.groupby(["game_id", "posteam"]).cumcount()
team_last = db.groupby(["game_id", "posteam"]).team_idx.transform("max")
g = db.assign(team_last=team_last).groupby(["game_id", "qb"]).agg(
    last_idx=("qb_db_idx", "max"), last_team_idx=("team_idx", "max"), team_last=("team_last", "first")).reset_index()
g["left_early"] = (g.team_last - g.last_team_idx) >= 2

F = fr[fr.in_primary].merge(g[["game_id", "qb", "last_idx", "left_early"]], on=["game_id", "qb"], how="left")
assert len(F) == 5720 and F.left_early.notna().all()
R = db.merge(F[["game_id", "qb", "anchor_idx", "last_idx"]], on=["game_id", "qb"], how="inner")
R = R[(R.qb_db_idx > R.anchor_idx) & R.res.notna()].copy()
R["from_end"] = R.last_idx - R.qb_db_idx          # 0 = the QB's last dropback of the game


def game_means(mask, min_n=1):
    x = R[mask].groupby(["game_id", "qb"]).res.agg(["mean", "size"])
    return x[x["size"] >= min_n]["mean"].rename("y")


def contrast(y, ks, label, diag_sel=None, stay_sel=None):
    f = F.merge(y.reset_index(), on=["game_id", "qb"], how="inner")
    grp = mc.groups_for(f, ks, low)
    d, s = f[grp == "DIAG"], f[grp == "STAY"]
    if diag_sel is not None:
        d = d[diag_sel(d)]
    if stay_sel is not None:
        s = s[stay_sel(s)]
    w = mc.welch(d.y, s.y)
    print(f"   {label:58s} {w['est']:+.3f} (SE {w['se']:.3f}; 95% CI {w['lo']:+.3f} to {w['hi']:+.3f}; "
          f"p {w['p']:.4f}; n {w['n_a']} vs {w['n_b']})")
    return w


print("POST HOC (not pre-specified). Primary residual = qb_epa - pred_primary; primary frame; DIAG - STAY, Welch.\n")
ALL = pd.Series(True, index=R.index)
for s in mc.SETS:
    ks = S[s]
    print(f"===== {mc.LBL[s]} =====")
    contrast(game_means(ALL), ks, "C0 primary as reported")
    contrast(game_means(R.from_end >= 1), ks, "C1 without the QB's last dropback")
    contrast(game_means(R.from_end >= 2), ks, "C2 without his last two dropbacks")
    contrast(game_means(R.violent != 1), ks, "C3 without violent dropbacks")
    contrast(game_means(R.sack != 1), ks, "C4 without sacks")
    contrast(game_means((R.sack != 1) & (R.from_end >= 1)), ks, "C5 without sacks and without the last dropback")
    y = game_means(ALL)
    contrast(y, ks, "C6a DIAG who left early vs all STAY", diag_sel=lambda d: d.left_early)
    contrast(y, ks, "C6b DIAG who finished vs all STAY", diag_sel=lambda d: ~d.left_early)
    contrast(y, ks, "C6c DIAG who finished vs STAY who finished", diag_sel=lambda d: ~d.left_early,
             stay_sel=lambda d: ~d.left_early)
    y1 = game_means(R.from_end >= 1)
    contrast(y1, ks, "C6d left-early DIAG, without the last dropback, vs STAY", diag_sel=lambda d: d.left_early)
    # descriptives of the last dropback
    f = F.assign(grp=mc.groups_for(F, ks, low))
    last = R[R.from_end == 0].merge(f[["game_id", "qb", "grp", "left_early"]], on=["game_id", "qb"])
    rest = R[R.from_end >= 1].merge(f[["game_id", "qb", "grp", "left_early"]], on=["game_id", "qb"])
    for nm, sel_l, sel_r in (("DIAG left early", (last.grp == "DIAG") & last.left_early,
                              (rest.grp == "DIAG") & rest.left_early),
                             ("DIAG finished", (last.grp == "DIAG") & ~last.left_early,
                              (rest.grp == "DIAG") & ~rest.left_early),
                             ("STAY", last.grp == "STAY", rest.grp == "STAY")):
        L, O = last[sel_l], rest[sel_r]
        print(f"   D  {nm:16s} games {len(L):5d} | last dropback: sack {L.sack.mean():.1%}, violent "
              f"{L.violent.mean():.1%}, mean residual {L.res.mean():+.3f} | his other post-hit dropbacks: sack "
              f"{O.sack.mean():.1%}, mean residual {O.res.mean():+.3f} (n {len(O)})")
    print()

# C7: the paper's CHECKED finisher labels (every snap, participation records and news), corrected labels only.
# explore_headlabels/out/h5_exit_labels.csv: only game_id, gsis_id and news_finished are read (no names).
h5 = pd.read_csv(mc.os.path.join(mc.ROOT, "explore_headlabels", "out", "h5_exit_labels.csv"),
                 usecols=["game_id", "gsis_id", "season", "news_finished"])
mc.assert_dev(h5)
fin = set(zip(h5.game_id[h5.news_finished == "Y"], h5.gsis_id[h5.news_finished == "Y"]))
print("===== C7: checked finisher labels (news_finished == Y in h5), each label set =====")
for s_ in mc.SETS:
    ks = S[s_]
    for lab, yy in (("all post-hit dropbacks", game_means(ALL)),
                    ("without the last dropback", game_means(R.from_end >= 1))):
        f = F.merge(yy.reset_index(), on=["game_id", "qb"], how="inner")
        grp = mc.groups_for(f, ks, low)
        isfin = np.array([(a, b) in fin for a, b in zip(f.game_id, f.qb)])
        st = f[grp == "STAY"]
        for nm, d in (("checked finishers", f[(grp == "DIAG") & isfin]),
                      ("checked leavers", f[(grp == "DIAG") & ~isfin])):
            w = mc.welch(d.y, st.y)
            print(f"   {mc.LBL[s_]:26s} {nm:18s} vs STAY, {lab:26s} {w['est']:+.3f} (SE {w['se']:.3f}; 95% CI "
                  f"{w['lo']:+.3f} to {w['hi']:+.3f}; p {w['p']:.4f}; n {w['n_a']} vs {w['n_b']})")
n_in = sum((a, b) in fin for a, b in zip(F.game_id, F.qb))
print(f"   checked finishers in h5 file: {len(fin)}; of them in the performance frame: {n_in}")
