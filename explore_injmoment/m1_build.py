#!/usr/bin/env python3
"""m1_build.py — noted-injury events, groups, band, clock, eligibility, head wording, note status (PLAN §2-§6).
Computes NO presence-after-note value. Prints the power-gate counts (PLAN §6).
Writes out/work/notes.parquet (player ids; git-ignored) and out/m1_counts.txt / out/m1_counts.csv."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

tee(os.path.join(OUT, "m1_counts.txt"))
verify_verbatim()
print("m1_build — PLAN.md 2026-11-02T18:08:18Z. Non-QB 2016-2023, QB 2009-2023.\n")


def parse_note(desc, team, jersey=None, name=None):
    """Pick the 'was injured' match for this player in desc. Returns (match, n_candidates) or (None, n)."""
    ms = [m for m in PAT_LOOSE.finditer(desc) if TEAM_MAP.get(m.group(1), m.group(1)) == team]
    if not ms:
        return None, 0, ms
    if len(ms) == 1:
        return ms[0], 1, ms
    for m in ms:
        if (jersey is not None and str(m.group(2)) == str(jersey)) or (name and m.group(3).strip().lower() == name.lower()):
            return m, len(ms), ms
    return None, len(ms), ms


def trailing(desc, m, all_ms):
    nxt = [x.start() for x in PAT_LOOSE.finditer(desc) if x.start() > m.start()]
    return desc[m.end(): (min(nxt) if nxt else len(desc))]


def last_and_initial(nm):
    nm = nm.strip()
    if "." in nm:
        a, b = nm.split(".", 1)
        return b.strip(), a[:1]
    return nm, None


def head_other_rows(descs, last, initial, jersey):
    """PLAN §7 S3: another row of the game with head wording within 80 chars of the last name (no conflicting
    first initial) or of '#<jersey>'."""
    for s in descs:
        for h in HEAD_RE.finditer(s):
            win_lo, win_hi = max(0, h.start() - 80), min(len(s), h.end() + 80)
            win = s[win_lo:win_hi]
            for mm in re.finditer(rf"\b{re.escape(last)}\b", win):
                pre = win[max(0, mm.start() - 2):mm.start()]
                if re.fullmatch(r"[A-Z]\.", pre) and initial and pre[0] != initial:
                    continue
                return True
            if jersey is not None and re.search(rf"#\s?{jersey}\b", win):
                return True
    return False


# =============================== NON-QB 2016-2023 ===============================
pg = pd.read_parquet(PGV2, columns=["game_id", "season", "week", "season_type", "team", "gsis_id", "in_part",
                                    "part_side", "dq", "dq_own", "evalx", "grp", "conc", "nonhead_any", "uninj",
                                    "headother_any", "part_started", "prev4_n", "share4"])
pg = guard(pg, 2016)
pg["elig"] = pg.in_part & pg.part_side.isin(["O", "D"]) & ~pg.dq & pg.grp.isin(["SKILL", "OL", "FRONT", "DB"])
print(f"pg_dev (POOLED v2 cache) player-games 2016-2023: {len(pg):,}; eligible {int(pg.elig.sum()):,}; "
      f"evaluation-only removed (eligible otherwise): {int((pg.evalx & pg.in_part & ~pg.dq_own).sum())}")

pp = pd.read_parquet(os.path.join(APT, "player_plays.parquet"),
                     columns=["game_id", "play_id", "season", "week", "team", "gsis_id", "is_st", "inj_mention",
                              "inj_mention_jersey"])
pp = guard(pp, 2016)
for c in ["game_id", "team", "gsis_id"]:
    pp[c] = pp[c].astype(str)
nt = pp[pp.inj_mention | pp.inj_mention_jersey].drop_duplicates(["game_id", "play_id", "gsis_id", "team"]).copy()
del pp
print(f"player-play rows with a note flag (non-QB and QB rows): {len(nt):,}")

tp = pd.read_parquet(os.path.join(APT, "team_plays.parquet"),
                     columns=["game_id", "play_id", "season", "team", "unit", "is_st", "qtr", "game_seconds_remaining",
                              "wp", "team_play_idx", "has_part", "season_type"])
tp = guard(tp, 2016)
for c in ["game_id", "team"]:
    tp[c] = tp[c].astype(str)
tp["unit"] = tp.unit.astype(object)
tp = tp.drop_duplicates(["game_id", "play_id", "team"])
nt = nt.merge(tp[["game_id", "play_id", "team", "qtr", "game_seconds_remaining", "wp", "team_play_idx", "is_st"]]
              .rename(columns={"is_st": "tp_is_st"}), on=["game_id", "play_id", "team"], how="left")
print(f"  note rows without a team_plays row: {int(nt.team_play_idx.isna().sum())}")
nt = nt[nt.team_play_idx.notna()]
# wp fallback: last non-missing wp earlier in the game (any team row; band is symmetric)
wpg = tp[["game_id", "play_id", "wp"]].drop_duplicates(["game_id", "play_id"]).sort_values(["game_id", "play_id"])
wpg["wp_ff"] = wpg.groupby("game_id").wp.ffill()
nt = nt.merge(wpg[["game_id", "play_id", "wp_ff"]], on=["game_id", "play_id"], how="left")
nt["wp_filled"] = nt.wp.isna() & nt.wp_ff.notna()
nt["wp_use"] = nt.wp.fillna(nt.wp_ff)

# first note per player-game (by team_play_idx); number of notes in the game
nt = nt.sort_values(["game_id", "gsis_id", "team_play_idx"])
nt["n_notes_game"] = nt.groupby(["game_id", "gsis_id"]).play_id.transform("size")
first = nt.drop_duplicates(["game_id", "gsis_id"], keep="first").copy()

# join eligible player-games; duplicate (game_id, gsis_id): keep the row whose team equals the note-row team
pgx = pg.merge(first[["game_id", "gsis_id", "team"]], on=["game_id", "gsis_id", "team"], how="inner")
print(f"noted player-games (first note) all positions: {len(first):,}; matched to pg_dev on team: {len(pgx):,}")
nq = first.merge(pgx, on=["game_id", "gsis_id", "team"], how="inner", suffixes=("", "_pg"))
nq_all = len(nq)
nq = nq[nq.elig].copy()
print(f"  of which eligible non-QB player-games (in_part, side O/D, not dq, grp in SKILL/OL/FRONT/DB): {len(nq):,} "
      f"(dropped {nq_all - len(nq):,}: QBs, ST-only, EXCL positions, dq)")
nq["grp4"] = np.where(nq.conc, "CONC", np.where(nq.headother_any, "HEADOTHER",
                       np.where(nq.nonhead_any, "OTHER", np.where(nq.uninj, "MINOR", "UNCLASSIFIED"))))
print("  group check (UNCLASSIFIED must be 0):", nq.grp4.value_counts().to_dict())
assert (nq.grp4 != "UNCLASSIFIED").sum() == len(nq)

# side plays after the note (eligibility only: counts of TEAM side plays, no presence)
side = tp[tp.unit.isin(["O", "D"]) & ~tp.is_st.fillna(False).astype(bool) & tp.has_part.fillna(False).astype(bool)]
side_idx = {k: np.sort(v.values) for k, v in side.groupby(["game_id", "team", "unit"]).team_play_idx}
nq["n_after"] = [int(len(a) - np.searchsorted(a, i, side="right")) if (a := side_idx.get((g, t, s))) is not None else 0
                 for g, t, s, i in zip(nq.game_id, nq.team, nq.part_side, nq.team_play_idx)]
qtr = nq.qtr.astype(float).values
gsr = nq.game_seconds_remaining.astype(float).values
qsr = np.where(qtr <= 4, gsr - (4 - qtr) * 900, gsr)
nq["el"] = elapsed(qtr, qsr)
nq["posg"] = nq.grp
nq["pos_class"] = "NONQB"
nq["note_idx"] = nq.team_play_idx.astype(int)

# note text: status, head wording (needs desc + jersey)
pbp = load_pbp(NQ_SEASONS, ["game_id", "play_id", "season", "desc"])
pbp = pbp[pbp.game_id.isin(set(nq.game_id))]
pbp["desc"] = pbp.desc.fillna("")
dmap = dict(zip(zip(pbp.game_id, pbp.play_id), pbp.desc))
gdescs = {g: d.desc.tolist() for g, d in pbp.groupby("game_id")}
ros = pd.concat([pd.read_parquet(os.path.join(APRAW, f"roster_weekly_{y}.parquet"),
                                 columns=["season", "week", "gsis_id", "jersey_number"]) for y in NQ_SEASONS])
ros = guard(ros, 2016).dropna(subset=["gsis_id"]).drop_duplicates(["gsis_id", "season", "week"], keep="last")
jmap = dict(zip(zip(ros.gsis_id, ros.season, ros.week), ros.jersey_number))
stat, headw, headw_note, nm_ok, jer = [], [], [], [], []
for r in nq.itertuples():
    d = dmap.get((r.game_id, r.play_id), "")
    j = jmap.get((r.gsis_id, r.season, r.week))
    j = int(j) if j is not None and np.isfinite(j) else None
    m, nc, ms = parse_note(d, r.team, jersey=j)
    if m is None:
        stat.append("unparsed"); headw.append(False); headw_note.append(False); nm_ok.append(False); jer.append(j)
        continue
    tr = trailing(d, m, ms)
    s = STATUS_RE.search(tr)
    stat.append("Out" if s and s.group(1).lower().startswith("he is out") else (s.group(2).title() if s else "none"))
    hn = bool(HEAD_RE.search(tr))
    last, ini = last_and_initial(m.group(3))
    others = [x for x in gdescs.get(r.game_id, []) if x != d]
    headw_note.append(hn)
    headw.append(hn or head_other_rows(others, last, ini, m.group(2)))
    nm_ok.append(True); jer.append(int(m.group(2)))
nq["status"] = stat; nq["head_word"] = headw; nq["head_word_note"] = headw_note; nq["note_parsed"] = nm_ok
print(f"  note text parsed for status/head wording: {int(nq.note_parsed.sum())}/{len(nq)}")

# =============================== QB 2009-2023 ===============================
rem = guard(pd.read_parquet(os.path.join(FRAMES, "nfl_rem.parquet"),
                            columns=["game_id", "season", "week", "play_id", "posteam", "passer_player_id", "qtr", "time"]), 2009)
gq = guard(pd.read_parquet(os.path.join(FRAMES, "nfl_g.parquet")), 2009)
assert not gq.duplicated(["game_id", "passer_player_id"]).any()
raw = load_pbp(QB_SEASONS, ["game_id", "play_id", "season", "week", "season_type", "posteam", "qtr",
                            "quarter_seconds_remaining", "wp", "desc", "penalty_type", "penalty_player_id",
                            "passer_player_id", "passer_player_name", "passer_jersey_number"])
raw["desc"] = raw.desc.fillna("")
raw = raw.sort_values(["game_id", "play_id"])
raw["wp_ff"] = raw.groupby("game_id").wp.ffill()
qn = (raw[raw.passer_player_id.notna()].groupby(["game_id", "passer_player_id"])
      .agg(qname=("passer_player_name", lambda s: s.mode().iloc[0] if s.notna().any() else None),
           qjer=("passer_jersey_number", lambda s: s.mode().iloc[0] if s.notna().any() else np.nan)).reset_index())
gq = gq.merge(qn, on=["game_id", "passer_player_id"], how="left")
gq["team"] = gq.posteam.map(lambda t: TEAM_MAP.get(t, t))
print(f"\nQB-games (explore_allplays nfl_g, 2009-2023): {len(gq):,}; missing name {int(gq.qname.isna().sum())}, "
      f"missing jersey {int(gq.qjer.isna().sum())}")
inj_rows = raw[raw.desc.str.contains("was injured")]
qb_by_game = {g: d for g, d in gq.groupby("game_id")}
cand = []
for r in inj_rows.itertuples():
    qs = qb_by_game.get(r.game_id)
    if qs is None:
        continue
    for m in PAT_LOOSE.finditer(r.desc):
        t = TEAM_MAP.get(m.group(1), m.group(1)); j = int(m.group(2)); nmx = m.group(3).strip().lower()
        for q in qs[qs.team == t].itertuples():
            by_name = isinstance(q.qname, str) and nmx == q.qname.lower()
            by_jer = np.isfinite(q.qjer) and j == int(q.qjer)
            if by_name or by_jer:
                cand.append(dict(game_id=r.game_id, play_id=r.play_id, gsis_id=q.passer_player_id, team=q.posteam,
                                 by_name=by_name, by_jer=by_jer, mstart=m.start()))
cq = pd.DataFrame(cand).drop_duplicates(["game_id", "play_id", "gsis_id"])
print(f"QB 'was injured' matches (row x QB): {len(cq):,}; by name {int(cq.by_name.sum())}, by jersey only "
      f"{int((~cq.by_name & cq.by_jer).sum())}")
# current-QB check
rem = rem.sort_values(["game_id", "posteam", "play_id"])
remg = {k: (d.play_id.values, d.passer_player_id.values) for k, d in rem.groupby(["game_id", "posteam"])}
cur = []
for r in cq.itertuples():
    a = remg.get((r.game_id, r.team))
    if a is None:
        cur.append(False); continue
    i = np.searchsorted(a[0], r.play_id, side="right") - 1
    cur.append(bool(i >= 0 and a[1][i] == r.gsis_id))
cq["current_qb"] = cur
print(f"  current-QB check passed: {int(cq.current_qb.sum())}/{len(cq)} (failures dropped)")
cq = cq[cq.current_qb].sort_values(["game_id", "gsis_id", "play_id"])
cq["n_notes_game"] = cq.groupby(["game_id", "gsis_id"]).play_id.transform("size")
qf = cq.drop_duplicates(["game_id", "gsis_id"], keep="first").copy()
qf = qf.merge(raw[["game_id", "play_id", "season", "week", "season_type", "qtr", "quarter_seconds_remaining", "wp",
                   "wp_ff", "desc"]], on=["game_id", "play_id"], how="left")
qf = qf.merge(gq[["game_id", "passer_player_id", "diag", "qname", "qjer"]].rename(columns={"passer_player_id": "gsis_id"}),
              on=["game_id", "gsis_id"], how="left")
# DQ / ejection
dqm = raw.penalty_type.fillna("").str.contains("Disqualification|Ejection", case=False) & raw.penalty_player_id.notna()
dqs = set(zip(raw.game_id[dqm], raw.penalty_player_id[dqm]))
qf["dq"] = [(g, p) in dqs for g, p in zip(qf.game_id, qf.gsis_id)]
print(f"  noted QB-games: {len(qf):,}; own DQ/ejection excluded: {int(qf.dq.sum())}")
qf = qf[~qf.dq].copy()
# labels: frozen diag (HEAD) + injury_episodes anyfield categories, precedence HEAD > HEAD-OTHER > body
ep = pd.read_parquet(os.path.join(APT, "injury_episodes.parquet"),
                     columns=["spec", "category", "gsis_id", "season", "attr_week_strict", "position"])
ep = guard(ep, 2009)
for c in ["spec", "category", "gsis_id"]:
    ep[c] = ep[c].astype(str)
ek = {c: set(zip(ep.gsis_id[(ep.spec == "anyfield") & (ep.category == c)], ep.season[(ep.spec == "anyfield") & (ep.category == c)],
                 ep.attr_week_strict[(ep.spec == "anyfield") & (ep.category == c)]))
      for c in ["HEAD", "HEAD-OTHER", "LOWER", "UPPER", "TORSO", "RESIDUAL"]}
k = list(zip(qf.gsis_id, qf.season, qf.week))
qf["ep_head"] = [x in ek["HEAD"] for x in k]
qf["ho"] = [x in ek["HEAD-OTHER"] for x in k]
qf["body"] = [any(x in ek[c] for c in ["LOWER", "UPPER", "TORSO", "RESIDUAL"]) for x in k]
print(f"  label check: frozen diag {int(qf.diag.sum())}, injury_episodes HEAD key {int(qf.ep_head.sum())}, "
      f"HEAD key but diag=0: {int((qf.ep_head & (qf.diag == 0)).sum())}, diag=1 but no HEAD key: {int((~qf.ep_head & (qf.diag == 1)).sum())}")
qf["grp4"] = np.where(qf.diag == 1, "CONC", np.where(qf.ho, "HEADOTHER", np.where(qf.body, "OTHER", "MINOR")))
# DEVIATION 1 (RESULTS.md): a HEAD episode key without the frozen QB diag (episode not listed as QB) would land in
# OTHER/MINOR, against the HEAD > HEAD-OTHER > body precedence; such QB-games are excluded from every group.
qf.loc[qf.ep_head & (qf.diag == 0), "grp4"] = "HEAD_NOTFROZEN"
print(f"  QB-games excluded as HEAD_NOTFROZEN: {int((qf.grp4 == 'HEAD_NOTFROZEN').sum())}")
qf = qf[qf.grp4 != "HEAD_NOTFROZEN"].copy()
# eval-only check (2016-2023 QB concussed) via the v2 rule copied from run_v2.py (read-only check)
F3 = ["report_primary_injury", "report_secondary_injury", "practice_primary_injury"]
EVAL_RX = re.compile(r"evaluation|protocol", re.I)
injr = pd.concat([pd.read_parquet(os.path.join(RAW, f"injuries_{y}.parquet"), columns=["season", "week", "gsis_id"] + F3)
                  for y in NQ_SEASONS])
injr = guard(injr, 2016)
cc = qf[(qf.grp4 == "CONC") & (qf.season >= 2016)]
n_eval = 0
for r in cc.itertuples():
    rows = injr[(injr.gsis_id == r.gsis_id) & (injr.season == r.season) & (injr.week.between(r.week + 1, r.week + 3))]
    vals = [v for v in rows[F3].values.ravel() if isinstance(v, str)]
    conc = [v for v in vals if "oncussion" in v]
    if conc and not any(v.strip().lower() == "concussion" for v in vals) and all(EVAL_RX.search(v) for v in conc):
        n_eval += 1
print(f"  noted concussed QBs 2016-2023 whose next-week listing is evaluation-only (frozen label kept): {n_eval}/{len(cc)}")

# eligibility, clock, band, note text
qf["n_after"] = [int(len(a[0]) - np.searchsorted(a[0], p, side="right")) if (a := remg.get((g, t))) is not None else 0
                 for g, t, p in zip(qf.game_id, qf.team, qf.play_id)]
qf["el"] = elapsed(qf.qtr, qf.quarter_seconds_remaining)
qf["wp_filled"] = qf.wp.isna() & qf.wp_ff.notna()
qf["wp_use"] = qf.wp.fillna(qf.wp_ff)
qf["posg"] = "QB"; qf["pos_class"] = "QB"; qf["note_idx"] = qf.play_id.astype(int)
stat, headw, headw_note = [], [], []
gdesc_q = {g: d.desc.tolist() for g, d in raw[raw.game_id.isin(set(qf.game_id))].groupby("game_id")}
for r in qf.itertuples():
    t = TEAM_MAP.get(r.team, r.team)
    m, nc, ms = parse_note(r.desc, t, jersey=(int(r.qjer) if np.isfinite(r.qjer) else None), name=r.qname)
    if m is None:
        stat.append("unparsed"); headw.append(False); headw_note.append(False); continue
    tr = trailing(r.desc, m, ms)
    s = STATUS_RE.search(tr)
    stat.append("Out" if s and s.group(1).lower().startswith("he is out") else (s.group(2).title() if s else "none"))
    hn = bool(HEAD_RE.search(tr)); headw_note.append(hn)
    last, ini = last_and_initial(m.group(3))
    headw.append(hn or head_other_rows([x for x in gdesc_q.get(r.game_id, []) if x != r.desc], last, ini, m.group(2)))
qf["status"] = stat; qf["head_word"] = headw; qf["head_word_note"] = headw_note

# =============================== combine ===============================
keep = ["pos_class", "game_id", "season", "week", "season_type", "team", "gsis_id", "posg", "grp4", "play_id",
        "note_idx", "qtr", "el", "wp_use", "wp_filled", "n_after", "n_notes_game", "status", "head_word",
        "head_word_note"]
nq2 = nq.assign(part_side=nq.part_side)[keep + ["part_side", "part_started", "prev4_n", "share4"]]
qf2 = qf.assign(part_side="O")[keep + ["part_side"]]
ov = set(zip(nq2.game_id, nq2.gsis_id)) & set(zip(qf2.game_id, qf2.gsis_id))
print(f"\nplayer-games noted as both non-QB and QB: {len(ov)} (QB version kept)")
nq2 = nq2[[(g, p) not in ov for g, p in zip(nq2.game_id, nq2.gsis_id)]]
N = pd.concat([qf2, nq2], ignore_index=True)
N["season"] = N.season.astype(int)
assert N.season.max() <= 2023 and N[N.pos_class == "NONQB"].season.min() >= 2016 and N.season.min() >= 2009
N["era"] = N.season.map(era_of)
N["band"] = band(N.wp_use)
N["cbin"] = clock_bin(N.qtr, N.el)
N["late"] = ((N.qtr == 4) & (N.el >= 3300)) | (N.qtr >= 5)
N["elig1"] = N.n_after >= 2
N["elig2"] = N.n_after >= 3
N["wp_missing"] = pd.isna(N.wp_use)
print(f"wp: filled from an earlier play {int(N.wp_filled.sum())}; still missing (dropped from band analyses) {int(N.wp_missing.sum())}")
N.to_parquet(os.path.join(WORK, "notes.parquet"), index=False)

# =============================== counts / gate (no outcome) ===============================
print("\n=== noted player-games (first note), all ===")
print(pd.crosstab([N.pos_class, N.grp4], N.band.fillna("NA"), margins=True).to_string())
print("\nineligible (fewer than k+1 side plays after the note): k=1:", int((~N.elig1).sum()), " k=2:", int((~N.elig2).sum()))
E = N[N.elig1 & N.band.notna()]
print("\n=== ELIGIBLE (k=1) noted player-games by group x band ===")
ct = pd.crosstab([E.grp4], E.band, margins=True); print(ct.to_string())
print("\nby pos_class x group x band:"); print(pd.crosstab([E.pos_class, E.grp4], E.band).to_string())
print("\nby era x group (eligible k=1, all bands):"); print(pd.crosstab(E.era, E.grp4, margins=True).to_string())
print("\nby position group x group:"); print(pd.crosstab(E.posg, E.grp4, margins=True).to_string())
print("\nnotes per player-game > 1:", int((N.n_notes_game > 1).sum()))
print("\nhead wording (eligible k=1) by group:", E.groupby("grp4").head_word.agg(["sum", "size"]).to_dict("index"))
print("note status by group:"); print(pd.crosstab(E.grp4, E.status).to_string())


def gate(df, lab):
    c = df[df.grp4 == "CONC"]
    nc, nd = int((c.band == "CLOSE").sum()), int((c.band == "DECIDED").sum())
    ok = min(nc, nd) >= 40
    print(f"GATE [{lab}]: CONCUSSED CLOSE {nc}, DECIDED {nd} -> smaller {min(nc, nd)} -> {'PASS' if ok else 'FAIL (uninformative)'}")
    return dict(sample=lab, conc_close=nc, conc_decided=nd, gate=ok)


print("\n=== POWER GATE (PLAN §6) ===")
G = [gate(E, "POOLED k=1"), gate(E[E.pos_class == "NONQB"], "NON-QB k=1"), gate(E[E.pos_class == "QB"], "QB k=1"),
     gate(N[N.elig2 & N.band.notna()], "POOLED S1 k=2"), gate(E[~E.late], "POOLED S2 no late/OT"),
     gate(E[(E.grp4 != "CONC") | E.head_word], "POOLED S3 head wording"),
     gate(N[N.elig2 & N.band.notna() & (N.pos_class == "NONQB")], "NON-QB S1 k=2"),
     gate(E[~E.late & (E.pos_class == "NONQB")], "NON-QB S2 no late/OT"),
     gate(E[((E.grp4 != "CONC") | E.head_word) & (E.pos_class == "NONQB")], "NON-QB S3 head wording")]
pd.DataFrame(G).to_csv(os.path.join(OUT, "m1_gate.csv"), index=False)
ct.to_csv(os.path.join(OUT, "m1_counts.csv"))
