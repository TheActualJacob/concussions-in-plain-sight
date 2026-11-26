#!/usr/bin/env python3
"""A3 (Task 1b): S2 re-check. For each DEV diagnosed QB-game, search EVERY play in
the game (all play types, both teams) for an injury note naming the QB.
Match types:
  P1  'TEAM-##-F.Last was injured' (the prereg regex), any play
  P2  QB last name followed by 'injur' within 40 chars (no conflicting first initial)
  P3  QB full name followed by 'injur' within 40 chars
  P4  '#<jersey>' within 60 chars of 'injur' with the QB's team code or last name nearby
  P5  'at QB' / 'at quarterback' substitution note on the QB's team's plays (reported
      separately: says the QB was replaced, not that he was injured)
mention_v1 = prereg method (P1 on the QB's own dropbacks only)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

db, g, qb_ep = load_tables()
d = diag_games(g, qb_ep)
pbp = load_raw_pbp(RAWCOLS)
pbp = pbp[pbp["game_id"].isin(set(d["game_id"]))].copy()
pbp["desc"] = pbp["desc"].fillna("")

def mention_v1(gi):
    plays = db[(db["game_id"] == gi.game_id) & (db["passer_player_id"] == gi.passer_player_id)]
    return any(m.group(3).strip().lower() == str(gi.passer_player_name).lower()
               for s in plays["desc"].fillna("") for m in PAT.finditer(s))

rows, matches = [], []
for gi in d.itertuples():
    gp = pbp[pbp["game_id"] == gi.game_id].sort_values("play_id")
    team = gi.posteam
    fl = str(gi.passer_player_name)                      # e.g. 'A.Rodgers'
    initial, last = fl.split(".")[0], fl.split(".", 1)[1]
    full = gi.full_name
    jer = gp.loc[gp["passer_player_id"] == gi.passer_player_id, "passer_jersey_number"].dropna()
    jer = str(int(jer.mode().iloc[0])) if len(jer) else None
    if jer is None:
        mm = re.search(rf"(\d+)-{re.escape(fl)}\b", " ".join(gp["desc"]))
        jer = mm.group(1) if mm else None
    found = []
    for p in gp.itertuples():
        s = p.desc
        if "njur" not in s and "at QB" not in s and "at quarterback" not in s.lower():
            continue
        hit = []
        for m in PAT.finditer(s):
            if m.group(3).strip().lower() == fl.lower():
                hit.append("P1")
        for m in re.finditer(rf"\b{re.escape(last)}\b", s):
            pre = s[max(0, m.start() - 2):m.start()]
            if re.fullmatch(r"[A-Z]\.", pre) and pre[0] != initial:
                continue                                   # another player, e.g. M.Smith
            if re.search(r"injur", s[m.end():m.end() + 40], re.I):
                hit.append("P2"); break
        if full and re.search(rf"{re.escape(full)}.{{0,40}}injur", s, re.I):
            hit.append("P3")
        if jer:
            for m in re.finditer(rf"#\s?{jer}\b", s):
                win = s[max(0, m.start() - 60):m.end() + 60]
                if re.search(r"injur", win, re.I) and (re.search(rf"\b{team}\b", win) or last in win):
                    hit.append("P4"); break
        if p.posteam == team and re.search(r"\bat (QB|quarterback)\b", s, re.I):
            hit.append("P5")
        if hit:
            found.append(dict(game_id=gi.game_id, qb=fl, play_id=p.play_id, qtr=p.qtr, time=p.time,
                              play_type=p.play_type, offense=p.posteam,
                              qb_is_passer=int(p.passer_id == gi.passer_player_id),
                              qb_is_rusher=int(p.rusher_id == gi.passer_player_id),
                              match="+".join(sorted(set(hit))), desc=s[:300]))
    matches += found
    strict = [f for f in found if set(f["match"].split("+")) & {"P1", "P2", "P3", "P4"}]
    rows.append(dict(season=gi.season, week=gi.week, game_id=gi.game_id, qb=fl, team=team, jersey=jer,
                     exited_v1=int(gi.exited), mention_v1=int(mention_v1(gi)),
                     mention_v2=int(bool(strict)),
                     mention_v2_or_sub=int(bool(found)),
                     first_mention_play_type=(strict[0]["play_type"] if strict else ""),
                     first_mention_qtr=(strict[0]["qtr"] if strict else np.nan),
                     match_types="|".join(sorted(set(f["match"] for f in found)))))
r = pd.DataFrame(rows)
M = pd.DataFrame(matches)
r.to_csv(os.path.join(OUT, "a3_mentions_by_game_dev.csv"), index=False)
M.to_csv(os.path.join(OUT, "a3_mention_matches_dev.csv"), index=False)

print("=== A3: S2 full-play-by-play injury-mention search, DEV 2009-2023 ===")
print(f"diagnosed QB-games: {len(r)}  (finished {int((r.exited_v1==0).sum())}, exited {int(r.exited_v1.sum())})")
for col, lab in [("mention_v1", "v1 prereg (QB's own dropbacks, P1 only)"),
                 ("mention_v2", "v2 full game, P1-P4 (names the QB + 'injur')"),
                 ("mention_v2_or_sub", "v2 + 'at QB' substitution notes (P5)")]:
    nm = int((r[col] == 0).sum())
    fin = r[r.exited_v1 == 0]; ex = r[r.exited_v1 == 1]
    print(f"\n{lab}:\n  no mention: {nm}/{len(r)} ({nm/len(r):.1%})"
          f"  | finished games no mention: {int((fin[col]==0).sum())}/{len(fin)}"
          f"  | exited games no mention: {int((ex[col]==0).sum())}/{len(ex)} ({(ex[col]==0).mean():.1%})")
new = r[(r.mention_v2 == 1) & (r.mention_v1 == 0)]
print(f"\ngames gaining a mention under v2: {len(new)}")
if len(M):
    Ms = M[M["match"].str.contains("P1|P2|P3|P4")]
    print("\nplay type of the FIRST strict mention per game:")
    print(r[r.mention_v2 == 1].first_mention_play_type.value_counts().to_string())
    print("\nall strict matches by play type:"); print(Ms.play_type.value_counts().to_string())
    print("\nmatch-type combos (all matches):"); print(M["match"].value_counts().to_string())
    print("\nmatches in games that gained a mention (spot-check):")
    for x in M[M.game_id.isin(new.game_id)].itertuples():
        print(f"  {x.game_id} {x.qb} Q{x.qtr} {x.time} {x.play_type} [{x.match}] {x.desc[:180]}")
    print("\nall matches in FINISHED games (spot-check):")
    fg = set(r[r.exited_v1 == 0].game_id)
    for x in M[M.game_id.isin(fg)].itertuples():
        print(f"  {x.game_id} {x.qb} Q{x.qtr} {x.time} {x.play_type} [{x.match}] {x.desc[:180]}")
print("\nsaved audit/out/a3_mentions_by_game_dev.csv, audit/out/a3_mention_matches_dev.csv")
