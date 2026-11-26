#!/usr/bin/env python3
"""H5: finishing rate (S1) under each label set. DEV 2009-2023 ONLY.
Exit labels per diagnosed QB-game, rebuilt from RAW pbp (tables/ not read):
  exited_v1   prereg: QB's last dropback >= 2 team dropbacks before the team's last dropback (prepare.py)
  exited_v2   audit/a4 rebuilt last-snap rule: >= 2 QB-identified team snaps by another QB after this QB's last
              identified snap (passer/scrambler/rusher-QB/kneel/spike/desc tag/'at QB' notes with carry-forward).
              Ported verbatim in logic from audit/a4_exit_allsnaps_dev.py (which reads tables/ via load_tables()).
  exited_part 2016+ only: QB absent from offense_players on >= 2 offensive snaps after his last on-field snap.
News: the 80 paper games from audit/out/manual_audit_dev.csv; the 15 'Head' games from news/news_head15.csv;
the two bye-week games from news/news_bye2.csv. The port is checked against audit/out/a4_exit_allsnaps_dev.csv.
Usage: /usr/local/bin/python3 -W ignore explore_headlabels/h5_finish.py > explore_headlabels/out/h5_finish.txt"""
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hcommon import *  # noqa: F401,F403

RAWC = ["game_id", "season", "week", "season_type", "play_id", "posteam", "defteam", "home_team", "away_team",
        "play_type", "desc", "qtr", "time", "game_seconds_remaining", "drive",
        "passer_player_id", "passer_player_name", "passer_id", "passer", "passer_jersey_number",
        "rusher_player_id", "rusher_player_name", "rusher_id", "rusher", "rusher_jersey_number",
        "qb_kneel", "qb_spike", "qb_scramble", "qb_dropback", "pass_attempt", "sack", "qb_hit",
        "penalty", "penalty_type", "penalty_team", "wp"]
C = Ctx(extra_cols=RAWC, with_removal=False)
pbp = C.p.copy()
pbp["desc"] = pbp["desc"].fillna("")
OFF = {"pass", "run", "qb_kneel", "qb_spike", "no_play"}
RAW = sb.RAW

# prereg exited_v1 from the dropback table (prepare.py definition)
db = C.d.sort_values(["game_id", "play_id"]).copy()
db["team_db_idx"] = db.groupby(["game_id", "posteam"]).cumcount()
gq = (db.groupby(["game_id", "season", "week", "posteam", "passer_player_id"])
      .agg(last_db=("team_db_idx", "max"), name=("passer_player_name", "first")).reset_index())
gq = gq.merge(db.groupby(["game_id", "posteam"]).team_db_idx.max().rename("team_last_db"), on=["game_id", "posteam"])
gq["exited_v1"] = (gq.team_last_db - gq.last_db >= 2).astype(int)
gq_by_key = gq.drop_duplicates(["passer_player_id", "season", "week"]).set_index(["passer_player_id", "season", "week"])


def snap_qbs(p, team_qbs):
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


part = {y: pd.read_parquet(os.path.join(RAW, f"participation_{y}.parquet"),
                           columns=["nflverse_game_id", "play_id", "possession_team", "offense_players", "n_offense"])
        for y in range(2016, 2024)}


def exit_labels(k):
    gi = gq_by_key.loc[k]
    gid, team, qb, season = gi.game_id, gi.posteam, k[0], k[1]
    gp = pbp[pbp["game_id"] == gid].sort_values("play_id")
    tq = build_team_qbs(gp, team)
    off = gp[(gp["posteam"] == team) & gp["play_type"].isin(OFF)]
    seq, carry = [], None
    qb_last = str(gi["name"]).split(".", 1)[1]
    for p in off.itertuples():
        ids = snap_qbs(p, tq)
        subm = re.search(r"([#\w\.\-' ]{2,40}?) (?:in )?at (?:QB|quarterback)\b", p.desc)
        if subm:
            carry = qb if (qb_last in subm.group(1)) else "OTHER_QB"
            ids = ((ids - {qb}) | {"OTHER_QB"}) if carry == "OTHER_QB" else (ids | {qb})
        elif ids:
            carry = None
        elif carry is not None:
            ids = {carry}
        if ids:
            seq.append((p.play_id, p.qtr, p.time, p.play_type, ids))
    qi = [i for i, s in enumerate(seq) if qb in s[4]]
    last = qi[-1] if qi else -1
    after_other = [s for s in seq[last + 1:] if qb not in s[4]]
    ex_part, part_after = np.nan, np.nan
    if season >= 2016:
        pp = part[season]
        pp = pp[(pp["nflverse_game_id"] == gid) & (pp["possession_team"] == team) & (pp["n_offense"] > 0)]
        pp = pp.merge(gp[["play_id", "play_type"]], on="play_id", how="left")
        pp = pp[pp["play_type"].isin(OFF - {"no_play"})].sort_values("play_id")
        on = pp["offense_players"].fillna("").str.contains(qb, regex=False).values
        if on.any() and len(pp):
            part_after = int(len(pp) - 1 - np.flatnonzero(on)[-1])
            ex_part = int(part_after >= 2)
    return dict(game_id=gid, team=team, gsis_id=qb, season=int(season), week=int(k[2]), qb=gi["name"],
                exited_v1=int(gi.exited_v1), exited_v2=int(len(after_other) >= 2),
                v2_snaps_by_other_qb_after=len(after_other), exited_part=ex_part, part_offsnaps_after_last=part_after,
                qb_last_snap=(f"Q{int(seq[last][1])} {seq[last][2]} {seq[last][3]}" if qi else ""))


allkeys = set().union(*C.sets.values())
L = pd.DataFrame([exit_labels(k) for k in sorted(allkeys, key=lambda x: (x[1], x[2], x[0]))])
assert L.season.between(2009, 2023).all()

# --- port check against audit/a4 output for the 80 paper games
a4 = pd.read_csv(os.path.join(H_ROOT, "audit", "out", "a4_exit_allsnaps_dev.csv"))
a4["team"] = a4["team"].astype(str)
m = L.merge(a4[["game_id", "team", "exited_v1", "exited_v2", "exited_part"]], on=["game_id", "team"],
            suffixes=("", "_a4"))
assert len(m) == 80, len(m)
for c in ("exited_v1", "exited_v2"):
    assert (m[c] == m[c + "_a4"]).all(), m[m[c] != m[c + "_a4"]]
assert ((m.exited_part == m.exited_part_a4) | (m.exited_part.isna() & m.exited_part_a4.isna())).all()
print("port check: exited_v1 / exited_v2 / exited_part reproduce audit/out/a4_exit_allsnaps_dev.csv on all 80 games: OK")

# --- news
ma = pd.read_csv(os.path.join(H_ROOT, "audit", "out", "manual_audit_dev.csv"), dtype=str)
nh = load_news()
nb = pd.read_csv(os.path.join(H_DIR, "news", "news_bye2.csv"), dtype=str)
news = pd.concat([ma[["game_id", "team", "news_finished", "news_injury_reported_in_game"]].assign(src="paper80"),
                  nh[["game_id", "team", "news_finished", "news_injury_reported_in_game", "label_class"]].assign(src="head15"),
                  nb[["game_id", "team", "news_finished", "news_injury_reported_in_game"]].assign(src="bye2")])
L = L.merge(news, on=["game_id", "team"], how="left")
assert L.news_finished.isin(["Y", "N"]).all(), L[~L.news_finished.isin(["Y", "N"])]
L.to_csv(os.path.join(OUTD, "h5_exit_labels.csv"), index=False)

print("\n=== H5: finishing (S1) under label sets (DEV 2009-2023) ===")
rows = []
for s in SETS:
    ks = C.sets[s]
    x = L[[(a, b, c) in ks for a, b, c in zip(L.gsis_id, L.season, L.week)]]
    n = len(x)
    fn = int((x.news_finished == "Y").sum())
    f2 = int((x.exited_v2 == 0).sum())
    f1 = int((x.exited_v1 == 0).sum())
    dis = x[(x.news_finished == "Y") != (x.exited_v2 == 0)]
    fin_ig = int(((x.news_finished == "Y") & (x.news_injury_reported_in_game == "Y")).sum())
    print(f"[{SET_LABEL[s]:42s}] n {n:3d} | finished: news {fn} ({fn/n:.1%}) | v2 {f2} | v1 {f1} | "
          f"news-vs-v2 disagreements {len(dis)} | news finishers recognised in-game {fin_ig}")
    for r in dis.itertuples():
        print(f"      disagreement: {r.game_id} {r.team} news_finished={r.news_finished} exited_v2={r.exited_v2} "
              f"exited_v1={r.exited_v1} part={r.exited_part}")
    rows.append(dict(set=s, n=n, finished_news=fn, rate_news=fn / n, finished_v2=f2, finished_v1=f1,
                     disagree_news_v2=len(dis), news_finishers_in_game=fin_ig,
                     n_0912=int((x.season <= 2012).sum()), fin_0912=int(((x.season <= 2012) & (x.news_finished == "Y")).sum()),
                     n_1323=int((x.season >= 2013).sum()), fin_1323=int(((x.season >= 2013) & (x.news_finished == "Y")).sum())))
R = pd.DataFrame(rows)
R.to_csv(os.path.join(OUTD, "h5_finish.csv"), index=False)
a = R.set_index("set").loc["a"]
assert a.n == 80 and a.finished_news == 17 and a.finished_v2 == 17 and a.finished_v1 == 19
print("reproduction check (a): 17/80 news, 17 v2, 19 v1: OK")
print("\nera split (news-finished):")
print(R[["set", "n_0912", "fin_0912", "n_1323", "fin_1323"]].to_string(index=False))

print("\nThe 15 'Head' games + 2 bye games + the dropped evaluation-only game:")
show = L[L.src.isin(["head15", "bye2"]) | (L.game_id == "2023_08_ATL_TEN")]
print(show[["game_id", "team", "src", "label_class", "news_finished", "news_injury_reported_in_game", "exited_v1",
            "exited_v2", "v2_snaps_by_other_qb_after", "exited_part", "qb_last_snap"]].to_string(index=False))
print("\nsaved explore_headlabels/out/h5_exit_labels.csv, h5_finish.csv")
