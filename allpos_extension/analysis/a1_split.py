#!/usr/bin/env python3
"""a1_split.py — PRESPEC §1 sealed holdout split (game level) and pipeline check 3 (counts).
Writes out/split.csv (game_id, season, split) for every 2013-2023 game in team_plays.
SEALED: counts only (games; diagnosed player-games by group). No outcome is computed anywhere here."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acommon import *

tee(os.path.join(OUT, "a1_split.txt"))
tp = pd.read_parquet(os.path.join(TAB, "team_plays.parquet"), columns=["game_id", "season", "season_type"],
                     filters=[("season", ">=", 2013), ("season", "<=", 2023)])
tp = guard(tp, 2013)
g = tp.drop_duplicates("game_id").copy()
g["game_id"] = g.game_id.astype(str)
g["split"] = np.where([sealed(x) for x in g.game_id], "SEALED", "DEV")
g = g.sort_values(["season", "game_id"])[["game_id", "season", "split"]]
g.to_csv(os.path.join(OUT, "split.csv"), index=False)
print("games by season x split:")
ct = g.pivot_table(index="season", columns="split", values="game_id", aggfunc="count")
print(ct.to_string()); print("total", g.split.value_counts().to_dict(),
                             f"SEALED share {np.mean(g.split == 'SEALED'):.3f}")

dev, sea = load_split()
pg = load_pg(2016)
dq = dq_set(PLAY_SEASONS)
pg["dq"] = [k in dq for k in zip(pg.game_id, pg.gsis_id)]
pg["split"] = np.where(pg.game_id.isin(sea), "SEALED", np.where(pg.game_id.isin(dev), "DEV", "?"))
assert (pg.split != "?").all()

# diagnosed: on the field per participation, HEAD next week, non-QB, not ST-only
d = pg[pg.conc & pg.in_part]
print(f"\nHEAD player-games on the field (participation) 2016-23, all positions: {len(d)}")
print("  by group (episode position):", d.grp.value_counts().to_dict())
print("  part_side:", d.part_side.value_counts().to_dict())
d = d[d.grp.isin(G4)]
print(f"non-QB non-K/P/LS groups: {len(d)}; part_side ST-only (excluded): {(d.part_side == 'ST').sum()}; own DQ: {d.dq.sum()}")
d = d[d.part_side.isin(["O", "D"]) & ~d.dq]
mism = d[((d.grp.isin(["SKILL", "OL"])) & (d.part_side == "D")) | ((d.grp.isin(["FRONT", "DB"])) & (d.part_side == "O"))]
print(f"group/side mismatch among diagnosed (kept, sequence = part_side): {len(mism)}")

rows = []
for sp in ("DEV", "SEALED"):
    x = d[d.split == sp]
    for cut in (0.65, 0.80, 0.90):
        r = x[is_regular(x, cut)]
        for gname in G4 + ["POOLED-3", "POOLED-4"]:
            sel = r if gname == "POOLED-4" else r[r.grp.isin(G3)] if gname == "POOLED-3" else r[r.grp == gname]
            rows.append(dict(split=sp, cut=cut, group=gname, diagnosed_regulars=len(sel)))
    for gname in G4:
        rows.append(dict(split=sp, cut="all", group=gname, diagnosed_regulars=int((x.grp == gname).sum())))
    rows.append(dict(split=sp, cut="all", group="POOLED-4", diagnosed_regulars=len(x)))
    rows.append(dict(split=sp, cut="games", group="ALL", diagnosed_regulars=int((g.split == sp)[g.season >= 2016].sum())))
cnt = pd.DataFrame(rows)
cnt.to_csv(os.path.join(OUT, "a1_counts.csv"), index=False)
print("\nCOUNTS (diagnosed player-games; 'all' = every on-field diagnosed, cut = regulars):")
print(cnt.pivot_table(index=["group"], columns=["split", "cut"], values="diagnosed_regulars", aggfunc="first").to_string())

# undiagnosed regulars (DEV only, counts)
u = pg[(pg.split == "DEV") & pg.uninj & pg.in_part & pg.part_side.isin(["O", "D"]) & ~pg.dq & pg.grp.isin(G4)]
u = u[is_regular(u)]
print("\nDEV undiagnosed regular player-games by group:", u.grp.value_counts().to_dict())
nh = pg[(pg.split == "DEV") & pg.nonhead_any & pg.in_part & pg.part_side.isin(["O", "D"]) & ~pg.dq & pg.grp.isin(G4)]
nh = nh[is_regular(nh)]
print("DEV ALL-NON-HEAD (anyfield) regular player-games by group:", nh.grp.value_counts().to_dict())
ep = pd.read_parquet(os.path.join(TAB, "injury_episodes.parquet"),
                     columns=["spec", "category", "season", "game_id", "appeared_w1", "position"])
ep = ep[(ep.spec == "anyfield") & (ep.category == "HEAD") & ep.season.between(2016, 2023)]
print(f"HEAD episodes 2016-23 with a W-1 team game the player did not appear in (excluded): "
      f"{int((ep.game_id.notna() & ~ep.appeared_w1.fillna(False).astype(bool)).sum())}")
