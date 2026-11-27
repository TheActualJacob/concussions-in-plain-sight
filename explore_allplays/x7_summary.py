#!/usr/bin/env python3
"""x7_summary.py — EXPLORATORY: Part B descriptives (NB5/CB5) and the combined comparison table for RESULTS.md."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xcommon import *

print("=== NB5/CB5 descriptives ===")
a4 = pd.read_csv(os.path.join(ROOT, "audit", "out", "a4_exit_allsnaps_dev.csv"))
ex_nfl = {(r.game_id): r.exited_v2 for r in a4.itertuples()}   # one diagnosed QB per game in a4
for lg in ("nfl", "cfb"):
    m = pd.read_csv(os.path.join(OUT, f"x6_matches_{lg}.csv"))
    perf = pd.read_parquet(os.path.join(FRAMES, f"{lg}_perf.parquet"))
    if lg == "nfl":
        perf = nfl_guard(perf)
    g = pd.read_parquet(os.path.join(FRAMES, f"{lg}_g.parquet"))
    st = m[m.acc_stated]
    pt = st.acc_ptype.value_counts(dropna=False).to_dict()
    known = st[st.acc_ptype.isin(["pass", "sack", "scramble", "designed_run", "run_unspecified", "other"])]
    runs = known.acc_ptype.isin(["scramble", "designed_run", "run_unspecified"])
    print(f"\n[{lg}] stated-moment extractions {len(st)}/{len(m)}; accepted play type: {pt}")
    print(f"   of {len(known)} with an accepted play type: run-type {int(runs.sum())} ({runs.mean():.0%}), "
          f"sack {int((known.acc_ptype == 'sack').sum())}, pass {int((known.acc_ptype == 'pass').sum())}, other {int((known.acc_ptype == 'other').sum())}")
    mm = m[m.status == "matched"].copy()
    pos = []
    for r in mm.itertuples():
        pl = perf[(perf.game_id == (r.game_id if lg == "nfl" else int(r.game_id))) &
                  (perf.passer_player_id == (r.qb if lg == "nfl" else int(r.qb)))]
        fP = pl[pl.violent_P == 1].qb_db_idx.min()
        ff = pl[pl.violent_frozen == 1].qb_db_idx.min()
        i = r.m_pre
        pos.append(dict(rel_P="no P event" if pd.isna(fP) else ("equal" if i == fP else ("injury after first event" if i > fP else "injury before first event")),
                        rel_frozen="no frozen event" if pd.isna(ff) else ("equal" if i == ff else ("injury after first event" if i > ff else "injury before first event"))))
    pos = pd.DataFrame(pos)
    print(f"   matched {len(mm)}: injury play vs first P-violent event: {pos.rel_P.value_counts().to_dict()}")
    print(f"   matched {len(mm)}: injury play vs first frozen (pass-only) violent event: {pos.rel_frozen.value_counts().to_dict()}")
    if lg == "nfl":
        exs = [ex_nfl.get(gid) for gid in mm.game_id]
    else:
        gi = g.set_index(["game_id", "passer_player_id"])["exited_all"]
        exs = [gi.get((int(a), int(b))) for a, b in zip(mm.game_id, mm.qb)]
    exs = pd.Series(exs, dtype=float)
    print(f"   matched games by exit status (all-snap exit): exited {int((exs == 1).sum())}, finished {int((exs == 0).sum())}, unknown {int(exs.isna().sum())}")
    print(f"   matched injury play is the QB's last QB play: {int((mm.m_post == 0).sum())}/{len(mm)}")

# ---------------- combined table ----------------
n = pd.read_csv(os.path.join(OUT, "x2_nfl_stats.csv"))
c = pd.read_csv(os.path.join(OUT, "x4_cfb_stats.csv"))
es = pd.read_csv(os.path.join(OUT, "x6_eventstudy_both.csv"))
def get(df, variant):
    r = df[df.variant == variant]
    assert len(r) == 1, variant
    return r.iloc[0]
def f(r, did=False):
    if pd.isna(r.est):
        return "n/a", str(r.n), "n/a"
    return f"{r.est:+.3f} (z {r.z:+.2f})", str(r.n), f"{r.p:.3f}"
def esget(lg, tier, v):
    r = es[(es.league == lg) & (es.tier == tier) & (es.variant == v)]
    return r.iloc[0]
lines = ["| Statistic | Original (pass-only) | All plays (P) | Injury-anchored (≥3 / ≥1) | n diag: orig / all / inj≥3 / inj≥1 | p: orig / all / inj≥3 |",
         "|---|---|---|---|---|---|"]
def row(name, o, a, i3=None, i1=None):
    oe, on, op = f(o); ae, an, ap = f(a)
    if i3 is not None:
        ie = f"{i3.est:+.3f} / {i1.est:+.3f}" if pd.notna(i3.est) else f"n/a / {i1.est:+.3f}"
        inn = f"{int(i3.n)} / {int(i1.n)}"; ip = f"{i3.p:.3f}" if pd.notna(i3.p) else "n/a"
    else:
        ie, inn, ip = "n/a", "–", "–"
    lines.append(f"| {name} | {oe} | {ae} | {ie} | {on} / {an} / {inn} | {op} / {ap} / {ip} |")
row("NFL S3 DIAG−STAY (EPA/play)", get(n, "S3 frozen pass-only"), get(n, "S3 all-plays violent=P"),
    esget("NFL", "strict W-1", "injury-anchored min3"), esget("NFL", "strict W-1", "injury-anchored min1"))
row("NFL lower-body LOWER−STAY", get(n, "lower-body LOWER-STAY frozen (strict W-1)"), get(n, "LOWER-STAY all-plays P"))
row("NFL DIAG−LOWER", get(n, "DIAG-LOWER frozen (strict W-1)"), get(n, "DIAG-LOWER all-plays P"))
row("NFL S4 removal DiD, diagnosed", get(n, "S4 diag DiD frozen"), get(n, "S4 diag DiD all-snaps violent=P"))
row("NFL S4-null all games Q1–3", get(n, "S4-null Q1-3 frozen"), get(n, "S4-null Q1-3 all-snaps violent=P"))
row("NFL DDD diag−undiag", get(n, "DDD diag-undiag frozen"), get(n, "DDD diag-undiag all-snaps P"))
row("CFB C3 DIAG−STAY, broad", get(c, "C3 broad frozen"), get(c, "C3 broad all-plays violent=P"),
    esget("CFB", "broad", "injury-anchored min3"), esget("CFB", "broad", "injury-anchored min1"))
row("CFB C3 DIAG−STAY, strict", get(c, "C3 strict frozen"), get(c, "C3 strict all-plays violent=P"),
    esget("CFB", "strict", "injury-anchored min3"), esget("CFB", "strict", "injury-anchored min1"))
row("CFB C3-FE (season FE), broad", get(c, "C3-FE broad frozen"), get(c, "C3-FE broad all-plays violent=P"))
row("CFB C3-NEG LOWER−STAY", get(c, "C3-NEG frozen"), get(c, "C3-NEG LOWER-STAY all-plays P"))
row("CFB C4 removal DiD, broad", get(c, "C4 broad frozen"), get(c, "C4 broad diag DiD all-snaps violent=P"))
row("CFB C4 removal DiD, strict", get(c, "C4 strict frozen"), get(c, "C4 strict diag DiD all-snaps violent=P"))
row("CFB C4-DDD, broad", get(c, "C4-DDD broad frozen"), get(c, "C4-DDD broad all-snaps violent=P"))
row("CFB C4-NULL all games Q1–3", get(c, "C4-NULL Q1-3 frozen"), get(c, "C4-NULL Q1-3 all-snaps violent=P"))
open(os.path.join(OUT, "x7_table.md"), "w").write("\n".join(lines) + "\n")
print("\n" + "\n".join(lines))
st = json.load(open(os.path.join(OUT, "x5_state.json")))
spend = sum(v["actual_cost"] for k, v in st.items() if k.startswith("batch_"))
print(f"\nAPI spend: ${spend:.4f} (" + ", ".join(f"{k}: ${v['actual_cost']:.4f}" for k, v in st.items() if k.startswith("batch_")) + ")")
