"""SA2 - adversarial specification and identification checks of S4 (DEV 2009-2023 ONLY). Exploratory, post hoc.

Checks (all on the frozen S4 dropback universe rebuilt in sa_common, which reproduces 916/81/311/31 and 21/5/10/7):
  A. DECIDED split into TRAIL (wp < .15) and LEAD (wp > .85); same split for undiagnosed QB-games (population).
  B. Removal-window geometry: team plays and game seconds spanned by "absent from the next 2 team dropbacks", by cell
     (does a run-heavy or kneel-heavy state lengthen the window?).
  C. Drive-level removal: (i) per dropback, outcome = this is the QB's last drive with a dropback; (ii) one row per
     QB-drive (band at the drive's first dropback; violent = any violent dropback in the drive). Rows need a later
     team drive with a dropback. Population Q1-3 check on the same outcome.
  D. Final-drive / end-of-game substitutions: restrict to rows with a later team drive; drop the last 5 minutes of
     regulation and OT; population garbage-time pattern in the last 5 minutes.
  E. Scale: log-odds and log-risk-ratio interaction (independent and game-cluster bootstrap); Fisher exact on the
     violent cells alone.
  F. Cumulative exposure: adjust the DiD for the number of prior violent hits in the QB-game.
  G. Combined removal of the non-protocol / end-of-game cases.
Usage: /usr/local/bin/python3 audit/scoreboard_adversarial/sa2_specs.py
"""
import os, sys, math, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import sa_common as S

L = []
pr = L.append
rows = []


def rep(lab, x, out="miss", viol="violent"):
    o = S.did(x, viol=viol, out=out)
    try:
        c = S.did_cl(x, viol=viol, out=out)
    except Exception:
        c = (np.nan, np.nan, np.nan, np.nan)
    pr(f"{lab}: DiD {100*o['did']:+.1f} pp | indep p {o['p']:.3f} | game-clustered p {c[2]:.3f} | cells(n,removals) {o['cells']}")
    rows.append(dict(check=lab, did_pp=100 * o["did"], p_indep=o["p"], p_cluster_game=c[2],
                     cells=str(o["cells"])))
    return o


def main():
    p, db = S.build()
    assert p.season.max() <= 2023 and db.season.max() <= 2023
    db = db.sort_values(["game_id", "play_id"]).copy()
    g = db.groupby(["game_id", "passer_player_id"])
    db["prior_viol"] = g.violent.cumsum() - db.violent
    lastdrv = db.groupby(["game_id", "passer_player_id"]).fixed_drive.max().rename("qb_last_drive")
    teamlast = db.groupby(["game_id", "posteam"]).fixed_drive.max().rename("team_last_db_drive")
    db = db.join(lastdrv, on=["game_id", "passer_player_id"]).join(teamlast, on=["game_id", "posteam"])
    db["miss_drv"] = (db.fixed_drive == db.qb_last_drive).astype(int)
    db["later_drive"] = (db.team_last_db_drive > db.fixed_drive).astype(int)
    db["side"] = np.where((db.wp - 0.5).abs() <= 0.2, "CLOSE", np.where(db.wp < 0.5, "TRAIL", "LEAD"))
    d = S.s4_frame(db)
    dd = d[d.diag == 1].copy()
    un = d[d.diag == 0].copy()

    pr("SA2  Adversarial specification checks of S4 (DEV 2009-2023; diagnosed QB-games unless stated)")
    rep("S4 reproduction", dd)

    pr("\nA. Which 'decided'? TRAIL (wp<.15) vs LEAD (wp>.85)")
    pr(dd[dd.band == "DECIDED"].groupby(["side", "violent"]).miss.agg(["size", "sum", "mean"]).to_string())
    rep("A1 diagnosed, CLOSE vs TRAIL only", dd[dd.side != "LEAD"])
    rep("A2 diagnosed, CLOSE vs LEAD only", dd[dd.side != "TRAIL"])
    rep("A3 undiagnosed QB-games, all quarters, CLOSE vs TRAIL", un[un.side != "LEAD"])
    rep("A4 undiagnosed QB-games, all quarters, CLOSE vs LEAD", un[un.side != "TRAIL"])
    rep("A5 undiagnosed QB-games, Q1-3, CLOSE vs TRAIL", un[(un.side != "LEAD") & (un.qtr <= 3)])
    rep("A6 all QB-games, all quarters (paper reports +0.45 pp)", d)

    pr("\nB. Window geometry of 'absent from the next 2 team dropbacks' (diagnosed rows)")
    pl = p[p.play_type.isin(["pass", "run", "qb_kneel", "qb_spike", "no_play"]) & p.posteam.notna()][
        ["game_id", "posteam", "play_id", "game_seconds_remaining", "play_type", "qb_kneel"]]
    pl = pl.sort_values(["game_id", "play_id"])
    out = []
    for gid, grp in dd.groupby("game_id"):
        P = pl[pl.game_id == gid]
        for _, rr in grp.iterrows():
            w = P[(P.posteam == rr.posteam) & (P.play_id > rr.play_id) & (P.play_id <= rr.next2_pid)]
            gsr2 = w.game_seconds_remaining.min() if len(w) else np.nan
            out.append(dict(idx=rr.name, n_team_plays=len(w), n_runs=int((w.play_type == "run").sum()),
                            n_kneel=int((w.qb_kneel == 1).sum()), secs=rr.game_seconds_remaining - gsr2))
    W = pd.DataFrame(out).set_index("idx")
    dd = dd.join(W)
    pr(dd.groupby(["band", "violent"])[["n_team_plays", "n_runs", "n_kneel", "secs", "drive_end"]].mean().round(2).to_string())
    pr(dd.groupby(["side", "violent"])[["n_team_plays", "n_runs", "secs"]].mean().round(2).to_string())

    pr("\nC. Drive-level removal outcomes (rows with a later team drive)")
    x = dd[dd.later_drive == 1]
    rep("C0 frozen outcome on the same rows (drops final-drive rows)", x)
    rep("C1 per dropback: QB never drops back on a later drive", x, out="miss_drv")
    pr(x.groupby(["band", "violent"]).miss_drv.agg(["size", "sum", "mean"]).to_string())
    u = x.groupby(["game_id", "passer_player_id", "fixed_drive"]).agg(
        violent=("violent", "max"), miss=("miss_drv", "max"), wp=("wp", "first")).reset_index()
    lv = (u.wp - 0.5).abs()
    u["band"] = np.where(lv <= 0.2, "CLOSE", np.where(lv > 0.35, "DECIDED", "MID"))
    u = u[u.band != "MID"]
    rep("C2 one row per QB-drive: drive is QB's last; violent = any violent dropback in drive", u)
    pr(u.groupby(["band", "violent"]).miss.agg(["size", "sum", "mean"]).to_string())
    a = d[(d.later_drive == 1) & (d.qtr <= 3)]
    rep("C3 all QB-games Q1-3, per-dropback drive-level outcome (null check)", a, out="miss_drv")

    pr("\nD. End-of-game substitutions")
    late = (dd.qtr >= 5) | ((dd.qtr == 4) & (dd.game_seconds_remaining < 300))
    rep("D1 drop last 5 min of regulation + OT", dd[~late])
    pr("   violent DECIDED removals in the last 5 min: " + ", ".join(dd[late & (dd.violent == 1) & (dd.miss == 1) & (dd.band == "DECIDED")].game_id))
    ul = un[((un.qtr == 4) & (un.game_seconds_remaining < 300)) & (un.side == "TRAIL")]
    pr("   undiagnosed, last 5 min, TRAIL: removal after violent "
       f"{ul[ul.violent==1].miss.mean():.3f} (n {int((ul.violent==1).sum())}) vs quiet {ul[ul.violent==0].miss.mean():.3f} (n {int((ul.violent==0).sum())})")
    uc = un[((un.qtr == 4) & (un.game_seconds_remaining < 300)) & (un.side == "CLOSE")]
    pr("   undiagnosed, last 5 min, CLOSE: removal after violent "
       f"{uc[uc.violent==1].miss.mean():.3f} (n {int((uc.violent==1).sum())}) vs quiet {uc[uc.violent==0].miss.mean():.3f} (n {int((uc.violent==0).sum())})")

    pr("\nE. Scale of the interaction (independent-play cells) and violent-cell-only exact test")
    c = dd.groupby(["band", "violent"]).miss.agg(["sum", "size"])
    k = {i: (int(c.loc[i, "sum"]), int(c.loc[i, "size"])) for i in c.index}
    lor = sum(s * (math.log(k[i][0] / (k[i][1] - k[i][0]))) for i, s in
              [(("DECIDED", 1), 1), (("DECIDED", 0), -1), (("CLOSE", 1), -1), (("CLOSE", 0), 1)])
    se_lor = math.sqrt(sum(1 / k[i][0] + 1 / (k[i][1] - k[i][0]) for i in k))
    lrr = sum(s * math.log(k[i][0] / k[i][1]) for i, s in
              [(("DECIDED", 1), 1), (("DECIDED", 0), -1), (("CLOSE", 1), -1), (("CLOSE", 0), 1)])
    se_lrr = math.sqrt(sum(1 / k[i][0] - 1 / k[i][1] for i in k))
    pr(f"   ratio of odds ratios {math.exp(lor):.2f} (log {lor:.2f}, se {se_lor:.2f}, p {S.pval(lor/se_lor):.3f})")
    pr(f"   ratio of risk ratios {math.exp(lrr):.2f} (log {lrr:.2f}, se {se_lrr:.2f}, p {S.pval(lrr/se_lrr):.3f})")
    rng = np.random.default_rng(20261104)
    games = dd.game_id.unique()
    gidx = {gg: dd.index[dd.game_id == gg] for gg in games}
    bs_rrr, bs_did = [], []
    for _ in range(2000):
        pick = rng.choice(games, len(games), replace=True)
        b = dd.loc[np.concatenate([gidx[gg] for gg in pick])]
        cc = b.groupby(["band", "violent"]).miss.agg(["sum", "size"])
        if len(cc) < 4 or (cc["sum"] == 0).any():
            continue
        r_ = {i: cc.loc[i, "sum"] / cc.loc[i, "size"] for i in cc.index}
        bs_rrr.append(math.log(r_[("DECIDED", 1)] / r_[("DECIDED", 0)]) - math.log(r_[("CLOSE", 1)] / r_[("CLOSE", 0)]))
        bs_did.append((r_[("DECIDED", 1)] - r_[("DECIDED", 0)]) - (r_[("CLOSE", 1)] - r_[("CLOSE", 0)]))
    bs_rrr = np.array(bs_rrr); bs_did = np.array(bs_did)
    pr(f"   game-cluster pairs bootstrap ({len(bs_rrr)} valid of 2000 draws with every cell > 0):")
    pr(f"     log RRR 95% CI [{np.percentile(bs_rrr,2.5):.2f}, {np.percentile(bs_rrr,97.5):.2f}], share <= 0: {np.mean(bs_rrr<=0):.3f}")
    pr(f"     DiD    95% CI [{100*np.percentile(bs_did,2.5):+.1f}, {100*np.percentile(bs_did,97.5):+.1f}] pp, share <= 0: {np.mean(bs_did<=0):.3f}")
    from math import comb
    a1, n1, a2, n2 = k[("DECIDED", 1)][0], k[("DECIDED", 1)][1], k[("CLOSE", 1)][0], k[("CLOSE", 1)][1]
    K = a1 + a2; N = n1 + n2
    def hp(x): return comb(n1, x) * comb(n2, K - x) / comb(N, K)
    p_obs = hp(a1)
    p_two = sum(hp(x) for x in range(max(0, K - n2), min(K, n1) + 1) if hp(x) <= p_obs + 1e-12)
    p_one = sum(hp(x) for x in range(a1, min(K, n1) + 1))
    pr(f"   violent cells only, Fisher exact {a1}/{n1} vs {a2}/{n2}: one-sided p {p_one:.3f}, two-sided p {p_two:.3f}")
    # same for undiagnosed-game population trailing to show it is not purely a diag phenomenon
    pr("\nF. Cumulative exposure (number of prior violent hits in the QB-game)")
    pr(dd[dd.violent == 1].assign(pv=dd.prior_viol.clip(upper=3)).groupby(["pv", "band"]).miss.agg(["size", "sum"]).unstack().to_string())
    v = dd.violent.values.astype(float); de = (dd.band == "DECIDED").values.astype(float); pv = dd.prior_viol.values.astype(float)
    X = np.column_stack([np.ones(len(dd)), v, de, v * de, pv, v * pv])
    b, se, G = S.cluster_ols(dd.miss.values, X, dd.game_id.values)
    pr(f"   LPM with prior_viol and violent x prior_viol: violent x decided {100*b[3]:+.1f} pp, game-clustered p {S.pval(b[3]/se[3]):.3f}")
    rows.append(dict(check="F prior-hit adjusted LPM", did_pp=100 * b[3], p_indep=np.nan, p_cluster_game=S.pval(b[3] / se[3]), cells=""))

    pr("\nG. Removing cases that are not protocol removals of a concussion, or are end-of-game substitutions")
    drop_np = {"2023_08_ATL_TEN", "2018_08_NE_BUF"}
    rep("G1 drop ATL 2023 (cleared, held out) + BUF 2018 (arm injury, final 2:00)", dd[~dd.game_id.isin(drop_np)])
    rep("G2 G1 + drop final-drive rows (no later team drive)", dd[(~dd.game_id.isin(drop_np)) & (dd.later_drive == 1)])
    rep("G3 drop last 5 min + ATL 2023", dd[(~late) & (dd.game_id != "2023_08_ATL_TEN")])

    pd.DataFrame(rows).to_csv(os.path.join(S.OUT, "sa2_specs.csv"), index=False)
    with open(os.path.join(S.OUT, "sa2_specs.txt"), "w") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
