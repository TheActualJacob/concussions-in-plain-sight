#!/usr/bin/env python3
"""d3_checks.py — independent (pandas, loop-free of the d2 engine) recomputation of the primary non-QB and QB observed
cell rates / DiD, and an event-row audit. Writes explore_decisive/out/d3_checks.txt. Read-only elsewhere.
Run: /opt/homebrew/bin/python3 -I explore_decisive/d3_checks.py"""
import sys, os
sys.dont_write_bytecode = True
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); OUT = os.path.join(HERE, "out")
ADIR = os.path.join(ROOT, "allpos_extension", "sealed_v2", "cache", "analysis_POOLED_V2")
log = open(os.path.join(OUT, "d3_checks.txt"), "w")
def P(*a):
    s = " ".join(str(x) for x in a); print(s); log.write(s + "\n")

ev = pd.read_parquet(os.path.join(OUT, "events.parquet")); gs = pd.read_parquet(os.path.join(OUT, "gameseq.parquet"))
assert ev.season.max() <= 2023
R = pd.read_csv(os.path.join(OUT, "d2_results_all.csv"))

# ---------------- non-QB primary, independent ----------------
pg = pd.read_parquet(os.path.join(ADIR, "pg_dev.parquet"))
base = (pg.in_part & pg.part_side.isin(["O", "D"]) & ~pg.dq & pg.grp.isin(["SKILL", "OL", "FRONT", "DB"]) &
        pg.part_started & (pg.prev4_n >= 2) & (pg.share4 >= 0.80))
pg["g"] = np.where(base & pg.conc, "conc", np.where(base & pg.uninj, "uninj", np.where(base & pg.nonhead_any, "other", None)))
fr = pd.concat([pd.read_parquet(os.path.join(ADIR, f"frame_{y}.parquet"), columns=["pgid", "game_id", "play_id", "miss"])
                for y in range(2016, 2024)], ignore_index=True)
fr["game_id"] = fr.game_id.astype(str)
fr = fr.merge(pg[["pgid", "g"]], on="pgid"); fr = fr[fr.g.notna()]
fr = fr.merge(gs[["game_id", "play_id", "t"]], on=["game_id", "play_id"], how="left")
e = ev[ev.fw_primary & (ev.season >= 2016)][["game_id", "fw_pid", "fw_t"]]
x = fr.merge(e, on="game_id")
x["per"] = np.select([(x.play_id < x.fw_pid) & (x.t >= x.fw_t - 300), (x.play_id > x.fw_pid) & (x.t <= x.fw_t + 300)], ["pre", "post"], "out")
risk = set(x.loc[x.per == "pre", "pgid"])
x = x[x.pgid.isin(risk) & (x.per != "out") & (x.miss >= 0)]
tab = x.groupby(["g", "per"]).miss.agg(["mean", "size"]).unstack()
P("non-QB primary W5 cell rates (independent):"); P(tab.to_string())
P("at-risk player-games:", x.groupby("g").pgid.nunique().to_dict())
r = tab["mean"]
for c0, nm in (("uninj", "conc_vs_uninj"), ("other", "conc_vs_other")):
    did = (r.loc["conc", "post"] - r.loc["conc", "pre"]) - (r.loc[c0, "post"] - r.loc[c0, "pre"])
    ref = R[(R["sample"] == "nonqb") & (R.design == "primary_W5") & (R.comparison == nm)].est.iloc[0]
    P(f"  {nm}: independent DiD {did:+.8f}  engine {ref:+.8f}  match {abs(did - ref) < 1e-10}")

# ---------------- QB primary, independent ----------------
db = pd.read_parquet(os.path.join(ROOT, "tables", "qb_dropbacks.parquet"),
                     columns=["game_id", "season", "posteam", "play_id", "passer_player_id", "team_db_idx"], filters=[("season", "<=", 2023)])
assert db.season.max() <= 2023
qg = pd.read_parquet(os.path.join(ROOT, "tables", "qb_games.parquet"), columns=["game_id", "season", "posteam", "passer_player_id", "first_db", "diagnosed"],
                     filters=[("season", "<=", 2023)])
assert qg.season.max() <= 2023
qg = qg.groupby(["game_id", "posteam", "passer_player_id"], as_index=False).agg(first_db=("first_db", "min"), diagnosed=("diagnosed", "max"))
db = db.sort_values(["game_id", "posteam", "team_db_idx"])
gg = db.groupby(["game_id", "posteam"]).passer_player_id
db["n1"] = gg.shift(-1); db["n2"] = gg.shift(-2)
db = db[db.n2.notna()].copy()
db["miss"] = ((db.passer_player_id != db.n1) & (db.passer_player_id != db.n2)).astype(int)
db = db.merge(qg, on=["game_id", "posteam", "passer_player_id"]).merge(gs[["game_id", "play_id", "t"]], on=["game_id", "play_id"])
db = db[db.first_db == 0]
e = ev[ev.fw_primary][["game_id", "fw_pid", "fw_t"]]
x = db.merge(e, on="game_id")
x["per"] = np.select([(x.play_id < x.fw_pid) & (x.t >= x.fw_t - 300), (x.play_id > x.fw_pid) & (x.t <= x.fw_t + 300)], ["pre", "post"], "out")
# at-risk uses ANY own dropback in pre (incl. censored); recompute from the uncensored+censored frame
full = pd.read_parquet(os.path.join(ROOT, "tables", "qb_dropbacks.parquet"), columns=["game_id", "season", "posteam", "play_id", "passer_player_id"],
                       filters=[("season", "<=", 2023)]).merge(gs[["game_id", "play_id", "t"]], on=["game_id", "play_id"]).merge(e, on="game_id")
pre_any = full[(full.play_id < full.fw_pid) & (full.t >= full.fw_t - 300)]
rk = set(zip(pre_any.game_id, pre_any.posteam, pre_any.passer_player_id))
x = x[np.array([k in rk for k in zip(x.game_id, x.posteam, x.passer_player_id)], bool) & (x.per != "out").values]
tab = x.groupby(["diagnosed", "per"]).miss.agg(["mean", "size"]).unstack()
P("\nQB primary W5 (starters) cell rates (independent):"); P(tab.to_string())
r = tab["mean"]
did = (r.loc[1, "post"] - r.loc[1, "pre"]) - (r.loc[0, "post"] - r.loc[0, "pre"])
ref = R[(R["sample"] == "qb") & (R.design == "primary_W5") & (R.comparison == "diag_vs_undiag_starters")].est.iloc[0]
P(f"  diag_vs_undiag_starters: independent DiD {did:+.8f}  engine {ref:+.8f}  match {abs(did - ref) < 1e-10}")
P("  at-risk QB-games:", x.groupby("diagnosed").apply(lambda d: d[["game_id", "passer_player_id"]].drop_duplicates().shape[0]).to_dict())

# ---------------- event audit ----------------
P("\nforward-crossing causes 2016-2023:", ev[ev.season >= 2016].fw_cause.value_counts().to_dict())
P("forward-crossing causes 2009-2023:", ev.fw_cause.value_counts().to_dict())
P("primary event quarter (2016-2023):", ev[(ev.season >= 2016) & ev.fw_primary].fw_qtr.value_counts().sort_index().to_dict())
log.close()
