#!/usr/bin/env python3
"""e4_labels.py — outcome-blind label-refinement counts (concussion side), 2016-2023.
(a) game-day 'evaluation' designations: injury-report strings matched by the frozen 'oncussion' flag that are NOT a
    concussion diagnosis ('gameday concussion protocol evaluation', 'concussion protocol').
    How many HEAD episodes / diagnosed player-games (DEV and SEALED, counts only) rest on them alone?
(b) BYE attribution: extra diagnosed player-games (counts; DEV and SEALED).
(c) listed vs played position: diagnosed player-games whose listed group's natural side != participation side, and
    listed-vs-roster group disagreements (counts).
Counts only. No outcome, no band. Name-bearing rows -> out/private (git-ignored)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ecommon import *

dev, sea = load_split()
fr = []
for y in SEASONS:
    d = pd.read_parquet(os.path.join(RAW, f"injuries_{y}.parquet"))
    d = guard(d)
    fr.append(d)
inj = pd.concat(fr)
F3 = ["report_primary_injury", "report_secondary_injury", "practice_primary_injury"]
s = inj[F3].fillna("")
conc_any = s.apply(lambda c: c.str.contains("oncussion")).any(axis=1)
EVAL_RX = r"evaluation|protocol"
is_eval = s.apply(lambda c: c.str.contains("oncussion") & c.str.contains(EVAL_RX, case=False)).any(axis=1)
is_dx = s.apply(lambda c: c.str.fullmatch(r"\s*Concussion\s*")).any(axis=1)
ev = inj[conc_any & is_eval & ~is_dx][["season", "week", "team", "gsis_id", "position"] + F3].copy()
print(f"injury-report rows flagged by the frozen 'oncussion' rule 2016-23: {int(conc_any.sum())}; "
      f"of which evaluation/protocol-only strings (no plain 'Concussion' in any field): {len(ev)}")

# does the evaluation row start a HEAD episode, and does the episode have any plain-'Concussion' row?
ep = pd.read_parquet(os.path.join(TAB, "injury_episodes.parquet"),
                     columns=["spec", "category", "gsis_id", "season", "start_week", "end_week", "n_weeks",
                              "position", "game_id", "appeared_w1", "superseded_strict"])
ep = guard(ep)
ep = ep[(ep.spec == "primary") & (ep.category == "HEAD")]
rows = []
for r in ev.itertuples():
    e = ep[(ep.gsis_id == r.gsis_id) & (ep.season == r.season) & (ep.start_week <= r.week) & (ep.end_week >= r.week)]
    if not len(e):
        rows.append(dict(season=r.season, week=r.week, starts_episode=False)); continue
    e = e.iloc[0]
    rr = inj[(inj.gsis_id == r.gsis_id) & (inj.season == r.season) & (inj.week >= e.start_week) & (inj.week <= e.end_week)]
    plain = rr[F3].fillna("").apply(lambda c: c.str.fullmatch(r"\s*Concussion\s*")).any(axis=1).any()
    gid = e.game_id if isinstance(e.game_id, str) else None
    rows.append(dict(season=r.season, week=r.week, position=r.position, starts_episode=bool(e.start_week == r.week),
                     episode_weeks=int(e.n_weeks), episode_has_plain_concussion_row=bool(plain),
                     w1_game_split=("DEV" if gid in dev else "SEALED" if gid in sea else "none"),
                     appeared_w1=bool(e.appeared_w1) if e.appeared_w1 == e.appeared_w1 else None,
                     grp=GROUP_OF.get(e.position, "QB/other")))
E = pd.DataFrame(rows)
# is the attributed W-1 player-game an eligible (regular) diagnosed player-game?  (labels only)
pgd = load_pg(dev | sea)
dqa = dq_set(dev)
pgd["elig"] = eligible(pgd, dqa); pgd["reg"] = pgd.elig & is_regular(pgd)
look = {(g, s_, w): (e_, r_) for g, s_, w, e_, r_ in zip(pgd.gsis_id, pgd.season, pgd.week, pgd.elig & pgd.conc, pgd.reg & pgd.conc)}
E["diag_eligible"] = [look.get((g, s_, w - 1), (False, False))[0] for g, s_, w in zip(ev.gsis_id, ev.season, ev.week)]
E["diag_regular"] = [look.get((g, s_, w - 1), (False, False))[1] for g, s_, w in zip(ev.gsis_id, ev.season, ev.week)]
print(E.to_string(index=False))
E.to_csv(os.path.join(OUT, "e4_eval_designations.csv"), index=False)            # no names, no ids
ev.to_csv(os.path.join(PRIV, "e4_eval_designations_ids.csv"), index=False)        # ids -> private

# (b) BYE and (c) side mismatch / listed-vs-roster — counts by split (players only)
out = []
for split, games in (("DEV", dev), ("SEALED", sea)):
    pg = load_pg(games)
    dq = dq_set(games) if split == "DEV" else set()       # DQ lookup reads pbp penalty columns only; DEV only
    if split == "SEALED":
        # identical rule; reads only penalty_type / penalty_player_id (no outcome) of SEALED games, counts only
        for y in SEASONS:
            p = pd.read_parquet(os.path.join(RAW, f"pbp_{y}.parquet"), columns=["game_id", "season", "penalty_type", "penalty_player_id"])
            p = guard(p); p = p[p.game_id.isin(games)]
            m = p.penalty_type.fillna("").str.contains("Disqualification|Ejection", case=False) & p.penalty_player_id.notna()
            dq |= set(zip(p.game_id[m], p.penalty_player_id[m]))
    el = eligible(pg, dq)
    reg = el & is_regular(pg)
    nat = pg.grp.map(SIDE_OF) == pg.part_side
    rgrp = pg.position.map(GROUP_OF).fillna("EXCL")          # weekly-roster coarse group
    for g in G4 + ["POOLED-3", "POOLED-4"]:
        gm = pg.grp.isin(G3) if g == "POOLED-3" else pg.grp.isin(G4) if g == "POOLED-4" else pg.grp == g
        out.append(dict(split=split, group=g,
                        diag_regular_strict=int((reg & pg.conc & gm).sum()),
                        diag_regular_bye_extra=int((reg & pg.concbye & ~pg.conc & gm).sum()),
                        diag_all_strict=int((el & pg.conc & gm).sum()),
                        diag_all_bye_extra=int((el & pg.concbye & ~pg.conc & gm).sum()),
                        diag_regular_offside=int((reg & pg.conc & gm & ~nat).sum()),
                        diag_all_offside=int((el & pg.conc & gm & ~nat).sum()),
                        diag_regular_listed_ne_roster_group=int((reg & pg.conc & gm & (rgrp != pg.grp)).sum()),
                        diag_regular_side_plays=int(np.where(pg.part_side == "O", pg.part_n_off, pg.part_n_def)[
                            (reg & pg.conc & gm & nat).values].sum())))
L = pd.DataFrame(out)
print(L.to_string(index=False))
L.to_csv(os.path.join(OUT, "e4_label_counts.csv"), index=False)
