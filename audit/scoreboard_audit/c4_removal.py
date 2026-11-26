#!/usr/bin/env python3
"""C4: removal-definition checks for S4 (DEV 2009-2023 only).
Play order, end-of-game truncation, temporary removals, halftime, non-QB passers, an on-field validation of
the dropback-based removal flag against NFL participation data (2016-2023), and the 7 violent-DECIDED removals.
Usage: SB_CACHE=<scratch parquet> /usr/local/bin/python3 audit/scoreboard_audit/c4_removal.py > out/c4_removal.txt"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sb_common import *

p = pbp_cached()
inj = load_inj()
keys = strict_keys(episodes(inj, conc_mask(inj)))
d = add_removal(dropbacks(p))
d["band"] = band(d["wp"])
d["diag"] = [int(k in keys) for k in zip(d.passer_player_id, d.season, d.week)]
D = d[d.diag == 1].copy()
base = did(D, cluster="game_id")
print("=== C4: removal definition (DEV) ===")
print("baseline S4:", fmt(base))

# ---------------------------------------------------------------- A. play order
print("\n-- A. ordering: play_id vs order_sequence --")
dd = d.sort_values(["game_id", "posteam", "play_id"])
inv = dd.groupby(["game_id", "posteam"]).order_sequence.apply(lambda s: int((s.diff().dropna() < 0).sum()))
print(f"  team-games with a dropback order inversion (order_sequence decreasing in play_id order): {int((inv > 0).sum())} "
      f"of {len(inv)}; inversions {int(inv.sum())}")
alt = add_removal(dropbacks(p), order_col="order_sequence")
alt["band"] = band(alt["wp"])
alt["diag"] = [int(k in keys) for k in zip(alt.passer_player_id, alt.season, alt.week)]
print("  S4 ordering by order_sequence:", fmt(did(alt[alt.diag == 1], cluster="game_id")))

# ---------------------------------------------------------------- per-row context for diagnosed rows
# later appearances of the QB in the game (any play where he is passer or rusher, incl. scrambles/kneels/runs)
p_sorted = p.sort_values(["game_id", "play_id"])
inv_ids = {}
for c in ("passer_player_id", "rusher_player_id"):
    sub = p_sorted[p_sorted[c].notna()][["game_id", "play_id", c]]
    for gid, pid_, plid in zip(sub.game_id, sub[c], sub.play_id):
        inv_ids.setdefault((gid, pid_), []).append(plid)
last_any = {k: max(v) for k, v in inv_ids.items()}
last_db = d.groupby(["game_id", "passer_player_id"]).play_id.max().to_dict()
D["qb_later_db"] = [int(last_db[(g, q)] > pl) for g, q, pl in zip(D.game_id, D.passer_player_id, D.play_id)]
D["qb_later_any"] = [int(last_any[(g, q)] > pl) for g, q, pl in zip(D.game_id, D.passer_player_id, D.play_id)]
# next two team dropbacks' passers / qtr
d_sorted = d.sort_values(["game_id", "posteam", "play_id"]).reset_index(drop=True)
grp = d_sorted.groupby(["game_id", "posteam"])
for j in (1, 2):
    d_sorted[f"n{j}_id"] = grp.passer_player_id.shift(-j)
    d_sorted[f"n{j}_qtr"] = grp.qtr.shift(-j)
D = D.merge(d_sorted[["game_id", "play_id", "n1_id", "n2_id", "n1_qtr", "n2_qtr"]], on=["game_id", "play_id"])
career = d.groupby("passer_player_id").size()

def cell(x):
    return x.band + "-" + np.where(x.violent == 1, "V", "Q")

X = D[D.band != "MID"].copy()
X["cell"] = cell(X)

# ---------------------------------------------------------------- B. truncation
print("\n-- B. end-of-game truncation (rows with < 2 later team dropbacks are dropped) --")
T = X[X.miss < 0]
print("  truncated diagnosed rows by cell:", T.cell.value_counts().to_dict())
print("  of truncated rows, QB has a later play of any kind (passer/rusher):",
      T.groupby("cell").qb_later_any.sum().to_dict())
for r in T.itertuples():
    print(f"    {r.game_id} {r.cell} qtr {r.qtr} gsr {r.game_seconds_remaining:.0f} wp {r.wp:.3f} n_left {r.n_left} "
          f"QB later dropback {r.qb_later_db} later any {r.qb_later_any}")
# B1: allow 1 following dropback
B1 = X.copy()
one = (B1.miss < 0) & (B1.n_left == 1)
B1.loc[one, "miss"] = (B1.loc[one, "passer_player_id"] != B1.loc[one, "n1_id"]).astype(int)
print("  S4 keeping rows with exactly 1 later dropback (miss = absent from it):", fmt(did(B1, cluster="game_id")))
# B2: rest-of-game removal = QB never identified again on any later play (passer or rusher), require >=1 later team play
B2 = X.copy()
B2["miss"] = 1 - B2["qb_later_any"]
team_last_play = p[p.posteam.notna() & p.play_type.isin(["pass", "run", "no_play", "qb_kneel", "qb_spike"])].groupby(
    ["game_id", "posteam"]).play_id.max().to_dict()
B2.loc[[team_last_play[(g, t)] <= pl for g, t, pl in zip(B2.game_id, B2.posteam, B2.play_id)], "miss"] = -1
print("  S4, removal = QB never again passer/rusher in game (all later team plays):", fmt(did(B2, cluster="game_id")))

# ---------------------------------------------------------------- C/D/E. temporary removals, halftime, non-QB passers
M = X[X.miss == 1].copy()
print("\n-- C. removals (miss==1) by cell, and how many are temporary (QB has a later dropback) --")
print("  removals:", M.cell.value_counts().to_dict())
print("  QB later dropback:", M.groupby("cell").qb_later_db.sum().to_dict(),
      "| QB later any play:", M.groupby("cell").qb_later_any.sum().to_dict())
print("\n-- D. removals where the next team dropback is in a later half (removal spans halftime) --")
half = lambda q: np.where(q <= 2, 1, np.where(q <= 4, 2, 3))
M["cross_half"] = (half(M.n1_qtr) > half(M.qtr)).astype(int)
print("  ", M.groupby("cell").cross_half.sum().to_dict())
print("\n-- E. removals where neither next passer is a regular passer (<=5 career dev dropbacks) --")
M["trick"] = [int(career.get(a, 0) <= 5 and career.get(b, 0) <= 5) for a, b in zip(M.n1_id, M.n2_id)]
print("  ", M.groupby("cell").trick.sum().to_dict())

# ---------------------------------------------------------------- F. participation validation 2016-2023
print("\n-- F. on-field validation with NFL participation data (2016-2023 dev seasons) --")
part = []
for y in range(2016, 2024):
    x = pd.read_parquet(os.path.join(RAW, f"participation_{y}.parquet"),
                        columns=["nflverse_game_id", "play_id", "possession_team", "offense_players"])
    x["season"] = int(y)
    part.append(x)
part = pd.concat(part, ignore_index=True)
assert part.season.max() <= 2023
part = part.rename(columns={"nflverse_game_id": "game_id"})
snaps = p[(p.season >= 2016) & p.play_type.isin(["pass", "run", "qb_kneel", "qb_spike", "no_play"]) & p.posteam.notna()]
snaps = snaps.merge(part[["game_id", "play_id", "offense_players"]], on=["game_id", "play_id"], how="left")
snaps = snaps[snaps.offense_players.fillna("").str.len() > 0]
# drop special-teams no_play rows (punts/kicks nullified): keep no_play only if desc has a pass/run/sack marker
snaps = snaps[(snaps.play_type != "no_play") | snaps.desc.fillna("").str.contains(r" pass | sacked | up the middle| left end| right end| left tackle| right tackle| left guard| right guard|scrambles", regex=True)]
snaps = snaps.sort_values(["game_id", "posteam", "play_id"])
on = {}
for gid, t, pl, op in zip(snaps.game_id, snaps.posteam, snaps.play_id, snaps.offense_players):
    on.setdefault((gid, t), []).append((pl, set(op.split(";"))))
Y = X[(X.season >= 2016)].copy()
pm, n_ok = [], 0
for r in Y.itertuples():
    seq = on.get((r.game_id, r.posteam))
    if not seq:
        pm.append(-2); continue
    later = [s for pl, s in seq if pl > r.play_id]
    if len(later) < 2:
        pm.append(-1); continue
    pm.append(int(r.passer_player_id not in later[0] and r.passer_player_id not in later[1]))
Y["miss_onfield"] = pm
YY = Y[(Y.miss >= 0) & (Y.miss_onfield >= 0)]
print(f"  diagnosed non-MID rows 2016-23 with both flags: {len(YY)}; agreement {(YY.miss == YY.miss_onfield).mean():.3f}")
print("  crosstab dropback-miss (rows) x on-field-miss (cols):")
print(pd.crosstab(YY.miss, YY.miss_onfield).to_string())
print("  by cell, dropback-miss=1 & on-field=0 (false removals):",
      YY[(YY.miss == 1) & (YY.miss_onfield == 0)].cell.value_counts().to_dict())
print("  by cell, dropback-miss=0 & on-field=1:", YY[(YY.miss == 0) & (YY.miss_onfield == 1)].cell.value_counts().to_dict())
r_db = did(YY, cluster="game_id")
r_of = did(YY.assign(miss=YY.miss_onfield), cluster="game_id")
print("  S4 2016-23, dropback removal:", fmt(r_db))
print("  S4 2016-23, on-field removal (absent from next 2 offensive snaps):", fmt(r_of))
for r in YY[YY.miss != YY.miss_onfield].itertuples():
    print(f"    disagree: {r.game_id} {r.cell} qtr {r.qtr} miss_db {r.miss} miss_onfield {r.miss_onfield} "
          f"(QB later passer/rusher in pbp: {r.qb_later_any})")
# (ii) for dropback removals: was the QB on the field for any LATER offensive snap (i.e. not a true exit)?
#      and was he on the field during either of the next two team dropbacks (passer was someone else)?
pl_on = {(gid, pl): s for (gid, t), seq in on.items() for pl, s in seq}
R = Y[Y.miss == 1]
rows = []
for r in R.itertuples():
    seq = on.get((r.game_id, r.posteam), [])
    later_on = any(r.passer_player_id in s for pl, s in seq if pl > r.play_id)
    nxt = d_sorted[(d_sorted.game_id == r.game_id) & (d_sorted.posteam == r.posteam) & (d_sorted.play_id > r.play_id)].head(2)
    on_next_db = any(r.passer_player_id in pl_on.get((r.game_id, pl), set()) for pl in nxt.play_id)
    rows.append((r.cell, int(later_on), int(on_next_db)))
R2 = pd.DataFrame(rows, columns=["cell", "on_field_later", "on_field_next2_dropbacks"])
print("  dropback removals 2016-23 by cell: QB on field for ANY later offensive snap / during next 2 dropbacks:")
print(R2.groupby("cell")[["on_field_later", "on_field_next2_dropbacks"]].agg(["sum", "count"]).to_string())

# ---------------------------------------------------------------- G. the 7 violent-DECIDED removals + cut-off proximity
print("\n-- G. violent DECIDED removals (the 7) --")
V = X[(X.cell == "DECIDED-V") & (X.miss == 1)]
for r in V.itertuples():
    print(f"  {r.game_id} qb {r.passer_player_id} qtr {r.qtr} clock {r.time} wp {r.wp:.4f} score_diff {r.score_differential:+.0f} "
          f"QB later any play {r.qb_later_any}")
print("  exact wp of DECIDED-V removals:", sorted(round(float(w), 4) for w in V.wp))
print("  min |wp-0.5| - 0.35 among them:", round(float(((V.wp - 0.5).abs() - 0.35).min()), 4))

# ---------------------------------------------------------------- H. DECIDED split: leading vs trailing
print("\n-- H. DECIDED cells split by leading (wp>0.85) vs trailing (wp<0.15) --")
for lab, sel in [("leading", X.wp > 0.85), ("trailing", X.wp < 0.15)]:
    s = X[(X.band == "DECIDED") & sel & (X.miss >= 0)]
    print(f"  {lab}: violent {int((s.violent == 1).sum())}/{int(s[s.violent == 1].miss.sum())} removed; "
          f"quiet {int((s.violent == 0).sum())}/{int(s[s.violent == 0].miss.sum())} removed")
    sub = pd.concat([X[(X.band == "CLOSE") & (X.miss >= 0)], s])
    print(f"    S4 using only {lab} DECIDED rows:", fmt(did(sub, cluster="game_id")))
KEEP = ["game_id", "play_id", "season", "week", "posteam", "passer_player_id", "qtr", "game_seconds_remaining", "wp",
        "band", "violent", "sack", "miss", "n_left", "qb_later_db", "qb_later_any", "n1_id", "n2_id"]
D[KEEP].to_csv(os.path.join(OUT, "c4_diag_rows.csv"), index=False)   # ids only: no names, no play descriptions
print("\nsaved out/c4_diag_rows.csv (diagnosed dropbacks with removal context; ids only)")
