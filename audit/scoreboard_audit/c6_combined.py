#!/usr/bin/env python3
"""C6: S4 under the label corrections found in C2/C5, alone and combined, plus scale sensitivity (DEV 2009-2023).
Label corrections:
  HEAD  - also treat injury-report listings of exactly 'Head' / 'Headache(s)' as concussion listings (2009-2012 era
          reporting; see c2 for the 15 QB-games this adds)
  EVAL  - drop the episode whose first listing is "gameday concussion protocol evaluation" (an evaluation, not a
          diagnosis; the 2023_08_ATL_TEN game discussed in paper Sec. 4)
  BYE   - attribute to the W-2 game when the team had no W-1 game (= audit/a8)
Scale: the pre-registered DiD is additive; log-odds and log-risk interaction z-tests are reported alongside.
Usage: SB_CACHE=<scratch parquet> /usr/local/bin/python3 audit/scoreboard_audit/c6_combined.py > out/c6_combined.txt"""
import os, sys, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sb_common import *

p = pbp_cached()
inj = load_inj()
d = add_removal(dropbacks(p))
d["band"] = band(d["wp"])
qbg = set(zip(d.passer_player_id, d.season, d.week))
teamweeks = set(zip(p.home_team, p.season, p.week)) | set(zip(p.away_team, p.season, p.week))
qb_team = d.drop_duplicates(["passer_player_id", "season", "week"]).set_index(["passer_player_id", "season", "week"]).posteam
EVAL_TXT = "gameday concussion protocol evaluation"


def keyset(head=False, evalfix=False, bye=False):
    pat = r"oncussion|^Head$|^Headaches?$" if head else "oncussion"
    fields = FIELDS_ALL if head else FIELDS_PREREG
    m = conc_mask(inj, fields, pat)
    if evalfix:
        m &= ~np.logical_or.reduce([inj[f].fillna("").str.lower().eq(EVAL_TXT).values for f in FIELDS_ALL])
    ep = episodes(inj, m)
    q = ep[ep.is_qb]
    ks = set(zip(q.gsis_id, q.season, q.start_week - 1))
    if bye:
        for r in q.itertuples():
            k1, k2 = (r.gsis_id, r.season, r.start_week - 1), (r.gsis_id, r.season, r.start_week - 2)
            if k1 not in qbg and k2 in qbg and (qb_team[k2], r.season, r.start_week - 1) not in teamweeks:
                ks.add(k2)
    return ks


def scale_tests(r):
    n = np.array([r["n"][c] for c in ("DECIDED-V", "DECIDED-Q", "CLOSE-V", "CLOSE-Q")], float)
    k = np.array([r["k"][c] for c in ("DECIDED-V", "DECIDED-Q", "CLOSE-V", "CLOSE-Q")], float)
    w = np.array([1, -1, -1, 1.0])
    lo = np.log(k / (n - k)); se_lo = math.sqrt(np.sum(1 / k + 1 / (n - k)))
    lr = np.log(k / n); se_lr = math.sqrt(np.sum(1 / k - 1 / n))
    return (float(w @ lo), pz(float(w @ lo) / se_lo)), (float(w @ lr), pz(float(w @ lr) / se_lr))


rows = []
print("=== C6: S4 under label corrections (DEV) ===")
for lab, kw in [("prereg", {}), ("HEAD", dict(head=True)), ("EVAL", dict(evalfix=True)), ("BYE", dict(bye=True)),
                ("HEAD+EVAL", dict(head=True, evalfix=True)), ("HEAD+EVAL+BYE", dict(head=True, evalfix=True, bye=True))]:
    ks = keyset(**kw)
    x = d[[k in ks for k in zip(d.passer_player_id, d.season, d.week)]]
    r = did(x, cluster="game_id")
    rq = did(x, cluster="passer_player_id")
    (lo, plo), (lr, plr) = scale_tests(r)
    nq = x[["game_id", "passer_player_id"]].drop_duplicates().shape[0]
    print(f"[{lab}] QB-games {nq}: {fmt(r)} | QB-cl p {rq['p_cl']:.3f}")
    print(f"      ratio-of-odds-ratios {math.exp(lo):.2f} (p {plo:.3f}); ratio-of-risk-ratios {math.exp(lr):.2f} (p {plr:.3f})")
    rows.append(dict(spec=lab, qb_games=nq, did=r["did"], p_indep=r["p_indep"], p_game=r["p_cl"], p_qb=rq["p_cl"],
                     ror=math.exp(lo), p_ror=plo, rrr=math.exp(lr), p_rrr=plr,
                     **{f"n_{c}": r["n"][c] for c in r["n"]}, **{f"k_{c}": r["k"][c] for c in r["k"]}))
pd.DataFrame(rows).to_csv(os.path.join(OUT, "c6_combined_s4.csv"), index=False)
print("saved out/c6_combined_s4.csv")
