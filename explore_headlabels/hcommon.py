"""hcommon.py -- shared label-set construction for explore_headlabels (DEV 2009-2023 ONLY).

Reuses audit/scoreboard_audit/sb_common.py: its loaders read data_raw/nflverse/{pbp,injuries}_{2009..2023} and
assert season <= 2023. Nothing here reads tables/, prereg/ data, or any 2024-25 file. sb_common is imported as a
module (not *), so its HERE/ROOT/OUT names cannot redirect our outputs into audit/.

The label rule is fixed in explore_headlabels/RULE.md (written before any outcome was computed):
  (a)        paper labels: frozen 'oncussion' rule, strict W-1                      -> 80 dev QB-games
  (b)        (a) + 'Head'-listed QB-games news-classified CONCUSSION_THIS_GAME      (primary)
  (c)        (b) + 'Head'-listed QB-games classified UNCLEAR                        (sensitivity)
  (b+fixes)  (b) with the evaluation-only listing (2023_08_ATL_TEN) dropped and the bye-week W-2 attribution
  (c+fixes)  (c) with the same two fixes
Reference sets reproducing the audit: HEAD_ALL (= c6 'HEAD'), HEAD_ALL+fixes (= c6 'HEAD+EVAL+BYE').
keyset() is c6_combined.keyset() verbatim in logic (c6 cannot be imported: it runs and writes into audit/out).
"""
import os, sys
import numpy as np, pandas as pd

H_DIR = os.path.dirname(os.path.abspath(__file__))
H_ROOT = os.path.dirname(H_DIR)
OUTD = os.path.join(H_DIR, "out")
NEWS = os.path.join(H_DIR, "news", "news_head15.csv")
sys.path.insert(0, os.path.join(H_ROOT, "audit", "scoreboard_audit"))
import sb_common as sb  # noqa: E402

os.makedirs(OUTD, exist_ok=True)
assert OUTD.endswith(os.path.join("explore_headlabels", "out"))

HEAD_PAT = r"oncussion|^Head$|^Headaches?$"
EVAL_TXT = "gameday concussion protocol evaluation"
SETS = ["a", "b", "c", "b_fixes", "c_fixes", "head_all", "head_all_fixes"]
SET_LABEL = {"a": "(a) paper labels", "b": "(b) + confirmed (primary)", "c": "(c) + confirmed + UNCLEAR",
             "b_fixes": "(b+fixes) primary + eval drop + bye", "c_fixes": "(c+fixes)",
             "head_all": "ref: + all 'Head' (audit M1)", "head_all_fixes": "ref: + all 'Head' + eval + bye"}


def assert_dev(df, col="season"):
    return sb.assert_dev(df, col)


def load_news():
    n = pd.read_csv(NEWS, dtype=str)
    assert len(n) == 15 and n.game_id.is_unique
    assert set(n.label_class) <= {"CONCUSSION_THIS_GAME", "CONCUSSION_OTHER_TIMING", "NOT_CONCUSSION", "UNCLEAR"}
    return n


class Ctx:
    """Holds dev pbp (optional), injuries, dropbacks with removal/band, and the label key sets."""

    def __init__(self, extra_cols=(), with_removal=True):
        cols = list(dict.fromkeys(sb.PBP_COLS + list(extra_cols)))
        self.p = sb.load_pbp(cols)
        assert_dev(self.p)
        self.inj = sb.load_inj()
        assert_dev(self.inj)
        d = sb.dropbacks(self.p)
        if with_removal:
            d = sb.add_removal(d)
            d["band"] = sb.band(d["wp"])
        assert_dev(d)
        self.d = d
        self.qbg = set(zip(d.passer_player_id, d.season, d.week))
        self.teamweeks = (set(zip(self.p.home_team, self.p.season, self.p.week))
                          | set(zip(self.p.away_team, self.p.season, self.p.week)))
        self.qb_team = (d.drop_duplicates(["passer_player_id", "season", "week"])
                        .set_index(["passer_player_id", "season", "week"]).posteam)
        g = (d.groupby(["passer_player_id", "season", "week"])
             .agg(game_id=("game_id", "first"), posteam=("posteam", "first")).reset_index())
        self.key2game = {(a, int(s), int(w)): (gid, t) for a, s, w, gid, t in
                         zip(g.passer_player_id, g.season, g.week, g.game_id, g.posteam)}
        self.build_sets()

    # --- c6_combined.keyset(), same logic
    def keyset(self, head=False, evalfix=False, bye=False):
        inj = self.inj
        pat = HEAD_PAT if head else "oncussion"
        fields = sb.FIELDS_ALL if head else sb.FIELDS_PREREG
        m = sb.conc_mask(inj, fields, pat)
        if evalfix:
            m &= ~np.logical_or.reduce([inj[f].fillna("").str.lower().eq(EVAL_TXT).values for f in sb.FIELDS_ALL])
        ep = sb.episodes(inj, m)
        q = ep[ep.is_qb]
        ks = set(zip(q.gsis_id, q.season.astype(int), (q.start_week - 1).astype(int)))
        if bye:
            for r in q.itertuples():
                k1, k2 = (r.gsis_id, r.season, r.start_week - 1), (r.gsis_id, r.season, r.start_week - 2)
                if k1 not in self.qbg and k2 in self.qbg and \
                        (self.qb_team[k2], r.season, r.start_week - 1) not in self.teamweeks:
                    ks.add(k2)
        return {k for k in ks if k in self.qbg}  # keys with no QB-game never enter any analysis

    def build_sets(self):
        k0 = self.keyset()
        kh = self.keyset(head=True)
        kfix = self.keyset(evalfix=True, bye=True)
        khfix = self.keyset(head=True, evalfix=True, bye=True)
        head_add = kh - k0
        assert len(head_add) == 15 and len(k0 - kh) == 0, (len(head_add), len(k0 - kh))
        news = load_news()
        cls = {}
        for k in head_add:
            gid, team = self.key2game[k]
            row = news[news.game_id == gid]
            assert len(row) == 1 and row.gsis_id.iloc[0] == k[0] and row.team.iloc[0] == team, (k, gid, team)
            cls[k] = row.label_class.iloc[0]
        self.head_add, self.head_class = head_add, cls
        A_b = {k for k, c in cls.items() if c == "CONCUSSION_THIS_GAME"}
        A_c = A_b | {k for k, c in cls.items() if c == "UNCLEAR"}
        self.A_b, self.A_c = A_b, A_c
        self.fix_added = kfix - k0
        self.fix_dropped = k0 - kfix
        self.sets = {"a": k0, "b": k0 | A_b, "c": k0 | A_c, "b_fixes": kfix | A_b, "c_fixes": kfix | A_c,
                     "head_all": kh, "head_all_fixes": khfix}
        # consistency: applying the fixes to the full-Head set and then removing the non-confirmed Head games
        # gives the same set as (b+fixes)
        assert khfix - (head_add - A_b) == self.sets["b_fixes"]
        assert khfix - (head_add - A_c) == self.sets["c_fixes"]

    def game_of(self, k):
        return self.key2game[k]
