#!/usr/bin/env python3
"""A4 (Task 1d): S1 re-check. Rebuild "QB's last snap" from EVERY offensive play on
which a QB is identifiable, not just dropbacks:
  passer (incl. scrambles via passer_id), rusher (sneaks, designed runs, kneels),
  spikes, and nullified/no_play plays where the QB's 'jersey-F.Last' tag is the
  snap-taker in the description.
Team QBs = anyone identified as passer/scrambler/kneeler/spiker for that team in
that game. Handoffs to RBs don't reveal the QB and are neutral.
exited_v2 = >=2 QB-identified team snaps by another QB after this QB's last
identified snap (same >=2 rule as prereg, but counting all identifiable snaps).
exited_part (2016-2023 only) = QB absent from offense_players on >=2 of the
team's offensive snaps after his last on-field snap (nflverse participation).
'at QB' substitution notes ('8-D.Jones at QB.', 'Ryan Mallett in at QB') identify the
snap-taker on that play AND carry forward to later team snaps on which no QB is
otherwise identifiable (handoffs), until another QB is identified."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

db, g, qb_ep = load_tables()
d = diag_games(g, qb_ep)
pbp = load_raw_pbp(RAWCOLS)
pbp["desc"] = pbp["desc"].fillna("")
OFF = {"pass", "run", "qb_kneel", "qb_spike", "no_play"}

def snap_qbs(p, team_qbs):
    """set of team-QB ids identifiable as taking the snap on play p."""
    ids = set()
    for c in ("passer_id", "passer_player_id"):
        if pd.notna(getattr(p, c)):
            ids.add(getattr(p, c))
    if pd.notna(p.rusher_id) and p.rusher_id in team_qbs:
        ids.add(p.rusher_id)
    if p.qb_kneel == 1 and pd.notna(p.rusher_player_id):
        ids.add(p.rusher_player_id)
    for qid, tag in team_qbs.items():
        if tag and re.search(rf"(?:^|\) |\. ){re.escape(tag)} (pass|sacked|scrambles|kneels|spiked|up the middle|left|right|FUMBLES|Aborted)", p.desc):
            ids.add(qid)
    return ids & set(team_qbs)

def build_team_qbs(gp, team):
    off = gp[gp["posteam"] == team]
    ids = set(off["passer_id"].dropna()) | set(off["passer_player_id"].dropna())
    ids |= set(off.loc[off["qb_kneel"] == 1, "rusher_player_id"].dropna())
    tags = {}
    for qid in ids:
        rows = off[(off["passer_id"] == qid) | (off["rusher_id"] == qid) | (off["passer_player_id"] == qid)]
        nm = (rows["passer"].dropna().tolist() + rows["rusher"].dropna().tolist() + [None])[0]
        jn = (rows["passer_jersey_number"].dropna().tolist() + rows["rusher_jersey_number"].dropna().tolist() + [None])[0]
        tags[qid] = f"{int(jn)}-{nm}" if (nm and jn is not None) else None
    return tags

part = {}
for y in range(2016, 2024):
    pp = pd.read_parquet(os.path.join(RAW, f"participation_{y}.parquet"),
                         columns=["nflverse_game_id", "play_id", "possession_team", "offense_players", "n_offense"])
    part[y] = pp

rows, detail = [], []
for gi in d.itertuples():
    gp = pbp[pbp["game_id"] == gi.game_id].sort_values("play_id")
    team, qb = gi.posteam, gi.passer_player_id
    tq = build_team_qbs(gp, team)
    off = gp[(gp["posteam"] == team) & gp["play_type"].isin(OFF)]
    seq, carry = [], None
    qb_tag = tq.get(qb) or ""
    qb_last = str(gi.passer_player_name).split(".", 1)[1]
    for p in off.itertuples():
        ids = snap_qbs(p, tq)
        sub = re.search(r"([#\w\.\-' ]{2,40}?) (?:in )?at (?:QB|quarterback)\b", p.desc)
        if sub:
            named = sub.group(1)
            carry = qb if (qb_last in named) else "OTHER_QB"
            if carry == "OTHER_QB":
                ids = (ids - {qb}) | {"OTHER_QB"}
            else:
                ids = ids | {qb}
        elif ids:
            carry = None                      # explicit identification resets the carry
        elif carry is not None:
            ids = {carry}
        if ids:
            seq.append((p.play_id, p.qtr, p.time, p.play_type, ids, p.desc[:140]))
    qi = [i for i, s in enumerate(seq) if qb in s[4]]
    last = qi[-1] if qi else -1
    after_other = [s for s in seq[last + 1:] if qb not in s[4]]
    exited_v2 = int(len(after_other) >= 2)
    # participation
    exited_part, part_after, part_note = np.nan, np.nan, ""
    if gi.season >= 2016:
        pp = part[gi.season]
        pp = pp[(pp["nflverse_game_id"] == gi.game_id) & (pp["possession_team"] == team) & (pp["n_offense"] > 0)]
        pp = pp.merge(gp[["play_id", "play_type"]], on="play_id", how="left")
        pp = pp[pp["play_type"].isin(OFF - {"no_play"})].sort_values("play_id")
        on = pp["offense_players"].fillna("").str.contains(qb, regex=False).values
        if on.any() and len(pp):
            lastp = np.flatnonzero(on)[-1]
            part_after = int(len(pp) - 1 - lastp)
            exited_part = int(part_after >= 2)
        else:
            part_note = "QB not found in participation"
    rows.append(dict(season=gi.season, week=gi.week, game_id=gi.game_id, qb=gi.passer_player_name, team=team,
                     exited_v1=int(gi.exited), exited_v2=exited_v2,
                     v2_snaps_by_other_qb_after=len(after_other), qb_identified_snaps=len(qi),
                     exited_part=exited_part, part_offsnaps_after_last=part_after, part_note=part_note,
                     qb_last_snap=(f"Q{int(seq[last][1])} {seq[last][2]} {seq[last][3]}" if qi else ""),
                     other_qbs_after=",".join(sorted({tq.get(i) or i for s in after_other for i in s[4]}))))
r = pd.DataFrame(rows)
r.to_csv(os.path.join(OUT, "a4_exit_allsnaps_dev.csv"), index=False)

print("=== A4: S1 exit detection from all identifiable QB snaps, DEV 2009-2023 ===")
n = len(r)
print(f"diagnosed QB-games: {n}")
print(f"S1 v1 (dropbacks only, prereg): finished {int((r.exited_v1==0).sum())}/{n} ({(r.exited_v1==0).mean():.1%})")
print(f"S1 v2 (all identifiable snaps): finished {int((r.exited_v2==0).sum())}/{n} ({(r.exited_v2==0).mean():.1%})")
rp = r[r.exited_part.notna()]
print(f"\n2016-2023 subset (participation available): {len(rp)} games")
print(f"  finished v1 {int((rp.exited_v1==0).sum())} | v2 {int((rp.exited_v2==0).sum())} | participation {int((rp.exited_part==0).sum())}")
print("  v2 vs participation agreement:", int((rp.exited_v2 == rp.exited_part).sum()), "/", len(rp))
print("  v1 vs participation agreement:", int((rp.exited_v1 == rp.exited_part).sum()), "/", len(rp))
ch = r[(r.exited_v1 != r.exited_v2) | (r.exited_part.notna() & (r.exited_part != r.exited_v1))]
print(f"\ngames whose label changes (v1 vs v2 or participation): {len(ch)}")
print(ch[["season", "week", "game_id", "qb", "exited_v1", "exited_v2", "v2_snaps_by_other_qb_after",
          "exited_part", "part_offsnaps_after_last", "qb_last_snap", "other_qbs_after"]].to_string(index=False))
t = r[r.game_id == "2022_04_CHI_NYG"]
print(f"\nT.Taylor 2022 W4 check: exited_v1={int(t.exited_v1.iloc[0])} exited_v2={int(t.exited_v2.iloc[0])} "
      f"exited_part={t.exited_part.iloc[0]} -> {'FLIPS to exited' if t.exited_v2.iloc[0]==1 else 'does NOT flip'}")
print("\nfinished games under v1, detail:")
print(r[r.exited_v1 == 0][["game_id", "qb", "exited_v2", "v2_snaps_by_other_qb_after", "exited_part",
                            "part_offsnaps_after_last", "qb_last_snap", "other_qbs_after"]].to_string(index=False))
print("\nsaved audit/out/a4_exit_allsnaps_dev.csv")
