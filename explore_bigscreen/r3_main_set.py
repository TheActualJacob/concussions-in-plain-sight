#!/usr/bin/env python3
"""R3: the other findings under the main set (m), next to (a), (b+fixes), (d) (RULE_S3_ROBUSTNESS.md). DEV 2009-2023 ONLY.
  S4  diagnosed-game DiD (sb.did, game-clustered p), 2009-2023 / 2009-2012 / 2013-2023
  S1  finishing, news label (h5_exit_labels.csv for (b+fixes) games; screen / enumeration news for added games)
  S2  injury notes: pre-registered search ('TEAM-##-F.Last was injured' on the QB's own dropbacks) and the
      every-play search (audit/a3 P1-P4, ported to raw pbp because a3 reads tables/)
Usage: /usr/local/bin/python3 -W ignore explore_bigscreen/r3_main_set.py > explore_bigscreen/out/r3_main_set.txt
Writes out/r3_s4.csv, out/r3_notes_by_game.csv (game_id, gsis_id, flags; no names), out/r3_summary.csv.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r0_common as rc  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sb = rc.sb
B = rc.build(extra_cols=("qb_epa", "passer_jersey_number", "rusher_player_id"), with_removal=True)
C, S, d = B["C"], B["S"], B["d"]
rc.hc.assert_dev(d)
SETS = ["a", "b_fixes", "m", "d", "d_fix"]
CELLS = ["DECIDED-V", "DECIDED-Q", "CLOSE-V", "CLOSE-Q"]

# ------------------------------------------------------------------ S4
print("=== S4 (DEV): diagnosed-game DiD; p plays-independent / game-clustered; cells n/k ===")
rows = []
for s in SETS:
    x = d[[k in S[s] for k in zip(d.passer_player_id, d.season, d.week)]]
    for era, sel in (("2009-2023", x.season > 0), ("2009-2012", x.season <= 2012), ("2013-2023", x.season >= 2013)):
        r = sb.did(x[sel], cluster="game_id")
        print(f"[{rc.LBL[s]} | {era}] {sb.fmt(r)} | 95% CI (game-cl) {100 * (r['did'] - 1.96 * r['se_cl']):+.1f} "
              f"to {100 * (r['did'] + 1.96 * r['se_cl']):+.1f} pp")
        rows.append(dict(set=s, era=era, did=r["did"], p_indep=r["p_indep"], p_game=r["p_cl"], G=r["G"],
                         **{f"n_{c}": r["n"][c] for c in CELLS}, **{f"k_{c}": r["k"][c] for c in CELLS}))
R4 = pd.DataFrame(rows)
R4.to_csv(os.path.join(rc.OUT, "r3_s4.csv"), index=False)
b1 = pd.read_csv(os.path.join(rc.OUT, "b1_s4.csv")).set_index(["set", "era"])
for s in ("a", "b_fixes", "d"):
    for era in ("2009-2023", "2009-2012", "2013-2023"):
        a = R4.set_index(["set", "era"]).loc[(s, era)]
        assert abs(a.did - b1.loc[(s, era), "did"]) < 1e-12 and abs(a.p_game - b1.loc[(s, era), "p_game"]) < 1e-12
print("reproduction check vs b1_s4.csv for (a), (b+fixes), (d): OK\n")

# ------------------------------------------------------------------ S1 finishing (news), as b1_recompute.py
h5 = pd.read_csv(os.path.join(rc.ROOT, "explore_headlabels", "out", "h5_exit_labels.csv"))
fin = {(q, int(s), int(w)): f for q, s, w, f in zip(h5.gsis_id, h5.season, h5.week, h5.news_finished)}
gk = B["game_key"]
for g, q, f in zip(B["news"].game_id, B["news"].gsis_id, B["news"].news_finished):
    fin.setdefault(gk[(g, q)], str(f).strip()[:1])
for g, q, f in zip(B["enum_new"].game_id, B["enum_new"].gsis_id, B["enum_new"].finished_game):
    if (g, q) in gk:
        fin.setdefault(gk[(g, q)], str(f).strip()[:1])

# ------------------------------------------------------------------ S2 injury notes
PAT = re.compile(r"([A-Z]{2,3})-(\d+)-([A-Z]\.[A-Za-z'\-\. ]+?) was injured")   # audit/common.PAT = prereg regex
allkeys = set().union(*[S[s] for s in SETS])
p = C.p.copy()
p["desc"] = p["desc"].fillna("")
names = (d.groupby(["passer_player_id", "season", "week"]).passer_player_name
         .agg(lambda v: v.dropna().mode().iloc[0] if v.notna().any() else "").to_dict())
full = C.inj.dropna(subset=["gsis_id"]).drop_duplicates("gsis_id").set_index("gsis_id").full_name.to_dict()
note_rows = []
for k in sorted(allkeys, key=lambda x: (x[1], x[2])):
    gid, team = C.game_of(k)
    fl = str(names.get(k, ""))
    assert "." in fl, (gid, k)
    initial, last = fl.split(".")[0], fl.split(".", 1)[1]
    fn = full.get(k[0], "")
    gp = p[p.game_id == gid].sort_values("play_id")
    own = d[(d.game_id == gid) & (d.passer_player_id == k[0])]
    v1 = any(m.group(3).strip().lower() == fl.lower() for s_ in own.desc.fillna("") for m in PAT.finditer(s_))
    jer = gp.loc[gp.passer_player_id == k[0], "passer_jersey_number"].dropna()
    jer = str(int(jer.mode().iloc[0])) if len(jer) else None
    v2 = False
    for s_ in gp.desc:
        if "njur" not in s_:
            continue
        hit = any(m.group(3).strip().lower() == fl.lower() for m in PAT.finditer(s_))                       # P1
        if not hit:
            for m in re.finditer(rf"\b{re.escape(last)}\b", s_):                                             # P2
                pre = s_[max(0, m.start() - 2):m.start()]
                if re.fullmatch(r"[A-Z]\.", pre) and pre[0] != initial:
                    continue
                if re.search(r"injur", s_[m.end():m.end() + 40], re.I):
                    hit = True
                break
        if not hit and fn and re.search(rf"{re.escape(fn)}.{{0,40}}injur", s_, re.I):                       # P3
            hit = True
        if not hit and jer:                                                                                  # P4
            for m in re.finditer(rf"#\s?{jer}\b", s_):
                win = s_[max(0, m.start() - 60):m.end() + 60]
                if re.search(r"injur", win, re.I) and (re.search(rf"\b{team}\b", win) or last in win):
                    hit = True
                    break
        if hit:
            v2 = True
            break
    note_rows.append(dict(game_id=gid, gsis_id=k[0], season=k[1], week=k[2], team=team,
                          note_own_dropbacks=int(v1), note_any_play=int(v2), news_finished=fin.get(k, "?"),
                          **{f"in_{s}": int(k in S[s]) for s in SETS}))
N = pd.DataFrame(note_rows)
N.to_csv(os.path.join(rc.OUT, "r3_notes_by_game.csv"), index=False)

# reproduction of audit/a3 for (a): 59/80 no own-dropback note, 44/80 no note on any play, 0 of 17 finishers noted
Na = N[N.in_a == 1]
assert len(Na) == 80
print(f"(a) reproduction vs audit/a3: no own-dropback note {int((Na.note_own_dropbacks == 0).sum())}/80 (a3: 59), "
      f"no note on any play {int((Na.note_any_play == 0).sum())}/80 (a3: 44), "
      f"news finishers with any note {int(Na[Na.news_finished == 'Y'].note_any_play.sum())} (a3: 0)")
assert int((Na.note_own_dropbacks == 0).sum()) == 59 and int((Na.note_any_play == 0).sum()) == 44
assert int(Na[Na.news_finished == "Y"].note_any_play.sum()) == 0

print("\n=== S1 finishing and S2 injury notes (DEV) ===")
summ = []
for s in SETS:
    x = N[N[f"in_{s}"] == 1]
    n, fy = len(x), int((x.news_finished == "Y").sum())
    unk = int((~x.news_finished.isin(["Y", "N"])).sum())
    f = x[x.news_finished == "Y"]
    era = {e: x[sel] for e, sel in (("2009-2012", x.season <= 2012), ("2013-2023", x.season >= 2013))}
    print(f"[{rc.LBL[s]}] n {n} | finished (news) {fy}/{n} ({fy / n:.1%}), unknown {unk} | "
          f"no note on own dropbacks {int((x.note_own_dropbacks == 0).sum())}/{n} ({(x.note_own_dropbacks == 0).mean():.1%}) | "
          f"no note on any play {int((x.note_any_play == 0).sum())}/{n} ({(x.note_any_play == 0).mean():.1%}) | "
          f"finishers with a note: own dropbacks {int(f.note_own_dropbacks.sum())}, any play {int(f.note_any_play.sum())} of {len(f)}")
    for e, xe in era.items():
        print(f"      {e}: finished {int((xe.news_finished == 'Y').sum())}/{len(xe)}; "
              f"no note on any play {int((xe.note_any_play == 0).sum())}/{len(xe)}")
    ex = x[x.news_finished == "N"]
    print(f"      exits with no note on any play: {int((ex.note_any_play == 0).sum())}/{len(ex)}")
    summ.append(dict(set=s, n=n, finished=fy, unknown=unk, no_note_own=int((x.note_own_dropbacks == 0).sum()),
                     no_note_any=int((x.note_any_play == 0).sum()), finishers_noted_any=int(f.note_any_play.sum()),
                     exits=len(ex), exits_no_note_any=int((ex.note_any_play == 0).sum())))
pd.DataFrame(summ).to_csv(os.path.join(rc.OUT, "r3_summary.csv"), index=False)
b1f = pd.read_csv(os.path.join(rc.OUT, "b1_finish.csv")).set_index("set")
for s in ("a", "b_fixes", "d"):
    assert b1f.loc[s, "finished"] == pd.DataFrame(summ).set_index("set").loc[s, "finished"]
print("reproduction check vs b1_finish.csv: OK")
print("\nGames whose labels differ from (a), with finish and note flags:")
print(N[(N.in_a == 0) | (N.in_m == 0)][["game_id", "team", "news_finished", "note_own_dropbacks", "note_any_play",
                                         "in_a", "in_b_fixes", "in_m", "in_d"]].to_string(index=False))

# ------------------------------------------------------------------ news: recognised in game (exits), when identified (finishers)
# sources: audit/out/manual_audit_dev.csv (the 80), explore_headlabels/news/news_head15.csv + news_bye2.csv,
# explore_bigscreen/news (screen) and out/m1_enum_matched.csv (enumeration). Names are never written.
print("\n=== News: injury recognised in game (exits) and when the concussion was identified (finishers) ===")
src = []
ma = pd.read_csv(os.path.join(rc.ROOT, "audit", "out", "manual_audit_dev.csv"), dtype=str)
src.append(ma[["game_id", "team", "news_injury_reported_in_game", "news_when_identified"]])
for f in ("news_head15.csv", "news_bye2.csv"):
    x = pd.read_csv(os.path.join(rc.ROOT, "explore_headlabels", "news", f), dtype=str)
    src.append(x[["game_id", "team", "news_injury_reported_in_game", "news_when_identified"]])
x = B["news"].rename(columns={"posteam": "team"})
src.append(x[["game_id", "team", "news_injury_reported_in_game", "news_when_identified"]].astype(str))
NW = pd.concat(src).drop_duplicates(["game_id", "team"], keep="first")


def when_cat(s):
    s = str(s).lower()
    for c in ("in-game", "postgame", "next day", "later in week"):
        if s.startswith(c):
            return c
    return "other/unknown"


NN = N.merge(NW, on=["game_id", "team"], how="left")
for s in SETS:
    x = NN[NN[f"in_{s}"] == 1]
    ex, fi = x[x.news_finished == "N"], x[x.news_finished == "Y"]
    print(f"[{rc.LBL[s]}] exits {len(ex)}: recognised in game (news) {int((ex.news_injury_reported_in_game == 'Y').sum())}, "
          f"not {int((ex.news_injury_reported_in_game == 'N').sum())}, unknown/missing "
          f"{int((~ex.news_injury_reported_in_game.isin(['Y', 'N'])).sum())} | finishers {len(fi)}: recognised in game "
          f"{int((fi.news_injury_reported_in_game == 'Y').sum())}; identified "
          f"{fi.news_when_identified.map(when_cat).value_counts().to_dict()}")
