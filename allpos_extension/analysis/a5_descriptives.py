#!/usr/bin/env python3
"""a5_descriptives.py — PRESPEC §4 A1/A2 and §6 game-level descriptive, DEV games only.
A1  did not return: >= 4 team side plays (participation plays) after his last on-field side play.
A2  no injury mention for the player anywhere in the game's pbp desc (frozen PAT, name match; full game, all plays).
    Name = his pbp-style name, rebuilt exactly as build/03_player_plays.py does (most frequent *_player_name for his
    gsis id in 2016-2023 pbp; fallback roster first initial + '.' + last name). Jersey match (loose regex) = sensitivity.
Game-level (2013-2023): in-game side snap share minus prior-4 baseline, diagnosed vs undiagnosed regulars, by group.
Per-player check rows (ids) go to out/cache (git-ignored); committed outputs are aggregates only."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acommon import *

tee(os.path.join(OUT, "a5_descriptives.txt"))
dev, sea = load_split()
pg = pd.read_parquet(os.path.join(CACHE, "pg_dev.parquet"))
assert_dev(pg.game_id, dev)
elig = pg.in_part & pg.part_side.isin(["O", "D"]) & ~pg.dq & pg.grp.isin(G4)
reg = is_regular(pg)
D_all = pg[elig & pg.conc].copy()
D_reg = pg[elig & pg.conc & reg].copy()
U_reg = pg[elig & pg.uninj & reg].copy()
rows = []


def by_group(df, col, name, sample):
    for g in G4 + ["POOLED-3", "POOLED-4"]:
        x = df if g == "POOLED-4" else df[df.grp.isin(G3)] if g == "POOLED-3" else df[df.grp == g]
        rows.append(dict(measure=name, sample=sample, group=g, n=len(x), k=int(x[col].sum()),
                         share=float(x[col].mean()) if len(x) else np.nan))


# ---------------- A1 ----------------
for df in (D_all, D_reg, U_reg):
    df["notret"] = df.team_side_plays_after_last_part.fillna(0) >= 4
    df["notret_all"] = df.team_side_plays_after_last_all.fillna(0) >= 4
for df, s in ((D_all, "diagnosed (all on-field)"), (D_reg, "diagnosed regulars"), (U_reg, "undiagnosed regulars")):
    by_group(df, "notret", "A1 did not return (>=4 side plays after last)", s)
    by_group(df, "notret_all", "A1 sensitivity: counting all side plays incl. no-participation rows", s)

# ---------------- A2 ----------------
ROLES = {"is_passer": ["passer_player_id"], "is_rusher": ["rusher_player_id"], "is_receiver": ["receiver_player_id"],
         "is_lateral_carrier": ["lateral_rusher_player_id", "lateral_receiver_player_id"],
         "solo_tackle": ["solo_tackle_1_player_id", "solo_tackle_2_player_id"],
         "assist_tackle": ["assist_tackle_1_player_id", "assist_tackle_2_player_id", "assist_tackle_3_player_id",
                           "assist_tackle_4_player_id", "tackle_with_assist_1_player_id", "tackle_with_assist_2_player_id"],
         "tfl": ["tackle_for_loss_1_player_id", "tackle_for_loss_2_player_id"],
         "sack_player": ["sack_player_id", "half_sack_1_player_id", "half_sack_2_player_id"],
         "qb_hit_player": ["qb_hit_1_player_id", "qb_hit_2_player_id"],
         "forced_fumble": ["forced_fumble_player_1_player_id", "forced_fumble_player_2_player_id"],
         "fumbled": ["fumbled_1_player_id", "fumbled_2_player_id"], "interception": ["interception_player_id"],
         "pass_defense": ["pass_defense_1_player_id", "pass_defense_2_player_id"], "penalty_player": ["penalty_player_id"],
         "kick_returner": ["kickoff_returner_player_id"], "punt_returner": ["punt_returner_player_id"]}
IDCOLS = sorted({c for v in ROLES.values() for c in v})
NAMECOLS = [c.replace("_player_id", "_player_name") for c in IDCOLS]
nm_parts, ment_name, ment_jer = [], set(), set()
for y in PLAY_SEASONS:
    p = guard(pd.read_parquet(os.path.join(RAW, f"pbp_{y}.parquet"), columns=["game_id", "season", "desc"] + IDCOLS + NAMECOLS), 2016)
    nm_parts.append(pd.concat([p[[i, n]].rename(columns={i: "gsis_id", n: "nm"}) for i, n in zip(IDCOLS, NAMECOLS)]).dropna())
    d = p[p.game_id.isin(dev) & p.desc.fillna("").str.contains("was injured")]          # mention search: DEV games only
    for g, s in zip(d.game_id, d.desc):
        for mm in PAT.finditer(s):
            ment_name.add((g, mm.group(3).strip().lower()))
        for mm in PAT_LOOSE.finditer(s):
            ment_jer.add((g, TEAM_MAP.get(mm.group(1), mm.group(1)), int(mm.group(2))))
nm = pd.concat(nm_parts)
nmap = nm.groupby("gsis_id").nm.agg(lambda s: s.mode().iloc[0])
ros = pd.concat([pd.read_parquet(os.path.join(RAW_AP, f"roster_weekly_{y}.parquet"),
                                 columns=["season", "week", "gsis_id", "team", "jersey_number", "first_name", "last_name",
                                          "football_name"]) for y in PLAY_SEASONS], ignore_index=True)
ros = guard(ros, 2016).dropna(subset=["gsis_id"])
ros["team"] = ros.team.replace(TEAM_MAP)
rw = ros.drop_duplicates(["gsis_id", "season", "week"], keep="last")
fb = rw.drop_duplicates("gsis_id", keep="last").set_index("gsis_id")
fallback = fb.football_name.fillna(fb.first_name).str[0] + "." + fb.last_name
name_of = nmap.combine_first(fallback).str.lower()
jer = rw.set_index(["gsis_id", "season", "week"]).jersey_number
pp_m = pd.read_parquet(os.path.join(TAB, "player_plays.parquet"), columns=["game_id", "gsis_id", "inj_mention", "inj_mention_jersey"],
                       filters=[("inj_mention", "==", True)])
onfield_m = set(zip(pp_m.game_id.astype(str), pp_m.gsis_id.astype(str)))
for df in (D_all, D_reg, U_reg):
    nmv = df.gsis_id.map(name_of)
    df["mention"] = [(g, n) in ment_name for g, n in zip(df.game_id, nmv)]
    jn = [jer.get((a, b, c)) for a, b, c in zip(df.gsis_id, df.season, df.week)]
    df["mention_jersey"] = [(j is not None and pd.notna(j) and (g, t, int(j)) in ment_jer) for g, t, j in zip(df.game_id, df.team, jn)]
    df["no_mention"] = ~df.mention
    df["no_mention_jersey"] = ~(df.mention | df.mention_jersey)
    df["onfield_mention"] = [(g, i) in onfield_m for g, i in zip(df.game_id, df.gsis_id)]
chk = int((D_all.onfield_mention & ~D_all.mention).sum())
print(f"A2 consistency: diagnosed player-games with an on-field-play mention (player_plays.inj_mention) but no full-game "
      f"mention: {chk} (must be 0); full-game mentions not on his own on-field plays: "
      f"{int((D_all.mention & ~D_all.onfield_mention).sum())} of {int(D_all.mention.sum())}")
assert chk == 0
for df, s in ((D_all, "diagnosed (all on-field)"), (D_reg, "diagnosed regulars"), (U_reg, "undiagnosed regulars")):
    by_group(df, "no_mention", "A2 no in-game injury mention (frozen regex, name, full game)", s)
    by_group(df, "no_mention_jersey", "A2 sensitivity: no mention by name OR team+jersey (loose regex)", s)
D_all[["pgid", "game_id", "grp", "notret", "mention", "mention_jersey", "onfield_mention"]].to_parquet(
    os.path.join(CACHE, "a5_diag_checks.parquet"), index=False)

# ---------------- game-level descriptive 2013-2023 (DEV) ----------------
gl = load_pg(2013, games=dev)
assert_dev(gl.game_id, dev)
off = gl.grp.isin(["SKILL", "OL"])
gl["share"] = np.where(off, gl.offense_pct, gl.defense_pct).astype(float)
gl["base4"] = np.where(off, gl.offense_pct_prev4, gl.defense_pct_prev4).astype(float)
gl["snaps_side"] = np.where(off, gl.offense_pct, gl.defense_pct)
gl = gl[gl.grp.isin(G4) & gl.in_snaps.fillna(False).astype(bool) & (gl.share > 0) & (gl.prev4_n >= 2) & (gl.base4 >= 0.80)]
gl["delta"] = gl.share - gl.base4
gl["era"] = np.where(gl.season <= 2015, "2013-15", "2016-23")
glrows = []
for lab, m in (("diagnosed", gl.conc), ("undiagnosed", gl.uninj)):
    x = gl[m]
    for era in ("2013-23", "2013-15", "2016-23"):
        xe = x if era == "2013-23" else x[x.era == era]
        for g in G4 + ["POOLED-4"]:
            xg = xe if g == "POOLED-4" else xe[xe.grp == g]
            glrows.append(dict(sample=lab, era=era, group=g, n=len(xg), mean_share=xg.share.mean(),
                               mean_baseline=xg.base4.mean(), mean_delta=xg.delta.mean(), median_delta=xg.delta.median()))
gldf = pd.DataFrame(glrows)
gldf.to_csv(os.path.join(OUT, "a5_gamelevel_snapshare.csv"), index=False)

a = pd.DataFrame(rows)
a.to_csv(os.path.join(OUT, "a5_A1_A2.csv"), index=False)
pd.set_option("display.width", 220)
print(a.pivot_table(index=["measure", "sample"], columns="group", values="share", aggfunc="first").round(3).to_string())
print(a.pivot_table(index=["measure", "sample"], columns="group", values="n", aggfunc="first").to_string())
print(gldf.round(3).to_string(index=False))
