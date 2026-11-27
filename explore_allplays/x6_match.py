#!/usr/bin/env python3
"""x6_match.py — EXPLORATORY Part B: verify extractions, match to a play, validate (NFL), injury-anchored E1 (PRESPEC §2.2-2.4).

Usage: x6_match.py <nfl|cfb|both>"""
import os, sys, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xcommon import *

LEAGUES = ["nfl", "cfb"] if sys.argv[1] == "both" else [sys.argv[1]]
TOL = 60   # seconds, pre-specified

def norm(s):
    s = str(s or "")
    for a, b in (("‘", "'"), ("’", "'"), ("“", '"'), ("”", '"'), ("–", "-"), ("—", "-"), (" ", " ")):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip().lower()

TIMING = re.compile(r"quarter|period|half|overtime|\bot\b|drive|minute|remaining|\bleft\b|\bplay|possession|series|kickoff", re.I)
NUMW = r"one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|twenty|thirty|forty|fifty"
CLOCKNUM = re.compile(rf"\d|\b({NUMW}|a minute|seconds?)\b", re.I)
WORDNUM = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}

def verify(x, src):
    """Apply PRESPEC §2.2 code verification. Returns dict of accepted fields (None = not accepted)."""
    out = dict(stated=False, quote_ok=False, quarter=None, half=None, clock=None, ptype=None, defender=None, yards=None)
    if x.get("stop_reason") != "end_turn" or not x.get("injury_moment_stated"):
        return out
    out["stated"] = True
    S = norm(src)
    q = norm(x.get("quote"))
    if not q or q not in S:
        return out
    out["quote_ok"] = True
    qp = norm(x.get("quarter_phrase"))
    if x.get("quarter") not in (None, "unknown") and qp and qp in S and TIMING.search(qp):
        if x["quarter"] in ("1", "2", "3", "4", "OT"):
            out["quarter"] = x["quarter"]
        elif x["quarter"] in ("first_half", "second_half"):
            out["half"] = x["quarter"]
    cp, gc = norm(x.get("clock_phrase")), str(x.get("game_clock") or "").strip()
    if out["quarter"] and re.fullmatch(r"\d{1,2}:\d{2}", gc) and cp and cp in S and CLOCKNUM.search(cp):
        out["clock"] = clock_to_sec(gc)
    pp = norm(x.get("play_phrase"))
    if x.get("play_type") not in (None, "unknown") and pp and pp in S:
        out["ptype"] = x["play_type"]
    d = str(x.get("defender") or "").strip()
    if d and norm(d) in S:
        out["defender"] = d
    try:
        yv = int(str(x.get("play_yards") or "").strip())
        word = [w for w, i in WORDNUM.items() if i == abs(yv)]
        if re.search(rf"\b{abs(yv)}\b", pp) or (word and re.search(rf"\b{word[0]}\b", pp)):
            out["yards"] = yv
    except ValueError:
        pass
    return out

TYPEMAP = {"nfl": {"pass": {"pass"}, "sack": {"sack"}, "scramble": {"scramble", "sack"},
                   "designed_run": {"run", "scramble"}, "run_unspecified": {"run", "scramble"}},
           "cfb": {"pass": {"pass"}, "sack": {"sack"}, "scramble": {"rush", "sack"},
                   "designed_run": {"rush"}, "run_unspecified": {"rush"}}}
YDS = re.compile(r"for (?:a )?(loss of )?(-?\d+) (?:yds?|yards?)", re.I)

def cand_yards(row, lg):
    if lg == "nfl":
        return row.yards_gained
    if row.kind == "rush" and pd.notna(row.yds_rushed):
        return row.yds_rushed
    t = str(row.text or "")
    if re.search(r"incomplete|no gain", t, re.I):
        return 0
    m = YDS.search(t)
    if not m:
        return np.nan
    v = int(m.group(2))
    return -abs(v) if m.group(1) else v

def match(acc, plays, lg):
    """plays: the QB's perf rows in that game. Returns (status, rule, row_index or None, row_index_blast or None)."""
    per = None
    if acc["quarter"]:
        per = {5, 6, 7, 8, 9, 10} if acc["quarter"] == "OT" else {int(acc["quarter"])}
    elif acc["half"]:
        per = {1, 2} if acc["half"] == "first_half" else {3, 4}
    if per is None:
        return "no_period", None, None, None
    c = plays[plays.qtr.isin(per)]
    if acc["ptype"] in TYPEMAP[lg]:
        c = c[c.kind.isin(TYPEMAP[lg][acc["ptype"]])]
    txtcol = "desc" if lg == "nfl" else "text"
    def filters(c):
        if acc["defender"]:
            f = c[c[txtcol].fillna("").str.contains(re.escape(acc["defender"]), case=False)]
            if len(f): c = f
        if acc["yards"] is not None:
            yy = np.array([cand_yards(r, lg) for r in c.itertuples()], dtype=float)
            f = c[np.abs(yy - acc["yards"]) <= 1]
            if len(f): c = f
        return c
    if acc["clock"] is not None:
        c = c[(c.clock_sec - acc["clock"]).abs() <= TOL]
        if not len(c):
            return "clock_no_candidate", "A", None, None
        c = filters(c)
        c = c.assign(dt=(c.clock_sec - acc["clock"]).abs()).sort_values(["dt", "qb_db_idx"])
        return "matched", "A", c.index[0], c.index[0]
    disc = (acc["ptype"] in TYPEMAP[lg]) or bool(acc["defender"]) or (acc["yards"] is not None)
    if not disc:
        return "no_discriminator", None, None, None
    c = filters(c)
    if len(c) == 1:
        return "matched", "B", c.index[0], c.index[0]
    if len(c) == 0:
        return "no_candidate", "B", None, None
    return "ambiguous", "B", None, c.sort_values("qb_db_idx").index[-1]

def anchored_frame(perf, anchors, diag_keys, hybrid=False):
    """violent := 1 only at the anchor row for anchored DIAG games; unanchored DIAG games get no violent event
    (excluded) unless hybrid, where they keep the P anchor. STAY games keep violent_P."""
    f = perf.copy()
    f["violent"] = f["violent_P"].astype(int)
    key = pd.Series(list(zip(f.game_id, f.passer_player_id)), index=f.index)
    is_diag = key.isin(diag_keys)
    anch_keys = {(f.at[i, "game_id"], f.at[i, "passer_player_id"]) for i in anchors}
    has_anchor = key.isin(anch_keys)
    f.loc[is_diag & has_anchor, "violent"] = 0
    f.loc[list(anchors), "violent"] = 1
    if not hybrid:
        f.loc[is_diag & ~has_anchor, "violent"] = 0
    return f

rows_es, rows_cov = [], []
for lg in LEAGUES:
    print(f"\n==================== {lg.upper()} ====================")
    req = pd.read_parquet(os.path.join(OUT, "x5_requests.parquet"))
    req = req[req.league == lg].copy()
    ex = {}
    fn = os.path.join(OUT, f"x5_extract_{lg}.jsonl")
    for l in open(fn):
        x = json.loads(l); ex[x["cid"]] = x
    perf = pd.read_parquet(os.path.join(FRAMES, f"{lg}_perf.parquet"))
    g = pd.read_parquet(os.path.join(FRAMES, f"{lg}_g.parquet"))
    if lg == "nfl":
        perf = nfl_guard(perf); g = nfl_guard(g)
        req["gkey"] = list(zip(req.game_id, req.qb))
    else:
        req["gkey"] = list(zip(req.game_id.astype("int64"), req.qb.astype("int64")))
    perf_by = {k: d for k, d in perf.groupby(["game_id", "passer_player_id"])}
    recs = []
    for r in req.itertuples():
        x = ex.get(r.cid, {})
        src = " ".join([r.head1 or "", r.story1 or "", r.head2 or "", r.story2 or ""])
        acc = verify(x, src) if r.has_text else verify({}, "")
        plays = perf_by.get(r.gkey)
        if plays is None or not len(plays):
            st, rule, ix, ixb = "qb_not_in_frame", None, None, None
        else:
            st, rule, ix, ixb = match(acc, plays, lg)
        rec = dict(cid=r.cid, game_id=r.gkey[0], qb=r.gkey[1], qb_name=r.qb_name, season=r.season, has_text=r.has_text,
                   sent=r.cid in ex, stop_reason=x.get("stop_reason"), raw_quarter=x.get("quarter"), raw_clock=x.get("game_clock"),
                   raw_type=x.get("play_type"), quote=x.get("quote"), note=x.get("note"), **{f"acc_{k}": v for k, v in acc.items()},
                   status=st, rule=rule, idx=ix, idx_blast=ixb, strict=getattr(r, "strict", True))
        for tag, i in (("m", ix), ("b", ixb)):
            if i is not None:
                p = perf.loc[i]
                pl = perf_by[r.gkey]
                firstP = pl[pl.violent_P == 1].qb_db_idx.min()
                rec.update({f"{tag}_kind": p.kind, f"{tag}_qtr": p.qtr, f"{tag}_clock": p.get("time", p.get("clock.displayValue")),
                            f"{tag}_viol_frozen": int(p.violent_frozen), f"{tag}_viol_P": int(p.violent_P),
                            f"{tag}_is_firstP": bool(p.qb_db_idx == firstP), f"{tag}_pre": int(p.qb_db_idx),
                            f"{tag}_post": int(len(pl) - 1 - p.qb_db_idx),
                            f"{tag}_play": (p.get("desc") if lg == "nfl" else p.get("text"))})
        recs.append(rec)
    m = pd.DataFrame(recs)
    m.to_csv(os.path.join(OUT, f"x6_matches_{lg}.csv"), index=False)

    # ---------------- coverage ----------------
    n = len(m)
    cov = dict(league=lg, labeled=n, has_text=int(m.has_text.sum()), sent=int(m.sent.sum()),
               completed=int((m.stop_reason == "end_turn").sum()), stated=int(m.acc_stated.sum()),
               quote_ok=int(m.acc_quote_ok.sum()), quarter_exact=int(m.acc_quarter.notna().sum()),
               half_only=int(m.acc_half.notna().sum()), clock=int(m.acc_clock.notna().sum()),
               ptype=int(m.acc_ptype.notna().sum()), matched=int((m.status == "matched").sum()),
               matched_A=int(((m.status == "matched") & (m.rule == "A")).sum()),
               matched_B=int(((m.status == "matched") & (m.rule == "B")).sum()),
               ambiguous=int((m.status == "ambiguous").sum()), blast_extra=int(((m.status == "ambiguous") & m.idx_blast.notna()).sum()))
    rows_cov.append(cov)
    print("coverage:", json.dumps(cov))
    print("status counts:", m.status.value_counts().to_dict())
    print("stop reasons:", m.stop_reason.value_counts(dropna=False).to_dict())
    print("extracted play type (accepted):", m.acc_ptype.value_counts(dropna=False).to_dict())
    mm = m[m.status == "matched"]
    if len(mm):
        print(f"matched injury plays: kind {mm.m_kind.value_counts().to_dict()} | run share {mm.m_kind.isin(['run', 'scramble', 'rush']).mean():.0%} "
              f"| violent frozen {int(mm.m_viol_frozen.sum())}/{len(mm)} | violent P {int(mm.m_viol_P.sum())}/{len(mm)} "
              f"| equals first P event {int(mm.m_is_firstP.sum())}/{len(mm)}")
        print(f"   QB plays after the injury play: median {mm.m_post.median():.0f}; >=1: {int((mm.m_post >= 1).sum())}, "
              f">=2: {int((mm.m_post >= 2).sum())}, >=3: {int((mm.m_post >= 3).sum())}; pre>=3: {int((mm.m_pre >= 3).sum())}")

    # ---------------- NFL validation against play-by-play injury notes ----------------
    if lg == "nfl":
        a3 = pd.read_csv(os.path.join(ROOT, "audit", "out", "a3_mention_matches_dev.csv"))
        a3 = a3[a3.match.str.contains("P1")].copy()
        fg = nfl_guard(pd.read_parquet(os.path.join(TAB, "qb_games.parquet")))
        nm = fg.drop_duplicates(["game_id", "passer_player_name"]).set_index(["game_id", "passer_player_name"])["passer_player_id"]
        a3["qb_id"] = [nm.get((gid, q)) for gid, q in zip(a3.game_id, a3.qb)]
        a3 = a3.sort_values("play_id").drop_duplicates(["game_id", "qb_id"])
        pk = perf.reset_index().set_index(["game_id", "play_id"])["index"]
        a3["ref_idx"] = [pk.get((gid, int(pid))) if pd.notna(pid) else None for gid, pid in zip(a3.game_id, a3.play_id)]
        a3["ref_idx"] = [int(i) if (pd.notna(i) and perf.at[int(i), "passer_player_id"] == q) else np.nan for i, q in zip(a3.ref_idx, a3.qb_id)]
        dk = set(zip(g[g.diag == 1].game_id, g[g.diag == 1].passer_player_id))
        a3 = a3[[k in dk for k in zip(a3.game_id, a3.qb_id)]]
        v = m.merge(a3[["game_id", "qb_id", "qtr", "play_type", "ref_idx"]].rename(columns={"qb_id": "qb", "qtr": "note_qtr", "play_type": "note_type"}),
                    on=["game_id", "qb"], how="inner")
        both = v[(v.status == "matched") & v.ref_idx.notna()]
        same = (both.idx == both.ref_idx)
        adj = [abs(perf.at[int(a), "qb_db_idx"] - perf.at[int(b), "qb_db_idx"]) <= 1 for a, b in zip(both.idx, both.ref_idx)]
        qv = v[v.acc_quarter.notna() & v.note_qtr.notna()]
        qsame = (qv.acc_quarter.replace("OT", "5").astype(float) == qv.note_qtr)
        print(f"\nNFL validation vs pbp injury note (strict P1 mention naming the QB): diagnosed games with a note {a3.shape[0]}, "
              f"of which in the text set {len(v)}; note play in QB frame {int(v.ref_idx.notna().sum())}")
        print(f"   LLM matched AND note in frame: {len(both)} | identical play {int(same.sum())}/{len(both)} | same-or-adjacent QB play "
              f"{int(sum(adj))}/{len(both)} | accepted quarter equals note quarter {int(qsame.sum())}/{len(qv)}")
        print(f"   note-game LLM match rate: {int((v.status == 'matched').sum())}/{len(v)}")
        for r in both[~same.values].itertuples():
            print(f"   MISMATCH {r.qb_name} {r.game_id}: LLM {r.m_kind} Q{r.m_qtr} {r.m_clock} | note idx play: "
                  f"{perf.at[int(r.ref_idx), 'kind']} Q{perf.at[int(r.ref_idx), 'qtr']} {perf.at[int(r.ref_idx), 'time']}")
        rows_cov[-1].update(val_both=len(both), val_same=int(same.sum()), val_adj=int(sum(adj)), val_q=int(qsame.sum()), val_qn=len(qv),
                            note_games=int(a3.shape[0]), note_in_frame=int(a3.ref_idx.notna().sum()))
        note_anchors = [int(i) for i in a3.ref_idx.dropna()]

    # ---------------- injury-anchored E1 ----------------
    tiers = [("strict W-1", "diag")] if lg == "nfl" else [("broad", "diag_broad"), ("strict", "diag_strict")]
    for tname, col in tiers:
        gx = with_diag(g, col)
        dkeys = set(zip(gx[gx.diag == 1].game_id, gx[gx.diag == 1].passer_player_id))
        mt = m if (lg == "nfl" or tname == "broad") else m[m.strict]
        anchors = [int(i) for i, k in zip(mt.idx, zip(mt.game_id, mt.qb)) if pd.notna(i) and k in dkeys]
        blast = [int(i) for i, k in zip(mt.idx_blast, zip(mt.game_id, mt.qb)) if pd.notna(i) and k in dkeys]
        f = anchored_frame(perf, anchors, dkeys)
        assert_minside_equivalence(f, gx)
        variants = [(f"injury-anchored min{k}", f, k) for k in (1, 2, 3)]
        variants.append(("injury-anchored hybrid min3", anchored_frame(perf, anchors, dkeys, hybrid=True), 3))
        variants.append(("injury-anchored B-last min3", anchored_frame(perf, blast, dkeys), 3))
        if lg == "nfl":
            nf = anchored_frame(perf, note_anchors, dkeys)
            variants += [(f"note-anchored min{k}", nf, k) for k in (1, 2, 3)]
        for vname, fr, k in variants:
            r = e1_minside(fr, gx, k)
            sid = ("NB4" if "note" in vname else "NB3") if lg == "nfl" else "CB3"
            rows_es.append(dict(league=lg.upper(), id=sid, tier=tname, variant=vname, est=r["diff"], n=r["n_diag"],
                                n_stay=r["n_stay"], z=r["z"], p=r["p"], anchors=len(anchors)))
            print(f"{sid} [{tname}] {vname:30s} {r['diff']:+.4f} (n_diag={r['n_diag']}, n_stay={r['n_stay']})  z={r['z']:.2f}  p~{r['p']:.4f}")

pd.DataFrame(rows_es).to_csv(os.path.join(OUT, f"x6_eventstudy_{sys.argv[1]}.csv"), index=False)
pd.DataFrame(rows_cov).to_csv(os.path.join(OUT, f"x6_coverage_{sys.argv[1]}.csv"), index=False)
