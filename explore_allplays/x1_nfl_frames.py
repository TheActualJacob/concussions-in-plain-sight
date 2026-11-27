#!/usr/bin/env python3
"""x1_nfl_frames.py — EXPLORATORY. Build NFL 2009-2023 all-QB-play frames (PRESPEC §1).

Pass rows = the frozen tables/qb_dropbacks rows (season<=2023), unchanged, so the pass component equals the
pre-registered universe exactly. Scrambles, designed QB runs, kneels and spikes come from the raw nflverse
pbp (2009-2023 files only). Writes out/frames/nfl_perf.parquet, nfl_rem.parquet, nfl_g.parquet."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xcommon import *

# ---------- frozen dropbacks (tables/, filtered to 2009-2023) ----------
db = nfl_guard(pd.read_parquet(os.path.join(TAB, "qb_dropbacks.parquet")))
RAWCOLS = ["game_id", "season", "week", "play_id", "posteam", "defteam", "play_type", "desc", "qtr", "time", "wp",
           "passer_player_id", "rusher_player_id", "receiver_player_id", "qb_kneel", "qb_spike", "qb_scramble",
           "qb_dropback", "pass_attempt", "rush_attempt", "sack", "penalty_type", "penalty_team", "epa", "qb_epa",
           "fumble_forced", "fumbled_1_player_id", "yards_gained"]
pbp = nfl_guard(pd.concat([pd.read_parquet(os.path.join(NFLRAW, f"pbp_{y}.parquet"), columns=RAWCOLS)
                           for y in NFL_SEASONS], ignore_index=True))
pbp["desc"] = pbp["desc"].fillna("")
print(f"frozen dropbacks 2009-2023: {len(db):,} | raw plays: {len(pbp):,} | seasons {pbp.season.min()}-{pbp.season.max()}")

db = db.merge(pbp[["game_id", "play_id", "time", "yards_gained"]], on=["game_id", "play_id"], how="left")
db["kind"] = np.where(db["sack"] == 1, "sack", "pass")
db["violent_frozen"] = db["violent"].astype(int)

# ---------- scrambles / designed runs / kneels / spikes from raw ----------
is_run = (pbp.play_type == "run") & pbp.rusher_player_id.notna()
scr = pbp[is_run & (pbp.qb_scramble == 1)].copy()
des_all = pbp[is_run & (pbp.qb_scramble != 1) & (pbp.qb_kneel != 1)].copy()
kneel = pbp[(pbp.qb_kneel == 1) & pbp.rusher_player_id.notna()].copy()
spike = pbp[(pbp.qb_spike == 1) & pbp.passer_player_id.notna()].copy()

# ---------- QB-season rule (PRESPEC §1.1) ----------
D = pd.concat([db[["passer_player_id", "posteam", "season", "game_id"]].rename(columns={"passer_player_id": "pid"}),
               scr[["rusher_player_id", "posteam", "season", "game_id"]].rename(columns={"rusher_player_id": "pid"})])
Ds = D.groupby(["pid", "posteam", "season"]).size().rename("D")
Rs = des_all.groupby(["rusher_player_id", "posteam", "season"]).size().rename("R")
Rs.index.names = ["pid", "posteam", "season"]
tg = pbp[(pbp.pass_attempt == 1) & pbp.receiver_player_id.notna()]
Ts = tg.groupby(["receiver_player_id", "posteam", "season"]).size().rename("Tg")
Ts.index.names = ["pid", "posteam", "season"]
Dteam = D.groupby(["posteam", "season"]).size().rename("Dteam")
qs = pd.concat([Ds, Rs, Ts], axis=1).fillna(0)
qs = qs[qs.D > 0].reset_index().merge(Dteam.reset_index(), on=["posteam", "season"])
qs["qb_season"] = (qs.D / (qs.D + qs.R + qs.Tg) >= 0.25) | (qs.D / qs.Dteam >= 0.05)
qbseason = set(zip(qs.loc[qs.qb_season, "pid"], qs.loc[qs.qb_season, "posteam"], qs.loc[qs.qb_season, "season"]))
tgq = set((p, t, gm) for p, t, gm, s in zip(D.pid, D.posteam, D.game_id, D.season) if (p, t, s) in qbseason)
print(f"players with >=1 dropback: {len(qs):,} player-team-seasons | QB-seasons: {int(qs.qb_season.sum()):,} "
      f"| dropped (trick passers etc.): {int((~qs.qb_season).sum()):,}")
des = des_all[[(p, t, gm) in tgq for p, t, gm in zip(des_all.rusher_player_id, des_all.posteam, des_all.game_id)]].copy()
print(f"scrambles: {len(scr):,} | designed QB runs: {len(des):,} (of {len(des_all):,} non-scramble, non-kneel runs)")

# ---------- violent definitions on runs (PRESPEC §1.4) ----------
P_RE = "Unnecessary Roughness|Roughing the Passer|Lowering the Head|Horse Collar"
S1_RE = P_RE + "|Personal Foul|Face Mask"
def run_rows(x, kind):
    x = x.copy()
    x["passer_player_id"] = x["rusher_player_id"]
    x["kind"] = kind
    pen = x.penalty_type.fillna("")
    on_def = x.penalty_team == x.defteam
    x["violent_frozen"] = 0
    x["violent_P"] = (pen.str.contains(P_RE, case=False) & on_def).astype(int)
    x["violent_S1"] = (pen.str.contains(S1_RE, case=False) & on_def).astype(int)
    ff = (x.fumble_forced == 1) & (x.fumbled_1_player_id == x.rusher_player_id)
    tfl = x.yards_gained < 0
    x["violent_S2"] = (x["violent_S1"].astype(bool) | ff | tfl).astype(int)
    return x
scr, des = run_rows(scr, "scramble"), run_rows(des, "run")
for c in ("violent_P", "violent_S1", "violent_S2"):
    db[c] = db["violent_frozen"]

KEEP = ["game_id", "season", "week", "play_id", "posteam", "defteam", "passer_player_id", "kind", "qtr", "time", "wp",
        "qb_epa", "desc", "yards_gained", "violent_frozen", "violent_P", "violent_S1", "violent_S2"]
perf = pd.concat([db[KEEP], scr[KEEP], des[KEEP]], ignore_index=True)
perf["is_run"] = perf.kind.isin(["scramble", "run"])
perf = perf.sort_values(["game_id", "play_id"]).reset_index(drop=True)
perf["qb_db_idx"] = perf.groupby(["game_id", "passer_player_id"]).cumcount()
perf["team_db_idx"] = perf.groupby(["game_id", "posteam"]).cumcount()
perf["clock_sec"] = perf["time"].map(clock_to_sec)
perf["violent"] = perf["violent_P"]

def quiet(x, kind, idcol):
    x = x.copy(); x["passer_player_id"] = x[idcol]; x["kind"] = kind
    for c in ("violent_frozen", "violent_P", "violent_S1", "violent_S2"):
        x[c] = 0
    return x[KEEP]
rem = pd.concat([perf[KEEP + ["is_run"]], quiet(kneel, "kneel", "rusher_player_id"), quiet(spike, "spike", "passer_player_id")],
                ignore_index=True)
rem = rem.sort_values(["game_id", "play_id"]).reset_index(drop=True)
rem["team_db_idx"] = rem.groupby(["game_id", "posteam"]).cumcount()
rem["qb_db_idx"] = rem.groupby(["game_id", "passer_player_id"]).cumcount()
rem["violent"] = rem["violent_P"]

# ---------- QB-games with labels ----------
strict, low = nfl_strict_set(), lower_body_strict_set()
g = rem.drop_duplicates(["game_id", "passer_player_id"])[["game_id", "season", "week", "posteam", "passer_player_id"]].copy()
k = list(zip(g.passer_player_id, g.season, g.week))
g["diag"] = [int(x in strict) for x in k]
g["lower"] = [int((x in low) and (x not in strict)) for x in k]
assert perf.season.max() <= 2023 and rem.season.max() <= 2023 and g.season.max() <= 2023

perf.to_parquet(os.path.join(FRAMES, "nfl_perf.parquet"))
rem.to_parquet(os.path.join(FRAMES, "nfl_rem.parquet"))
g.to_parquet(os.path.join(FRAMES, "nfl_g.parquet"))
dropbacks = perf[~perf.is_run]
print(f"perf rows {len(perf):,} (dropbacks {len(dropbacks):,} = frozen {len(db):,}; scrambles {int((perf.kind=='scramble').sum()):,}; "
      f"designed runs {int((perf.kind=='run').sum()):,}) | removal rows {len(rem):,} (+{len(kneel):,} kneels, +{len(spike):,} spikes)")
for c in ("violent_frozen", "violent_P", "violent_S1", "violent_S2"):
    print(f"  {c:15s} events: {int(perf[c].sum()):,} (on runs {int(perf.loc[perf.is_run, c].sum()):,})")
print(f"QB-games: {len(g):,} | diag {int(g.diag.sum())} | lower {int(g.lower.sum())}")
