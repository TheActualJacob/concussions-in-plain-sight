#!/usr/bin/env python3
"""B1: S4, S3 and finishing under the broader-screen label sets (explore_bigscreen/RULE.md). DEV 2009-2023 ONLY.

Builds on explore_headlabels (hcommon.Ctx, same S4/S3 definitions as h3_s4.py / h4_s3.py) and adds:
  (d)        (b+fixes) + screen CONCUSSION_THIS_GAME + enumeration 'new' CONFIRMED (non-retrospective, QB had a dropback)
  (e)        (c+fixes) + (d) additions + screen UNCLEAR + enumeration 'new' PROBABLE/RETRACTED (non-retrospective)
  (d_listed) (b+fixes) + only those (d) additions that have any injury-report listing in week W+1
Run m1_match_enum.py first. Writes explore_bigscreen/out/b1_*.csv.
Usage: /usr/local/bin/python3 -W ignore explore_bigscreen/b1_recompute.py > explore_bigscreen/out/b1_recompute.txt
"""
import glob
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "explore_headlabels"))
from hcommon import *  # noqa: E402,F401,F403
sys.path.insert(0, os.path.join(ROOT, "audit"))
import common as acommon  # noqa: E402  (lower_body_sets() only; load_tables() NOT used)

OUT = os.path.join(HERE, "out")
C = Ctx(extra_cols=["qb_epa"])
d = C.d
game_key = {(g, q): (q, int(s), int(w)) for g, q, s, w in
            zip(d.game_id, d.passer_player_id, d.season, d.week)}
listed = set(zip(C.inj.gsis_id, C.inj.season.astype(int), C.inj.week.astype(int)))

# ---- additions
news = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(os.path.join(HERE, "news", "news_batch*.csv")))])
assert len(news) == 174 and not news.duplicated(["game_id", "gsis_id"]).any()
m1 = pd.read_csv(os.path.join(OUT, "m1_enum_matched.csv"))
enum_new = m1[m1.status == "new"].copy()
# retrospective reports never join (d)
enum_new["retro"] = enum_new.how_reported.fillna("").str.contains("retrospect|years later|later said", case=False)


def keys_of(df):
    out = set()
    for g, q in zip(df.game_id, df.gsis_id):
        k = game_key.get((g, q))
        assert k is not None, (g, q)
        out.add(k)
    return out


scr_c = keys_of(news[news.label_class == "CONCUSSION_THIS_GAME"])
scr_u = keys_of(news[news.label_class == "UNCLEAR"])
en_c = keys_of(enum_new[(enum_new.confidence == "CONFIRMED") & ~enum_new.retro])
en_p = keys_of(enum_new[enum_new.confidence.isin(["PROBABLE", "RETRACTED"]) & ~enum_new.retro])
add_d = scr_c | en_c
add_d_listed = {k for k in add_d if (k[0], k[1], k[2] + 1) in listed}
S = dict(a=C.sets["a"], b_fixes=C.sets["b_fixes"], d=C.sets["b_fixes"] | add_d,
         e=C.sets["c_fixes"] | add_d | scr_u | en_p, d_listed=C.sets["b_fixes"] | add_d_listed)
LBL = {"a": "(a) paper labels", "b_fixes": "(b+fixes) Head check", "d": "(d) + screen + enumeration (primary)",
       "e": "(e) + unclear/probable", "d_listed": "(d-listed) additions with a next-week listing only"}
print("additions to (b+fixes):")
for k in sorted(add_d | scr_u | en_p, key=lambda x: (x[1], x[2])):
    gid, team = C.game_of(k)
    src = ("screen" if k in scr_c | scr_u else "enum") + (":confirmed" if k in add_d else ":unclear/probable")
    print(f"  {gid:18s} {team:4s} {src:24s} next-week listing: {'Y' if (k[0], k[1], k[2] + 1) in listed else 'N'}")
print({s: len(v) for s, v in S.items()})

# ---- S4 (h3_s4.py logic)
CELLS = ["DECIDED-V", "DECIDED-Q", "CLOSE-V", "CLOSE-Q"]
rows = []
print("\n=== S4 (DEV) ===")
for s, ks in S.items():
    x = d[[k in ks for k in zip(d.passer_player_id, d.season, d.week)]]
    for era, sel in (("2009-2023", x.season > 0), ("2009-2012", x.season <= 2012), ("2013-2023", x.season >= 2013)):
        r = sb.did(x[sel], cluster="game_id")
        print(f"[{LBL[s]} | {era}] {sb.fmt(r)}")
        rows.append(dict(set=s, era=era, did=r["did"], p_indep=r["p_indep"], p_game=r["p_cl"], G=r["G"],
                         **{f"n_{c}": r["n"][c] for c in CELLS}, **{f"k_{c}": r["k"][c] for c in CELLS}))
R4 = pd.DataFrame(rows)
R4.to_csv(os.path.join(OUT, "b1_s4.csv"), index=False)
chk = R4[(R4.era == "2009-2023")].set_index("set")
assert round(100 * chk.loc["a", "did"], 1) == 15.5 and round(chk.loc["a", "p_game"], 3) == 0.037

# ---- S3 (h4_s3.py logic)
db = d.sort_values(["game_id", "play_id"]).copy()
db["qb_db_idx"] = db.groupby(["game_id", "passer_player_id"]).cumcount()
low_strict, _ = acommon.lower_body_sets()
rows = []
for (gid, qb), plays in db.groupby(["game_id", "passer_player_id"]):
    viol = plays[plays.violent == 1]
    if not len(viol):
        continue
    ev = viol.iloc[0].qb_db_idx
    pre, post = plays[plays.qb_db_idx < ev].qb_epa, plays[plays.qb_db_idx > ev].qb_epa
    if len(pre) < 3 or len(post) < 3:
        continue
    rows.append(dict(game_id=gid, qb=qb, season=int(plays.season.iloc[0]), week=int(plays.week.iloc[0]),
                     delta=post.mean() - pre.mean()))
base = pd.DataFrame(rows)


def s3(ks, era=None):
    r = base if era is None else base[era(base.season)]
    k = list(zip(r.qb, r.season, r.week))
    g = np.array(["DIAG" if x in ks else ("LOWER" if x in low_strict else "STAY") for x in k])
    out = {}
    for a, b in (("DIAG", "STAY"), ("DIAG", "LOWER")):
        xa, xb = r.delta[g == a].dropna(), r.delta[g == b].dropna()
        dl = xa.mean() - xb.mean()
        z = dl / math.sqrt(xa.var() / len(xa) + xb.var() / len(xb))
        out[f"{a}-{b}"] = (dl, math.erfc(abs(z) / math.sqrt(2)), len(xa))
    return out


print("\n=== S3 (DEV): DIAG-STAY and DIAG-LOWER ===")
rows = []
for s, ks in S.items():
    for era, f in (("2009-2023", None), ("2013-2023", lambda y: y >= 2013)):
        o = s3(ks, f)
        (a1, p1, n1), (a2, p2, _) = o["DIAG-STAY"], o["DIAG-LOWER"]
        print(f"[{LBL[s]} | {era}] DIAG-STAY {a1:+.3f} (p {p1:.4f}, n {n1}) | DIAG-LOWER {a2:+.3f} (p {p2:.3f})")
        rows.append(dict(set=s, era=era, s3=a1, p=p1, n=n1, vs_lower=a2, p_lower=p2))
R3 = pd.DataFrame(rows)
R3.to_csv(os.path.join(OUT, "b1_s3.csv"), index=False)
assert round(R3.set_index(["set", "era"]).loc[("a", "2009-2023"), "s3"], 2) == -0.33

# ---- finishing (news): h5 labels for (b+fixes)/(c+fixes) games, screen/enumeration news for additions
h5 = pd.read_csv(os.path.join(ROOT, "explore_headlabels", "out", "h5_exit_labels.csv"))
fin = {(q, int(s), int(w)): f for q, s, w, f in zip(h5.gsis_id, h5.season, h5.week, h5.news_finished)}
for g, q, f in zip(news.game_id, news.gsis_id, news.news_finished):
    fin.setdefault(game_key[(g, q)], str(f).strip()[:1])
for g, q, f in zip(enum_new.game_id, enum_new.gsis_id, enum_new.finished_game):
    if (g, q) in game_key:
        fin.setdefault(game_key[(g, q)], str(f).strip()[:1])
print("\n=== Finishing (news) ===")
rows = []
for s, ks in S.items():
    v = [fin.get(k, "?") for k in ks]
    print(f"[{LBL[s]}] {v.count('Y')}/{len(v)} finished ({v.count('Y') / len(v):.1%}); unknown {len(v) - v.count('Y') - v.count('N')}")
    rows.append(dict(set=s, n=len(v), finished=v.count("Y"), unknown=len(v) - v.count("Y") - v.count("N")))
pd.DataFrame(rows).to_csv(os.path.join(OUT, "b1_finish.csv"), index=False)
