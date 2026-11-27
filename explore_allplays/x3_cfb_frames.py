#!/usr/bin/env python3
"""x3_cfb_frames.py — EXPLORATORY. Build CFB 2014-2025 all-QB-play frames (PRESPEC §1).

Dropbacks are rebuilt with the exact cfb_prepare.py logic and verified row-for-row against the hash-frozen
cfb_dropbacks.parquet (read-only). QB rushes and kneels are added from the cached sportsdataverse raw pbp.
Labels come from the frozen cfb_games.parquet (read-only). Writes out/frames/cfb_perf/rem/g.parquet."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xcommon import *

RAW = os.path.join(CFBCACHE, "raw")
COLS = ["season", "game_id", "game_play_number", "pos_team_id", "pass_attempt", "sack", "passer_player_id",
        "passer_player_name", "EPA", "wp_before", "period", "penalty_detail", "penalty_side", "text",
        "rush", "rusher_player_id", "receiver_player_id", "kneel_down", "clock.displayValue", "penalty_team_id",
        "forced_fumble", "fumble_player_id", "yds_rushed", "type.text"]
P_SET = {"Unnecessary Roughness", "Roughing the Passer", "Targeting", "Horse Collar Tackle", "Illegal Helmet Contact"}
S1_SET = P_SET | {"Personal Foul", "Face Mask"}
frozen = pd.read_parquet(os.path.join(CFBCACHE, "cfb_dropbacks.parquet"))   # read-only
CHK = ["game_id", "passer_player_id", "qb_db_idx", "team_db_idx", "violent", "qb_epa", "wp", "qtr"]

perfs, rems, qsum = [], [], []
for y in CFB_SEASONS:
    df = pd.read_parquet(os.path.join(RAW, f"play_by_play_{y}.parquet"), columns=COLS).sort_values(["game_id", "game_play_number"])
    ng = df.groupby("pos_team_id").game_id.nunique()
    fbs = ng[ng >= 8].index
    # ---- dropbacks: exact cfb_prepare.py logic ----
    db = df[((df.pass_attempt == True) | (df.sack == True)) & df.passer_player_id.notna() & df.pos_team_id.isin(fbs)].copy()
    db["passer_player_id"] = db.passer_player_id.astype("int64")
    main = (db.groupby(["game_id", "passer_player_id", "pos_team_id"]).size().rename("n").reset_index()
              .sort_values("n").drop_duplicates(["game_id", "passer_player_id"], keep="last"))
    db = db.merge(main[["game_id", "passer_player_id", "pos_team_id"]], on=["game_id", "passer_player_id", "pos_team_id"])
    db = db.sort_values(["game_id", "game_play_number"])
    db["violent"] = ((db.sack == True) | db.penalty_detail.eq("Roughing the Passer") |
                     (db.penalty_detail.isin(["Unnecessary Roughness", "Targeting"]) & db.penalty_side.eq("def"))).astype(int)
    db["team_db_idx"] = db.groupby(["game_id", "pos_team_id"]).cumcount()
    db["qb_db_idx"] = db.groupby(["game_id", "passer_player_id"]).cumcount()
    db = db.rename(columns={"pos_team_id": "posteam", "EPA": "qb_epa", "wp_before": "wp", "period": "qtr"})
    dball = db.copy()   # before the EPA/wp filter (used for QB-season counts and team-game QBs)
    db = db[db.qb_epa.notna() & db.wp.notna()]
    fz = frozen[frozen.season == y]
    a, b = db[CHK].reset_index(drop=True), fz[CHK].reset_index(drop=True)
    assert len(a) == len(b), f"{y}: rebuilt dropback count differs from frozen"
    for c in CHK:   # element-wise value equality (NaN == NaN); dtype differences are reported, not fatal
        same = (a[c].values == b[c].values) | (pd.isna(a[c]).values & pd.isna(b[c]).values)
        assert same.all(), f"{y}: column {c} differs from frozen cfb_dropbacks.parquet in {int((~same).sum())} rows"
        if a[c].dtype != b[c].dtype:
            print(f"   note {y}: dtype {c} rebuilt {a[c].dtype} vs frozen {b[c].dtype} (values identical)")
    # ---- QB-season rule ----
    rush_all = df[(df.rush == True) & df.rusher_player_id.notna() & df.pos_team_id.isin(fbs) & (df.kneel_down != True)].copy()
    rush_all["rusher_player_id"] = rush_all.rusher_player_id.astype("int64")
    Ds = dball.groupby(["passer_player_id", "posteam"]).size().rename("D")
    Ds.index.names = ["pid", "posteam"]
    Rs = rush_all.groupby(["rusher_player_id", "pos_team_id"]).size().rename("R"); Rs.index.names = ["pid", "posteam"]
    tg = df[(df.pass_attempt == True) & df.receiver_player_id.notna()].copy()
    tg["receiver_player_id"] = tg.receiver_player_id.astype("int64")
    Ts = tg.groupby(["receiver_player_id", "pos_team_id"]).size().rename("Tg"); Ts.index.names = ["pid", "posteam"]
    Dteam = dball.groupby("posteam").size().rename("Dteam")
    qs = pd.concat([Ds, Rs, Ts], axis=1).fillna(0)
    qs = qs[qs.D > 0].reset_index().merge(Dteam.reset_index(), on="posteam")
    qs["qb_season"] = (qs.D / (qs.D + qs.R + qs.Tg) >= 0.25) | (qs.D / qs.Dteam >= 0.05)
    qbs = set(zip(qs.loc[qs.qb_season, "pid"], qs.loc[qs.qb_season, "posteam"]))
    tgq = {(gm, p, t) for gm, p, t in zip(main.game_id, main.passer_player_id, main.pos_team_id) if (p, t) in qbs}
    qsum.append(dict(season=y, players=len(qs), qb_seasons=int(qs.qb_season.sum())))
    # ---- QB rushes (team = majority dropback team; must be a team-game QB) ----
    ru = rush_all[[(gm, p, t) in tgq for gm, p, t in zip(rush_all.game_id, rush_all.rusher_player_id, rush_all.pos_team_id)]].copy()
    ru["passer_player_id"] = ru.rusher_player_id
    pt = ru.penalty_team_id
    on_def = pt.notna() & (pt != ru.pos_team_id)
    ru["violent_P"] = (ru.penalty_detail.isin(P_SET) & on_def).astype(int)
    ru["violent_S1"] = (ru.penalty_detail.isin(S1_SET) & on_def).astype(int)
    ff = (ru.forced_fumble == True) & (ru.fumble_player_id == ru.rusher_player_id)
    ru["violent_S2"] = (ru.violent_S1.astype(bool) | ff | (ru.yds_rushed < 0)).astype(int)
    ru["violent_frozen"] = 0
    ru["kind"] = "rush"
    ru = ru.rename(columns={"pos_team_id": "posteam", "EPA": "qb_epa", "wp_before": "wp", "period": "qtr"})
    ru = ru[ru.qb_epa.notna() & ru.wp.notna()]
    db["kind"] = np.where(db.sack == True, "sack", "pass")
    db["violent_frozen"] = db.violent
    for c in ("violent_P", "violent_S1", "violent_S2"):
        db[c] = db.violent
    db["yds_rushed"] = np.nan
    KEEP = ["game_id", "season", "game_play_number", "posteam", "passer_player_id", "kind", "qtr", "clock.displayValue",
            "wp", "qb_epa", "text", "yds_rushed", "penalty_detail", "violent_frozen", "violent_P", "violent_S1", "violent_S2"]
    perf = pd.concat([db[KEEP], ru[KEEP]], ignore_index=True).sort_values(["game_id", "game_play_number"])
    # ---- kneels (removal frame only) ----
    kn = df[(df.kneel_down == True) & df.rusher_player_id.notna() & df.pos_team_id.isin(fbs)].copy()
    kn["passer_player_id"] = kn.rusher_player_id.astype("int64")
    kn = kn.rename(columns={"pos_team_id": "posteam", "EPA": "qb_epa", "wp_before": "wp", "period": "qtr"})
    kn = kn[kn.qb_epa.notna() & kn.wp.notna()]
    kn["kind"] = "kneel"; kn["yds_rushed"] = np.nan
    for c in ("violent_frozen", "violent_P", "violent_S1", "violent_S2"):
        kn[c] = 0
    rem = pd.concat([perf, kn[KEEP]], ignore_index=True).sort_values(["game_id", "game_play_number"])
    perfs.append(perf); rems.append(rem)
    print(f"{y}: dropbacks {len(db):,} (== frozen) | QB rushes {len(ru):,} | kneels {len(kn):,} | "
          f"run violent P/S1/S2 {int(ru.violent_P.sum())}/{int(ru.violent_S1.sum())}/{int(ru.violent_S2.sum())}", flush=True)

perf = pd.concat(perfs, ignore_index=True)
rem = pd.concat(rems, ignore_index=True)
for f in (perf, rem):
    f.sort_values(["game_id", "game_play_number"], inplace=True)
    f.reset_index(drop=True, inplace=True)
    f["qb_db_idx"] = f.groupby(["game_id", "passer_player_id"]).cumcount()
    f["team_db_idx"] = f.groupby(["game_id", "posteam"]).cumcount()
    f["is_run"] = f.kind.eq("rush")
    f["violent"] = f["violent_P"]
    f["clock_sec"] = f["clock.displayValue"].map(clock_to_sec)

# ---------- QB-games with frozen labels ----------
cg = pd.read_parquet(os.path.join(CFBCACHE, "cfb_games.parquet"))   # read-only
lab = cg.groupby(["game_id", "passer_player_id"])[["diag_broad", "diag_strict", "lower_body", "exited"]].max().reset_index()
g = rem.drop_duplicates(["game_id", "passer_player_id"])[["game_id", "season", "posteam", "passer_player_id"]]
g = g.merge(lab, on=["game_id", "passer_player_id"], how="left")
for c in ("diag_broad", "diag_strict", "lower_body"):
    g[c] = g[c].fillna(0).astype(int)
assert int(g.diag_broad.sum()) == int(cg.diag_broad.sum()) and int(g.diag_strict.sum()) == int(cg.diag_strict.sum())
# all-snap exit (PRESPEC §1.3): >=2 team QB-identified snaps by another QB after the QB's last QB-identified snap
last = rem.groupby(["game_id", "posteam", "passer_player_id"]).team_db_idx.max().rename("qb_last").reset_index()
tl = rem.groupby(["game_id", "posteam"]).team_db_idx.max().rename("team_last").reset_index()
last = last.merge(tl, on=["game_id", "posteam"])
last["exited_all"] = ((last.team_last - last.qb_last) >= 2).astype(int)
ex = last.groupby(["game_id", "passer_player_id"]).exited_all.min().reset_index()
g = g.merge(ex, on=["game_id", "passer_player_id"], how="left")

perf.to_parquet(os.path.join(FRAMES, "cfb_perf.parquet"))
rem.to_parquet(os.path.join(FRAMES, "cfb_rem.parquet"))
g.to_parquet(os.path.join(FRAMES, "cfb_g.parquet"))
print(pd.DataFrame(qsum).to_string(index=False))
print(f"perf rows {len(perf):,} (dropbacks {int((~perf.is_run).sum()):,} = frozen {len(frozen):,}; QB rushes {int(perf.is_run.sum()):,}) "
      f"| removal rows {len(rem):,}")
for c in ("violent_frozen", "violent_P", "violent_S1", "violent_S2"):
    print(f"  {c:15s} events: {int(perf[c].sum()):,} (on runs {int(perf.loc[perf.is_run, c].sum()):,})")
print(f"QB-games: {len(g):,} | broad {int(g.diag_broad.sum())} | strict {int(g.diag_strict.sum())} | lower {int(g.lower_body.sum())}")
# limitation count (PRESPEC §5.2): UR/Targeting on dropbacks dropped by the frozen rule because penalty_side is missing
dbk = perf[~perf.is_run]
m = dbk.penalty_detail.isin(["Unnecessary Roughness", "Targeting"]) & (dbk.violent_frozen == 0) & (dbk.kind == "pass")
print(f"limitation: {int(m.sum())} UR/Targeting dropbacks not counted violent by the frozen CFB rule "
      f"(side missing or offense) vs {int((dbk.penalty_detail.isin(['Unnecessary Roughness', 'Targeting']) & (dbk.violent_frozen == 1) & (dbk.kind == 'pass')).sum())} counted")
