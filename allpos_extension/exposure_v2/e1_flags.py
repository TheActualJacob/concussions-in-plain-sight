#!/usr/bin/env python3
"""e1_flags.py — STEP 2: build every RULE.md candidate flag per player-play on DEV games (2016-2023) and aggregate
the outcome-blind yardsticks Y1-Y4, coverage C1/C2, quarter split, overlap and attachment checks.

Never read / built here: removal outcome (miss, next-drive absence, did-not-return, post-play snap share), any wp /
score / band column. ecommon.no_forbidden() asserts this on every load. Inputs are DEV-filtered before use.
Outputs (aggregates only, no names, no ids): out/e1_*.csv. Nothing per-player is written."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ecommon import *

T0 = time.time()
dev, sea = load_split()

# ---------------- player-games (DEV) ----------------
pg = load_pg(dev)
assert_dev(pg.game_id, dev)
dq = dq_set(dev)
pg["elig"] = eligible(pg, dq)
pg["reg"] = pg.elig & is_regular(pg)
pg["diag"] = pg.elig & pg.conc
pg["natural"] = pg.grp.map(SIDE_OF) == pg.part_side
pgk = pg[pg.elig][["game_id", "gsis_id", "grp", "part_side", "reg", "diag", "natural", "uninj"]].copy()
print(f"DEV eligible player-games {pg.elig.sum():,}; regulars {pg.reg.sum():,}; diagnosed {pg.diag.sum():,}; "
      f"diagnosed regulars {(pg.diag & pg.reg).sum():,}; diag-reg off natural side {(pg.diag & pg.reg & ~pg.natural).sum()}")

PB = ["desc", "play_type", "posteam", "defteam", "yards_gained", "touchdown", "special_teams_play", "pass_attempt",
      "rush_attempt", "incomplete_pass", "penalty_type", "return_team", "qtr"]
TK = ["solo_tackle_1", "solo_tackle_2", "assist_tackle_1", "assist_tackle_2", "assist_tackle_3", "assist_tackle_4",
      "tackle_with_assist_1", "tackle_with_assist_2"]
PB += [f"{t}_player_id" for t in TK] + [f"{t}_team" for t in TK]
PB += ["pass_defense_1_player_id", "forced_fumble_player_1_player_id", "forced_fumble_player_1_team",
       "forced_fumble_player_2_player_id", "fumble_recovery_1_player_id", "fumble_recovery_2_player_id"]
PP = ["team", "side", "is_st", "position", "play_type", "qtr", "is_passer", "is_rusher", "is_receiver", "fumbled",
      "solo_tackle", "assist_tackle", "tfl", "sack_player", "qb_hit_player", "forced_fumble", "interception",
      "pass_defense", "penalty_player", "penalty_type_own", "penalty_type", "penalty_by", "kick_returner",
      "punt_returner", "complete_pass", "touchdown", "out_of_bounds", "yards_gained", "sack", "qb_hit",
      "tackle_on_play", "inj_mention", "inj_mention_jersey"]

HEAD_RX = r"concussion|\bhead\b|\bneck\b"
HEAD_STRIP = r"lowering the head to (?:initiate|make forcible) contact|head linesman|head coach"

OFF = ["O_VP", "O_INVOLVED", "O_CARRY_TKL", "O_CARRY_CONTACT", "O_STUFF", "O_MULTI", "O_LONG10", "O_LONG20", "O_FF",
       "O_PD", "O_OPPPF", "O_HIT", "O_HARD", "T_PUSHED_OB", "T_HEADWORD"]
DEF = ["D_VP", "D_SOLO", "D_AST", "D_TKL", "D_SACK", "D_QBHIT", "D_TFL", "D_FF", "D_OWNPF", "D_PD", "D_INT",
       "D_TKL_LONG", "D_TKL_MULTI", "D_TKL_RUN", "D_TKL_VP", "D_INVOLVED", "D_OPPPF_FIELD", "T_HEADWORD"]
OLC = ["L_SACKHIT", "L_STUFF", "L_SACKHIT_STUFF", "L_RUN", "L_OWNPF", "L_OPPPF_FIELD", "L_INVOLVED", "T_HEADWORD"]
STC = ["ST_RET_TKL", "ST_COV_TKL", "ST_INVOLVED"]
FAM = {"SKILL": OFF, "FRONT": DEF, "DB": DEF, "OL": OLC, "ST": STC}


def flags(pp):
    f = {}
    b = lambda c: pp[c].fillna(False).astype(bool).values
    rush, recv, comp = b("is_rusher"), b("is_receiver"), b("complete_pass")
    carrier = rush | (recv & comp)
    involved_o = rush | recv
    deftk = pp.n_def_tkl.values >= 1
    yds = pp.yards_gained.fillna(0).values
    td, oob = b("touchdown"), b("out_of_bounds")
    pf_opp = (pp.penalty_by.values == "opp") & pp.penalty_type.fillna("").str.contains(PF_RE).values
    pf_own = b("penalty_player") & pp.penalty_type_own.fillna("").str.contains(PF_RE).values
    fumbled = b("fumbled")
    d_ff, d_tfl = pp.d_ff.values, pp.d_tfl.values
    # offence
    f["O_VP"] = (carrier & (pf_opp | (fumbled & d_ff) | (rush & d_tfl))) | (recv & pf_opp)    # verbatim a2_frames
    f["O_INVOLVED"] = involved_o
    f["O_CARRY_TKL"] = carrier & deftk
    f["O_CARRY_CONTACT"] = carrier & (deftk | pp.pushed_ob.values | d_ff)
    f["O_STUFF"] = carrier & deftk & (yds <= 0)
    f["O_MULTI"] = carrier & (pp.n_def_tkl.values >= 2)
    f["O_LONG10"] = carrier & deftk & (yds >= 10) & ~td & ~oob
    f["O_LONG20"] = carrier & deftk & (yds >= 20) & ~td & ~oob
    f["O_FF"] = fumbled & d_ff
    f["O_PD"] = recv & ~comp & pp.pd_any.values
    f["O_OPPPF"] = involved_o & pf_opp
    f["O_HIT"] = f["O_CARRY_TKL"] | f["O_PD"] | f["O_FF"] | f["O_OPPPF"]
    f["O_HARD"] = f["O_MULTI"] | f["O_STUFF"] | f["O_LONG10"] | f["O_PD"] | f["O_FF"] | f["O_OPPPF"]
    f["T_PUSHED_OB"] = carrier & pp.pushed_ob.values
    f["T_HEADWORD"] = pp.headword.values
    # defence
    solo, ast = b("solo_tackle"), b("assist_tackle")
    tkl = solo | ast
    f["D_VP"] = b("sack_player") | b("qb_hit_player") | b("forced_fumble") | b("tfl") | pf_own   # verbatim a2_frames
    f["D_SOLO"], f["D_AST"], f["D_TKL"] = solo, ast, tkl
    f["D_SACK"], f["D_QBHIT"], f["D_TFL"] = b("sack_player"), b("qb_hit_player"), b("tfl")
    f["D_FF"], f["D_OWNPF"], f["D_PD"], f["D_INT"] = b("forced_fumble"), pf_own, b("pass_defense"), b("interception")
    f["D_TKL_LONG"] = tkl & (yds >= 10)
    f["D_TKL_MULTI"] = tkl & (pp.n_def_tkl.values >= 2)
    f["D_TKL_RUN"] = tkl & (pp.play_type.values == "run")
    f["D_TKL_VP"] = tkl | f["D_VP"]
    f["D_INVOLVED"] = tkl | f["D_VP"] | f["D_PD"] | f["D_INT"]
    f["D_OPPPF_FIELD"] = pf_opp
    # offensive line (play-level proxies)
    run = pp.play_type.values == "run"
    f["L_SACKHIT"] = b("sack") | b("qb_hit")
    f["L_STUFF"] = run & (yds <= 0)
    f["L_SACKHIT_STUFF"] = f["L_SACKHIT"] | f["L_STUFF"]
    f["L_RUN"] = run
    f["L_OWNPF"] = pf_own
    f["L_OPPPF_FIELD"] = pf_opp
    f["L_INVOLVED"] = tkl | pf_own | pp.fum_rec.values | involved_o
    # special teams
    ret = b("kick_returner") | b("punt_returner")
    f["ST_RET_TKL"] = ret & (pp.n_opp_tkl_any.values >= 1)
    f["ST_COV_TKL"] = tkl
    f["ST_INVOLVED"] = ret | tkl | (b("penalty_player") & pp.penalty_type_own.fillna("").str.contains(PF_RE).values)
    return pd.DataFrame(f, index=pp.index)


ALLC = sorted(set(OFF + DEF + OLC + STC))
agg = []          # rows: sample, group, qtr(or -), n, flag sums
ov = {}           # (sample, group) -> co-flag matrix
attach = []
for y in SEASONS:
    t = time.time()
    pb = read_pbp(y, PB, dev)
    pb["desc"] = pb.desc.fillna("")
    ids = np.stack([pb[f"{t}_player_id"].astype(object).values for t in TK], 1)
    tms = np.stack([pb[f"{t}_team"].astype(object).values for t in TK], 1)
    dteam = pb.defteam.astype(object).values[:, None]
    n_def, n_any_by_team = [], []
    for i in range(len(pb)):
        s = {a for a, tm in zip(ids[i], tms[i]) if a is not None and a == a and tm == dteam[i, 0]}
        n_def.append(len(s))
    pb["n_def_tkl"] = np.array(n_def, np.int8)
    pb["tkl_teams"] = [tuple(sorted({tm for a, tm in zip(ids[i], tms[i]) if a is not None and a == a and tm is not None}))
                       for i in range(len(pb))]
    pb["pd_any"] = pb.pass_defense_1_player_id.notna()
    pb["pushed_ob"] = pb.desc.str.contains("pushed ob", case=False)
    pb["headword"] = pb.desc.str.contains(r"\bhead\b|helmet|\bneck\b|concussion", case=False)
    pb["headnote"] = pb.desc.str.replace(HEAD_STRIP, "", case=False, regex=True).str.contains(HEAD_RX, case=False)
    ffp = set(zip(pb.game_id, pb.play_id, pb.forced_fumble_player_1_player_id)) | \
        set(zip(pb.game_id, pb.play_id, pb.forced_fumble_player_2_player_id))
    frp = set(zip(pb.game_id, pb.play_id, pb.fumble_recovery_1_player_id)) | \
        set(zip(pb.game_id, pb.play_id, pb.fumble_recovery_2_player_id))
    pb = pb[["game_id", "play_id", "n_def_tkl", "tkl_teams", "pd_any", "pushed_ob", "headword", "headnote"]]

    pp = read_pp(y, PP, dev)
    pp = pp[pp.side.isin(["O", "D"])].copy()
    pp["is_st"] = pp.is_st.fillna(False).astype(bool)
    # play-level defender events, mirrored from a2_frames (any defender TFL / forced fumble on the play)
    dfl = pp[(pp.side == "D") & ~pp.is_st].groupby(["game_id", "play_id"]).agg(
        d_tfl=("tfl", "any"), d_ff=("forced_fumble", "any")).reset_index()
    pp = pp.merge(dfl, on=["game_id", "play_id"], how="left").merge(pb, on=["game_id", "play_id"], how="left")
    for c in ["d_tfl", "d_ff", "pd_any", "pushed_ob", "headword", "headnote"]:
        pp[c] = pp[c].fillna(False).astype(bool)
    pp["n_def_tkl"] = pp.n_def_tkl.fillna(0).astype(np.int8)
    pp["n_opp_tkl_any"] = [int(any(tm != me for tm in tt)) if isinstance(tt, tuple) else 0
                           for tt, me in zip(pp.tkl_teams, pp.team)]
    pp["fum_rec"] = [(g, p, i) in frp for g, p, i in zip(pp.game_id, pp.play_id, pp.gsis_id)]
    pp["rgrp"] = pp.position.map(GROUP_OF).fillna("EXCL")
    F = flags(pp)
    F["qtr"] = pp.qtr.values
    pp["inj"] = pp.inj_mention.fillna(False).astype(bool) | pp.inj_mention_jersey.fillna(False).astype(bool)
    pp = pp.merge(pgk, on=["game_id", "gsis_id"], how="left")
    for c in ["reg", "diag", "natural"]:
        pp[c] = pp[c].fillna(False).astype(bool)
    assert_dev(pp.game_id, dev)

    # attachment check: is the injured player involved in a pbp role on THIS play vs his PREVIOUS on-field play?
    inv = (pp[["is_passer", "is_rusher", "is_receiver", "solo_tackle", "assist_tackle", "sack_player", "qb_hit_player",
               "forced_fumble", "pass_defense", "interception", "penalty_player", "fumbled", "tfl", "kick_returner",
               "punt_returner"]].fillna(False).astype(bool).any(axis=1))
    pp["inv"] = inv.values
    pp = pp.sort_values(["game_id", "gsis_id", "play_id"])
    pp["inv_prev"] = pp.groupby(["game_id", "gsis_id"]).inv.shift(1)
    pp["inv_next"] = pp.groupby(["game_id", "gsis_id"]).inv.shift(-1)
    F = F.loc[pp.index]
    m_inj_nonqb = pp.inj & pp.rgrp.isin(G4)
    for st in (False, True):
        x = pp[m_inj_nonqb & (pp.is_st == st)]
        attach.append(dict(season=y, st=st, n=len(x), inv_this=x.inv.mean(), inv_prev=x.inv_prev.astype(float).mean(),
                           inv_next=x.inv_next.astype(float).mean(),
                           no_play_share=(x.play_type == "no_play").mean(), n_head=int(x.headnote.sum())))
    base = pp[pp.reg & ~pp.is_st & (pp.side == pp.part_side)]
    attach.append(dict(season=y, st="baseline_regular_side_plays", n=len(base), inv_this=base.inv.mean()))

    # ---------------- aggregate per sample ----------------
    def add(sample, grp, mask, fam):
        x = F.loc[mask.values, fam]
        r = dict(season=y, sample=sample, group=grp, qtr="all", n=int(mask.sum()))
        r.update({c: int(x[c].sum()) for c in fam})
        agg.append(r)
        if sample in ("DREG", "REG"):
            for q, xq in F.loc[mask.values].groupby(np.minimum(F.loc[mask.values, "qtr"], 5)):
                r = dict(season=y, sample=sample, group=grp, qtr=int(q), n=len(xq))
                r.update({c: int(xq[c].sum()) for c in fam})
                agg.append(r)
        if sample in ("REG", "INJ"):
            M = x.values.astype(np.int64)
            ov[(sample, grp)] = ov.get((sample, grp), 0) + M.T @ M

    side_ok_r = (pp.rgrp.map(SIDE_OF) == pp.side)
    for g in G4:
        fam = FAM[g]
        add("INJ", g, m_inj_nonqb & ~pp.is_st & (pp.rgrp == g) & side_ok_r, fam)
        add("INJ_HEAD", g, m_inj_nonqb & ~pp.is_st & (pp.rgrp == g) & side_ok_r & pp.headnote, fam)
        add("INJ_DIAG", g, pp.inj & pp.diag & ~pp.is_st & (pp.grp == g) & pp.natural & (pp.side == pp.part_side), fam)
        add("REG", g, pp.reg & ~pp.is_st & (pp.grp == g) & pp.natural & (pp.side == pp.part_side), fam)
        add("DREG", g, pp.reg & pp.diag & ~pp.is_st & (pp.grp == g) & pp.natural & (pp.side == pp.part_side), fam)
    # special teams (any non-QB group)
    add("INJ", "ST", m_inj_nonqb & pp.is_st, STC)
    add("INJ_DIAG", "ST", pp.inj & pp.diag & pp.is_st, STC)
    add("REG", "ST", pp.reg & pp.is_st, STC)
    add("DREG", "ST", pp.reg & pp.diag & pp.is_st, STC)
    print(f"{y}: pp rows {len(pp):,}, injury-note non-QB rows {int(m_inj_nonqb.sum())}, {time.time() - t:.0f}s", flush=True)

A = pd.DataFrame(agg)
A.to_csv(os.path.join(OUT, "e1_agg_by_season.csv"), index=False)
pd.DataFrame(attach).to_csv(os.path.join(OUT, "e1_attach_by_season.csv"), index=False)
rows = []
for (s, g), M in ov.items():
    fam = FAM[g]
    for i, a in enumerate(fam):
        for j, b_ in enumerate(fam):
            rows.append(dict(sample=s, group=g, a=a, b=b_, n_ab=int(M[i, j]), n_a=int(M[i, i]), n_b=int(M[j, j])))
pd.DataFrame(rows).to_csv(os.path.join(OUT, "e1_overlap.csv"), index=False)

# player-game counts needed for per-pg coverage (DEV)
cnt = []
for g in G4:
    m = (pg.grp == g) & pg.natural
    cnt.append(dict(group=g, dev_reg_pg=int((pg.reg & m).sum()), dev_diag_reg_pg=int((pg.reg & pg.diag & m).sum()),
                    dev_diag_reg_pg_offside=int((pg.reg & pg.diag & (pg.grp == g) & ~pg.natural).sum()),
                    dev_diag_all_pg=int((pg.diag & m).sum())))
pd.DataFrame(cnt).to_csv(os.path.join(OUT, "e1_pg_counts_dev.csv"), index=False)
print(pd.DataFrame(cnt).to_string(index=False))
print(f"done in {time.time() - T0:.0f}s")
