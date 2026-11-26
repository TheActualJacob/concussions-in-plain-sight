"""SA1 - anatomy of every S4 removal (DEV 2009-2023 ONLY): where was the injury play relative to the dropback that
S4 credits with the removal?

For each of the 43 removal rows in the frozen S4 cells (CLOSE/DECIDED x violent/quiet, diagnosed games), the injury
play was located by hand from (a) the play-by-play between the credited dropback and the next team dropback (QB runs,
scrambles, no-plays, in-play injury notes) and (b) the news column `news_injury_play_described` of
audit/out/manual_audit_dev.csv (read, not copied: no names are written). Codes are hard-coded below by game_id.

Codes
  CRED_V    credited dropback is the identified injury play and is coded violent
  CRED_Q    credited dropback is the identified injury play (or carries the QB's in-play injury note) but is coded
            quiet (an unflagged hit, or no recorded hit)
  LATER_ND  injury on a later NON-dropback play (scramble / designed QB run / 2-pt run / no-play) before the next team
            dropback; S4 credits the removal to the preceding dropback
  EARLY_V   injury on an EARLIER violent dropback in the same band; QB stayed in >= 1 more dropback (delayed removal)
  EARLY_O   injury on an earlier play that is quiet or not a dropback (or in another band); delayed removal
  UNK       injury play not identifiable
Then recomputes S4 under counterfactual re-crediting to show which cells the mis-timed removals land in.
Usage: /usr/local/bin/python3 audit/scoreboard_adversarial/sa1_removal_anatomy.py
"""
import os, sys, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import sa_common as S

CODES = {
    # ---- CLOSE, quiet (21) ----
    "2009_15_OAK_DEN": ("CRED_Q", "unflagged hit + injury note on credited pass"),
    "2010_01_GB_PHI": ("EARLY_O", "scramble/fumble hit Q2 7:42 (CLOSE); sideline check, returned for last series of half"),
    "2010_14_GB_DET": ("EARLY_V", "hit on scramble then sack Q2 2:43 (CLOSE, violent); one more dropback, left at change of possession"),
    "2011_16_MIN_WAS": ("EARLY_V", "sack with injury note Q3 14:13 (CLOSE, violent); one more dropback (3rd down), then left"),
    "2012_10_DAL_PHI": ("CRED_Q", "injury note on credited pass; mechanism unclear in sources"),
    "2013_13_CHI_MIN": ("CRED_Q", "unflagged head hit on credited 3rd-down pass"),
    "2015_01_CLE_NYJ": ("LATER_ND", "scramble/dive at goal line after credited pass"),
    "2015_09_STL_MIN": ("LATER_ND", "scramble with UR flag on a later drive (Q4)"),
    "2015_10_HOU_CIN": ("EARLY_V", "snippet-sourced: sack Q3 13:49 (CLOSE, violent); played rest of drive + one more series"),
    "2015_12_PIT_SEA": ("EARLY_O", "snippet-sourced hits ~Q4 8:00-6:30 in MID band; self-reported later"),
    "2016_07_CLE_CIN": ("CRED_Q", "unflagged hit + injury note on credited pass"),
    "2017_11_TB_MIA": ("LATER_ND", "scramble on last snap of half after credited pass"),
    "2017_14_SF_HOU": ("EARLY_O", "unflagged hit Q2 9:18 (CLOSE, quiet); tent-cleared, returned one series"),
    "2019_08_WAS_MIN": ("EARLY_V", "strip-sack Q2 2:53 (CLOSE, violent); one more dropback, then FG and out"),
    "2021_05_NYG_DAL": ("LATER_ND", "designed QB run at goal line, injury note"),
    "2021_15_CIN_DEN": ("LATER_ND", "scramble on the next drive, injury note"),
    "2022_05_MIA_NYJ": ("CRED_Q", "unflagged hit on credited pass (grounding safety)"),
    "2022_14_BAL_PIT": ("EARLY_V", "sack Q1 11:04 (CLOSE, violent); returned one series. NB manual_audit news text for this game describes a different play"),
    "2022_15_ARI_DEN": ("LATER_ND", "designed QB run, injury note"),
    "2023_02_IND_HOU": ("EARLY_O", "rushing TD Q1, two drives earlier; self-reported"),
    "2023_09_MIN_ATL": ("LATER_ND", "scramble, injury note"),
    # ---- CLOSE, violent (5) ----
    "2010_15_CHI_MIN": ("CRED_V", "sack named in news"),
    "2018_03_TEN_JAX": ("CRED_V", "news names the NEXT play, a penalty-nullified sack; credited row is the sack one play earlier"),
    "2019_05_BAL_PIT": ("CRED_V", "roughing hit named in news, injury note"),
    "2022_04_MIA_CIN": ("CRED_V", "sack named in news, injury note"),
    "2022_04_NE_GB": ("CRED_V", "sack named in news"),
    # ---- DECIDED, quiet (10) ----
    "2009_05_MIN_STL": ("CRED_Q", "unflagged head hit on credited interception, injury note"),
    "2013_03_OAK_DEN": ("EARLY_O", "QB run tackled Q4 6:26 (DECIDED); sent back for two dropbacks"),
    "2016_04_CAR_ATL": ("LATER_ND", "2-point conversion run after credited TD pass"),
    "2016_15_LA_SEA": ("LATER_ND", "scramble (no-play) after credited pass, injury note"),
    "2017_08_MIA_BAL": ("LATER_ND", "scramble with UR flag, injury note"),
    "2020_07_DAL_WAS": ("LATER_ND", "scramble, flagged hit (ejection), injury note"),
    "2020_19_CLE_KC": ("LATER_ND", "designed QB run, injury note"),
    "2022_14_KC_DEN": ("LATER_ND", "scramble, injury note"),
    "2023_14_HOU_NYJ": ("CRED_Q", "unflagged hit on credited pass, injury note"),
    "2023_15_NYJ_MIA": ("CRED_Q", "injury note on credited pass; mechanism unclear"),
    # ---- DECIDED, violent (7) ----
    "2010_01_CAR_NYG": ("CRED_V", "strip-sack named in news; final 2:38 of Q4"),
    "2015_14_NE_HOU": ("CRED_V", "sack with injury note; news non-specific"),
    "2016_11_PIT_CLE": ("CRED_V", "UR hit named in news"),
    "2017_16_PIT_HOU": ("CRED_V", "sack on relief QB's only series"),
    "2018_03_NYJ_CLE": ("CRED_V", "sack named in news"),
    "2018_08_NE_BUF": ("CRED_V", "sack named in news; reported in-game as arm injury; final 2:00 of Q4"),
    "2023_08_ATL_TEN": ("UNK", "no play identified; cleared in-game but held out; listing was a game-day evaluation designation"),
}


def main():
    p, db = S.build()
    assert p.season.max() <= 2023 and db.season.max() <= 2023
    d = S.s4_frame(db)
    dd = d[d.diag == 1].copy()
    r = dd[dd.miss == 1].copy()
    assert len(r) == 43, len(r)
    assert set(r.game_id) == set(CODES), set(r.game_id) ^ set(CODES)
    r["code"] = r.game_id.map(lambda g: CODES[g][0])
    r["basis"] = r.game_id.map(lambda g: CODES[g][1])
    r["side"] = np.where(r.band == "CLOSE", "CLOSE", np.where(r.wp < 0.5, "TRAIL", "LEAD"))
    keep = ["game_id", "season", "week", "posteam", "play_id", "band", "side", "violent", "quiet_hit", "drive_end",
            "qtr", "game_seconds_remaining", "wp", "score_differential", "code", "basis"]
    r[keep].sort_values(["band", "violent", "game_id"]).to_csv(os.path.join(S.OUT, "sa1_removal_anatomy.csv"), index=False)

    L = []
    pr = L.append
    pr("SA1  Anatomy of the 43 S4 removals (diagnosed QB-games, DEV 2009-2023)")
    base = S.did(dd)
    pr(f"Reproduction: DiD {100*base['did']:+.1f} pp, cells (n, removals) {base['cells']}")
    pr("")
    pr("Where the injury play was, by S4 cell (counts of removals):")
    tab = pd.crosstab([r.band, r.violent], r.code)
    pr(tab.to_string())
    pr("")
    pr("DECIDED rows by side (TRAIL = wp < 0.15, LEAD = wp > 0.85):")
    pr(pd.crosstab([r.band, r.violent], r.side).to_string())
    pr("")

    # Counterfactuals (sensitivity, not estimates)
    def cf(lab, x):
        o = S.did(x); c = S.did_cl(x)
        pr(f"{lab}: DiD {100*o['did']:+.1f} pp (indep p {o['p']:.3f}; game-clustered p {c[2]:.3f}); cells {o['cells']}")

    pr("Counterfactual re-crediting (sensitivity analyses):")
    cf("  as frozen", dd)
    later = set(r[r.code == "LATER_ND"].index)
    x = dd.copy(); x.loc[list(later), "miss"] = 0
    cf("  CF1: removals caused by a later non-dropback play are not credited to the preceding dropback", x)
    # CF2: delayed removals credited to the earlier violent injury dropback (same band) instead of the later quiet one
    x = dd.copy()
    early = r[r.code == "EARLY_V"]
    moved = 0
    for _, e in early.iterrows():
        cand = dd[(dd.game_id == e.game_id) & (dd.passer_player_id == e.passer_player_id) & (dd.violent == 1)
                  & (dd.play_id < e.play_id) & (dd.band == e.band)]
        if len(cand):
            x.loc[cand.index[-1], "miss"] = 1; x.loc[e.name, "miss"] = 0; moved += 1
    cf(f"  CF2: {moved} delayed removals re-credited to the earlier violent injury dropback", x)
    x2 = x.copy(); x2.loc[list(later), "miss"] = 0
    cf("  CF1+CF2", x2)
    pr("")
    pr("Arithmetic: each extra quiet-cell removal moves the DiD by +1/916 = +0.11 pp (CLOSE) or -1/311 = -0.32 pp")
    pr("(DECIDED); each extra violent-cell removal moves it by -1/81 = -1.23 pp (CLOSE) or +1/31 = +3.23 pp (DECIDED).")
    n_c = int(((r.code == "LATER_ND") & (r.band == "CLOSE")).sum()); n_d = int(((r.code == "LATER_ND") & (r.band == "DECIDED")).sum())
    pr(f"Non-dropback injuries credited to quiet dropbacks: CLOSE {n_c}, DECIDED {n_d} -> net effect on DiD "
       f"{100*(n_c/916 - n_d/311):+.2f} pp (i.e. they bias the frozen DiD slightly DOWN, not up).")
    with open(os.path.join(S.OUT, "sa1_removal_anatomy.txt"), "w") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
