#!/usr/bin/env python3
"""ip2_beforeafter.py: EXPLORATORY before/after case studies (PRESPEC.md §4, commit 93c2fa5).

Frame: explore_allplays/out/frames/nfl_perf.parquet (read-only; frozen dropbacks incl. sacks + scrambles +
designed QB runs, 2009-2023). Split at the injury play by play_id; the injury play is excluded from both sides.
Writes out/beforeafter.csv, out/comparators.csv, out/ip2_beforeafter.txt."""
import os, sys
import numpy as np, pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "explore_injuryplay"))
from ip1_evidence import E

OUT = os.path.join(ROOT, "explore_injuryplay", "out")
FR = os.path.join(ROOT, "explore_allplays", "out", "frames")
SEASONS = list(range(2009, 2024))
MIN_SIDE = 3
LOG = []
def say(s=""):
    print(s); LOG.append(s)

perf = pd.read_parquet(os.path.join(FR, "nfl_perf.parquet"))
g = pd.read_parquet(os.path.join(FR, "nfl_g.parquet"))
perf = perf[perf.season.isin(SEASONS)].copy(); g = g[g.season.isin(SEASONS)].copy()
assert perf.season.max() <= 2023 and g.season.max() <= 2023

raw = pd.concat([pd.read_parquet(os.path.join(ROOT, "data_raw", "nflverse", f"pbp_{y}.parquet"),
                                 columns=["game_id", "season", "play_id", "complete_pass", "pass_attempt",
                                          "game_seconds_remaining", "qtr", "time", "desc", "posteam"])
                 for y in SEASONS], ignore_index=True)
raw = raw[raw.season.isin(SEASONS)]
assert raw.season.max() <= 2023
perf = perf.merge(raw[["game_id", "play_id", "complete_pass", "pass_attempt", "game_seconds_remaining"]],
                  on=["game_id", "play_id"], how="left")
perf = perf.sort_values(["game_id", "passer_player_id", "play_id"]).reset_index(drop=True)


def metrics(x):
    passes = x[x.kind == "pass"]
    att = passes[passes.pass_attempt == 1]
    db = x[x.kind.isin(["pass", "sack", "scramble"])]
    return dict(n=len(x), epa=x.qb_epa.mean() if len(x) else np.nan,
                cmp=att.complete_pass.mean() if len(att) else np.nan, att=len(att),
                sack_rate=(db.kind == "sack").mean() if len(db) else np.nan)


def split(plays, pid):
    pre, post = plays[plays.play_id < pid], plays[plays.play_id > pid]
    a, b = metrics(pre), metrics(post)
    return a, b


def qb_for(gid):
    d = g[(g.game_id == gid) & (g.diag == 1)]
    assert len(d) == 1, (gid, len(d))
    return d.passer_player_id.iloc[0]


rows = []
for e in E:
    gid = e["game_id"]
    qb = qb_for(gid)
    plays = perf[(perf.game_id == gid) & (perf.passer_player_id == qb)].sort_values("play_id")
    viol = plays[plays.violent_frozen == 1]
    anchor = viol.play_id.iloc[0] if len(viol) else np.nan
    base = dict(season=e["season"], week=e["week"], game_id=gid, qb=e["qb"], tier=e["tier"], certainty=e["certainty"],
                n_qb_plays=len(plays), anchor_play_id=anchor)
    # comparator (a): same QB-game at the frozen anchor
    if len(viol):
        a0, b0 = split(plays, anchor)
        base.update(anchor_qtr=int(viol.qtr.iloc[0]), anchor_time=viol.time.iloc[0], anchor_kind=viol.kind.iloc[0],
                    anchor_pre_n=a0["n"], anchor_post_n=b0["n"], anchor_delta=b0["epa"] - a0["epa"])
    cands = e["candidate_play_ids"]
    if not cands:
        rows.append(base); continue
    pid = cands[0]                      # A: the play; B: earliest candidate (sensitivity)
    rr = raw[(raw.game_id == gid) & (raw.play_id == pid)].iloc[0]
    inframe = plays[plays.play_id == pid]
    kind = inframe.kind.iloc[0] if len(inframe) else "no-play (not in frame)"
    vf = int(inframe.violent_frozen.iloc[0]) if len(inframe) else 0
    a, b = split(plays, pid)
    pos = ("no anchor" if np.isnan(anchor) else "same" if pid == anchor else "before anchor" if pid < anchor else "after anchor")
    base.update(inj_play_id=pid, inj_qtr=int(rr.qtr), inj_time=rr.time, inj_gsr=rr.game_seconds_remaining,
                inj_kind=kind, inj_violent_frozen=vf, inj_vs_anchor=pos,
                pre_n=a["n"], post_n=b["n"], pre_epa=a["epa"], post_epa=b["epa"], delta=b["epa"] - a["epa"],
                pre_cmp=a["cmp"], post_cmp=b["cmp"], pre_att=a["att"], post_att=b["att"],
                pre_sack=a["sack_rate"], post_sack=b["sack_rate"],
                eligible=(a["n"] >= MIN_SIDE and b["n"] >= MIN_SIDE))
    if not base["eligible"] and (a["n"] < 1 or b["n"] < 1):
        base["delta"] = np.nan
    rows.append(base)
R = pd.DataFrame(rows)
R.to_csv(os.path.join(OUT, "beforeafter.csv"), index=False)

# ---------- comparator (b): STAY QB-games at the frozen anchor ----------
stay_keys = set(zip(g[g.diag == 0].game_id, g[g.diag == 0].passer_player_id))
diag_keys = set(zip(g[g.diag == 1].game_id, g[g.diag == 1].passer_player_id))
p = perf.copy()
p["key_stay"] = [k in stay_keys for k in zip(p.game_id, p.passer_player_id)]
first = p[p.violent_frozen == 1].groupby(["game_id", "passer_player_id"]).play_id.min().rename("anc")
p = p.merge(first, left_on=["game_id", "passer_player_id"], right_index=True, how="left")
def anchor_deltas(df):
    df = df[df.anc.notna()]
    pre = df[df.play_id < df.anc].groupby(["game_id", "passer_player_id"]).qb_epa.agg(["mean", "size"])
    post = df[df.play_id > df.anc].groupby(["game_id", "passer_player_id"]).qb_epa.agg(["mean", "size"])
    j = pre.join(post, lsuffix="_pre", rsuffix="_post", how="inner")
    j = j[(j.size_pre >= MIN_SIDE) & (j.size_post >= MIN_SIDE)]
    return j["mean_post"] - j["mean_pre"]
stay_d = anchor_deltas(p[p.key_stay])
diag_d = anchor_deltas(p[[k in diag_keys for k in zip(p.game_id, p.passer_player_id)]])

# ---------- comparator (c): STAY QB-games split at the same game time ----------
ps = p[p.key_stay & p.game_seconds_remaining.notna()]
def time_matched(gsr):
    pre = ps[ps.game_seconds_remaining > gsr].groupby(["game_id", "passer_player_id"]).qb_epa.agg(["mean", "size"])
    post = ps[ps.game_seconds_remaining < gsr].groupby(["game_id", "passer_player_id"]).qb_epa.agg(["mean", "size"])
    j = pre.join(post, lsuffix="_pre", rsuffix="_post", how="inner")
    j = j[(j.size_pre >= MIN_SIDE) & (j.size_post >= MIN_SIDE)]
    d = j["mean_post"] - j["mean_pre"]
    return d.mean(), d.median(), len(d)

R["tm_stay_mean"] = np.nan; R["tm_stay_n"] = np.nan
for i, r in R.iterrows():
    if r.get("eligible") is True:
        m, md, n = time_matched(r.inj_gsr)
        R.loc[i, "tm_stay_mean"] = m; R.loc[i, "tm_stay_n"] = n
R.to_csv(os.path.join(OUT, "beforeafter.csv"), index=False)

# ---------- report ----------
pd.set_option("display.width", 250)
say("=== ip2 before/after (EXPLORATORY; PRESPEC 93c2fa5) ===")
say(f"frame rows {len(perf):,}, seasons {perf.season.min()}-{perf.season.max()}; min plays per side {MIN_SIDE}")
say("\n-- per game (tier A play / tier B earliest candidate) --")
cols = ["season", "week", "qb", "tier", "certainty", "inj_play_id", "inj_qtr", "inj_time", "inj_kind", "inj_vs_anchor",
        "pre_n", "post_n", "pre_epa", "post_epa", "delta", "pre_cmp", "post_cmp", "pre_sack", "post_sack", "eligible",
        "anchor_play_id", "anchor_qtr", "anchor_time", "anchor_kind", "anchor_pre_n", "anchor_post_n", "anchor_delta",
        "tm_stay_mean", "tm_stay_n"]
say(R[cols].round(3).to_string(index=False))

def summ(mask, label):
    x = R[mask & (R.eligible == True)]
    say(f"\n{label}: eligible n={len(x)}")
    if not len(x): return
    say(f"  mean delta (injury play) = {x.delta.mean():+.3f}; median {x.delta.median():+.3f}"
        + (f"; declined {int((x.delta < 0).sum())}/{len(x)}" if label == "TIER A" and len(x) >= 8 else "; (no sign count: PRESPEC §4.7 needs >=8 eligible tier-A games)"))
    say(f"  pooled pre/post: EPA/play {x.pre_epa.mean():+.3f} -> {x.post_epa.mean():+.3f} (unweighted game means); "
        f"cmp% {x.pre_cmp.mean():.3f} -> {x.post_cmp.mean():.3f}; sack rate {x.pre_sack.mean():.3f} -> {x.post_sack.mean():.3f}; "
        f"plays per side (median) {x.pre_n.median():.0f} / {x.post_n.median():.0f}")
    xa = x[x.anchor_delta.notna() & (x.anchor_pre_n >= MIN_SIDE) & (x.anchor_post_n >= MIN_SIDE)]
    say(f"  (a) same games at frozen anchor (eligible {len(xa)}): mean delta {xa.anchor_delta.mean():+.3f}; "
        f"injury-play delta for those same games {xa.delta.mean():+.3f}")
    say(f"  (c) time-matched STAY mean delta, averaged over these games: {x.tm_stay_mean.mean():+.3f} "
        f"(STAY QB-games per split: {int(x.tm_stay_n.min())}-{int(x.tm_stay_n.max())})")
    say(f"  injury-play delta minus time-matched STAY: {(x.delta - x.tm_stay_mean).mean():+.3f}")

summ(R.tier == "A", "TIER A")
summ((R.tier == "A") & (R.certainty == "firm"), "TIER A, firm only")
summ(R.tier.isin(["A", "B"]), "TIER A+B (B at earliest candidate)")
say(f"\n(b) STAY context, frozen anchor, all-plays frame: n={len(stay_d):,}, mean {stay_d.mean():+.3f}, median {stay_d.median():+.3f}")
say(f"    DIAG (all diagnosed) same definition: n={len(diag_d)}, mean {diag_d.mean():+.3f}  [DIAG-STAY {diag_d.mean()-stay_d.mean():+.3f}]")
fin = R[R.anchor_delta.notna() & (R.anchor_pre_n >= MIN_SIDE) & (R.anchor_post_n >= MIN_SIDE)]
say(f"    17 finishers at the frozen anchor: eligible {len(fin)}, mean {fin.anchor_delta.mean():+.3f}")

say("\n-- descriptives on identified injury plays (tier A, all 9 regardless of post plays) --")
A = R[R.tier == "A"]
say(f"  injury play == frozen anchor: {int((A.inj_vs_anchor=='same').sum())}/{len(A)}")
say(f"  position vs anchor: {A.inj_vs_anchor.value_counts().to_dict()}")
say(f"  kind: {A.inj_kind.value_counts().to_dict()}")
say(f"  run/scramble/sneak: {int(A.inj_kind.isin(['run','scramble']).sum())}/{len(A)}")
say(f"  carries no frozen-violent flag in the frame: {int((A.inj_violent_frozen==0).sum())}/{len(A)}")
say(f"  injury play in Q4/OT: {int((A.inj_qtr>=4).sum())}/{len(A)}; post plays < {MIN_SIDE}: {int((A.post_n<MIN_SIDE).sum())}/{len(A)}")
AB = R[R.tier.isin(["A", "B"])]
say(f"  A+B earliest candidate == anchor: {int((AB.inj_vs_anchor=='same').sum())}/{len(AB)}")

pd.DataFrame([dict(context="STAY frozen anchor", n=len(stay_d), mean=stay_d.mean(), median=stay_d.median()),
              dict(context="DIAG frozen anchor", n=len(diag_d), mean=diag_d.mean(), median=diag_d.median())]
             ).to_csv(os.path.join(OUT, "comparators.csv"), index=False)
open(os.path.join(OUT, "ip2_beforeafter.txt"), "w").write("\n".join(LOG) + "\n")
