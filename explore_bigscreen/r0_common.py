"""r0_common.py -- label sets for the S3 robustness checks (RULE_S3_ROBUSTNESS.md). DEV 2009-2023 ONLY.

Builds on explore_headlabels/hcommon.Ctx (raw dev pbp + injuries, asserts season <= 2023) and reproduces the
explore_bigscreen/b1_recompute.py set construction for (a), (b+fixes), (d), (e). Adds the repeat-concussion split
keys (RULE_S3_ROBUSTNESS.md, "Split rule") and the sets (m) = (b+fixes) + split and (d+split) = (d) + split.
Nothing here reads tables/, prereg/ data, or any 2024-25 file. No player names are written anywhere.
"""
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "explore_headlabels"))
import hcommon as hc  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sb = hc.sb
OUT = os.path.join(HERE, "out")
assert OUT.endswith(os.path.join("explore_bigscreen", "out"))


def split_keys(C, pattern, fields, evalfix=True):
    """Repeat-concussion split (RULE_S3_ROBUSTNESS.md): within an episode built by the 2-week gap rule, a pair of
    consecutive listing weeks w, w' with w' - w == 2 is split at w' iff the QB had a dropback in week w'-1 (which
    implies his team played that week; byes are excluded) -- the new episode is attributed to that week w'-1 game.
    Returns {key: info} for keys (gsis, season, w'-1) whose new-episode first row says QB. Identity fields only."""
    inj = C.inj
    m = sb.conc_mask(inj, fields, pattern)
    if evalfix:
        m &= ~np.logical_or.reduce([inj[f].fillna("").str.lower().eq(hc.EVAL_TXT).values for f in sb.FIELDS_ALL])
    c = inj.loc[m, ["gsis_id", "season", "week", "position", "team"]].copy()
    c = c[c.gsis_id.notna()]
    c["_row"] = np.arange(len(c))
    out = {}
    for (pid, s), x in c.groupby(["gsis_id", "season"], sort=False):
        x = x.sort_values(["week", "_row"], kind="stable")
        wks = sorted(set(x.week.astype(int)))
        for w0, w1 in zip(wks[:-1], wks[1:]):
            if w1 - w0 != 2:          # gap 1 never split; gap > 2 is already a new episode
                continue
            k = (pid, int(s), w1 - 1)
            if k not in C.qbg:        # QB had no dropback in week w'-1 (bye, inactive, or did not play)
                continue
            pos = x[x.week == w1].position.iloc[0]
            if pos != "QB":
                continue
            out[k] = dict(prev_listing_week=w0, new_listing_week=w1)
    return out


def build(extra_cols=("qb_epa",), with_removal=True):
    C = hc.Ctx(extra_cols=list(extra_cols), with_removal=with_removal)
    d = C.d
    hc.assert_dev(d)
    game_key = {(g, q): (q, int(s), int(w)) for g, q, s, w in zip(d.game_id, d.passer_player_id, d.season, d.week)}
    listed = set(zip(C.inj.gsis_id, C.inj.season.astype(int), C.inj.week.astype(int)))

    # ---- (d)/(e) additions, exactly as b1_recompute.py
    news = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(os.path.join(HERE, "news", "news_batch*.csv")))])
    assert len(news) == 174 and not news.duplicated(["game_id", "gsis_id"]).any()
    m1 = pd.read_csv(os.path.join(OUT, "m1_enum_matched.csv"))
    enum_new = m1[m1.status == "new"].copy()
    enum_new["retro"] = enum_new.how_reported.fillna("").str.contains("retrospect|years later|later said", case=False)

    def keys_of(df):
        o = set()
        for g, q in zip(df.game_id, df.gsis_id):
            k = game_key.get((g, q))
            assert k is not None, (g, q)
            o.add(k)
        return o

    scr_c = keys_of(news[news.label_class == "CONCUSSION_THIS_GAME"])
    scr_u = keys_of(news[news.label_class == "UNCLEAR"])
    en_c = keys_of(enum_new[(enum_new.confidence == "CONFIRMED") & ~enum_new.retro])
    en_p = keys_of(enum_new[enum_new.confidence.isin(["PROBABLE", "RETRACTED"]) & ~enum_new.retro])
    add_d = scr_c | en_c

    # ---- split keys (RULE_S3_ROBUSTNESS.md)
    sp_o = split_keys(C, "oncussion", sb.FIELDS_PREREG, evalfix=True)
    sp_h = split_keys(C, hc.HEAD_PAT, sb.FIELDS_ALL, evalfix=True)
    head_only = set(sp_h) - set(sp_o)
    # a Head-only split key joins only if it is already news-classified CONCUSSION_THIS_GAME (screen/enumeration)
    confirmed_elsewhere = scr_c | en_c | C.A_b
    split_add = set(sp_o) | {k for k in head_only if k in confirmed_elsewhere}

    S = dict(a=C.sets["a"], b_fixes=C.sets["b_fixes"], m=C.sets["b_fixes"] | split_add,
             d=C.sets["b_fixes"] | add_d)
    S["d_split"] = S["d"] | split_add
    S["e"] = C.sets["c_fixes"] | add_d | scr_u | en_p
    # Addendum (RULE_S3_ROBUSTNESS.md): b1's retro regex also caught two contemporaneous reports. Fixed sets:
    # retrospective = only the rule's sense (a report made long after the fact); here: no game_id or 'years later'.
    retro_fixed = enum_new.how_reported.fillna("").str.contains("retrospect|years later", case=False)
    en_c_fix = keys_of(enum_new[(enum_new.confidence == "CONFIRMED") & ~retro_fixed])
    en_p_fix = keys_of(enum_new[enum_new.confidence.isin(["PROBABLE", "RETRACTED"]) & ~retro_fixed])
    S["d_fix"] = C.sets["b_fixes"] | scr_c | en_c_fix
    S["e_fix"] = C.sets["c_fixes"] | scr_c | en_c_fix | scr_u | en_p_fix
    fix_add = {C.game_of(k)[0] for k in (S["d_fix"] - S["d"]) | (S["e_fix"] - S["e"])}
    assert fix_add == {"2022_21_SF_PHI", "2022_11_LA_NO"}, fix_add
    assert S["d_fix"] - S["d"] == {k for k in S["d_fix"] - S["d"] if C.game_of(k)[0] == "2022_21_SF_PHI"}
    return dict(C=C, d=d, game_key=game_key, listed=listed, news=news, enum_new=enum_new, S=S,
                sp_o=sp_o, sp_h=sp_h, head_only=head_only, split_add=split_add, add_d=add_d)


LBL = {"a": "(a) pre-registered", "b_fixes": "(b+fixes) Head check", "m": "(m) main = (b+fixes)+split",
       "d": "(d) broader screen", "d_split": "(d+split)", "e": "(e) + unclear/probable",
       "d_fix": "(d-fix) broader screen, retro filter fixed", "e_fix": "(e-fix)"}
