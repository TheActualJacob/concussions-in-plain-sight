#!/usr/bin/env python3
"""
nfl_testset.py — build the NFL labeler test set (DEV WINDOW 2009–2023 ONLY).

The sealed 2024–25 NFL seasons are never read here (prereg commitment #3):
every table is filtered to season <= 2023 on load.

Test set (seeded): every strict-diagnosed starter QB-game, plus hard negatives
(close exits / missed-next-game starters without a diagnosis) and random
violent-hit starters. For each QB-game, fetches the ESPN summary (AP recap) of
that game and of the team's next game, then trims each recap to passages around
the QB / injury language.

Writes cache/nfl_testset.parquet (one row per QB-game, with passages).
"""
import os, re, json, time, urllib.request
import numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
TAB = os.path.join(HERE, "..", "tables")
CACHE = os.path.join(HERE, "cache")
ESPN = os.path.join(CACHE, "espn_nfl")
os.makedirs(ESPN, exist_ok=True)
SEED, N_HARD, N_RANDOM = 20261031, 150, 72

INJ = re.compile(r"concuss|\bhead\b(?!\s+coach)|protocol|injur|hurt|upper[- ]body|evaluat|helmet|"
                 r"dazed|woozy|wobbl|locker room|x-ray|medical tent|blue tent|knocked (out|from)|"
                 r"did not return|didn't return|left the game|sidelined|ruled out", re.I)

# ---------------- starter QB-games, dev window only ----------------
qg = pd.read_parquet(f"{TAB}/qb_games.parquet"); qg = qg[qg.season <= 2023].copy()
ep = pd.read_parquet(f"{TAB}/conc_episodes.parquet"); ep = ep[ep.season <= 2023]
dbs = pd.read_parquet(f"{TAB}/qb_dropbacks.parquet",
                      columns=["game_id", "season", "posteam", "passer_player_id", "team_db_idx", "wp"])
dbs = dbs[dbs.season <= 2023]
starts = set(zip(ep.gsis_id, ep.season.astype(int), ep.start_week.astype(int)))
qg["diagnosed"] = [(p, s, w + 1) in starts for p, s, w in zip(qg.passer_player_id, qg.season, qg.week)]
qg["exited"] = qg.exited.astype(bool)
st = qg[qg.first_db == qg.groupby(["game_id", "posteam"]).first_db.transform("min")].copy()
last = dbs.merge(st[["game_id", "posteam", "passer_player_id", "last_db"]], on=["game_id", "posteam", "passer_player_id"])
last = last[last.team_db_idx == last.last_db][["game_id", "posteam", "wp"]]
st = st.merge(last, on=["game_id", "posteam"], how="left")
st["close_exit"] = st.exited & ((st.wp - 0.5).abs() <= 0.35)
order = st[["season", "posteam", "week", "game_id"]].drop_duplicates().sort_values(["season", "posteam", "week"])
order["next_game"] = order.groupby(["season", "posteam"]).game_id.shift(-1)
st = st.merge(order[["game_id", "posteam", "next_game"]], on=["game_id", "posteam"])
played = set(zip(dbs.game_id, dbs.posteam, dbs.passer_player_id))
st["missed_next"] = st.next_game.notna() & ~np.array(
    [(g, t, p) in played for g, t, p in zip(st.next_game, st.posteam, st.passer_player_id)])
st["candidate"] = st.close_exit | st.missed_next

# ---------------- sample ----------------
rng = np.random.default_rng(SEED)
pos = st[st.diagnosed]
hard = st[~st.diagnosed & st.candidate]
rand = st[~st.diagnosed & ~st.candidate & (st.n_violent > 0)]
ts = pd.concat([pos.assign(stratum="diagnosed"),
                hard.iloc[rng.choice(len(hard), N_HARD, replace=False)].assign(stratum="hard_negative"),
                rand.iloc[rng.choice(len(rand), N_RANDOM, replace=False)].assign(stratum="random_violent")])
games = pd.read_csv(os.path.join(CACHE, "nfl_games.csv"))[["game_id", "espn", "gameday", "home_team", "away_team"]]
ts = ts.merge(games, on="game_id", how="left")
ts = ts.merge(games[["game_id", "espn", "gameday"]].rename(columns={"game_id": "next_game", "espn": "next_espn", "gameday": "next_gameday"}),
              on="next_game", how="left")
ts["opponent"] = np.where(ts.posteam == ts.home_team, ts.away_team, ts.home_team)
print(ts.stratum.value_counts().to_dict(), "| seasons", ts.season.min(), "-", ts.season.max())
assert ts.season.max() <= 2023

# ---------------- ESPN recaps ----------------
def fetch(eid):
    if pd.isna(eid): return
    fn = os.path.join(ESPN, f"{int(eid)}.json")
    if os.path.exists(fn): return
    url = f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event={int(eid)}"
    req = urllib.request.Request(url, headers={"User-Agent": "research-feasibility/0.1"})
    for attempt in range(3):
        try:
            data = urllib.request.urlopen(req, timeout=30).read()
            open(fn, "wb").write(data); time.sleep(0.4); return
        except Exception:
            time.sleep(2 + 3 * attempt)

ids = sorted(set(ts.espn.dropna()) | set(ts.next_espn.dropna()))
with ThreadPoolExecutor(4) as ex: list(ex.map(fetch, ids))

def recap(eid):
    if pd.isna(eid): return "", ""
    fn = os.path.join(ESPN, f"{int(eid)}.json")
    if not os.path.exists(fn): return "", ""
    art = json.load(open(fn)).get("article") or {}
    story = re.sub(r"<[^>]+>", " ", art.get("story", "") or "")
    story = re.sub(r"\s+", " ", story).strip()
    return (art.get("headline") or "").strip(), story

def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"'(])", text) if s.strip()]

def passages(story, last_name):
    """Sentences naming the QB (or 'quarterback') or containing injury language, +-1 neighbor."""
    ss = sentences(story)
    hit = [i for i, s in enumerate(ss) if re.search(rf"\b{re.escape(last_name)}\b|quarterback|\bQB\b", s) or INJ.search(s)]
    keep = sorted({j for i in hit for j in (i - 1, i, i + 1) if 0 <= j < len(ss)})
    out, prev = [], None
    for j in keep:
        if prev is not None and j != prev + 1: out.append("[...]")
        out.append(ss[j]); prev = j
    return " ".join(out)

rows = []
for _, r in ts.iterrows():
    last_name = r.passer_player_name.split(".")[-1].split()[-1]
    h1, s1 = recap(r.espn); h2, s2 = recap(r.next_espn)
    p1, p2 = passages(s1, last_name), passages(s2, last_name)
    rows.append(dict(has_recap=bool(s1), has_next_recap=bool(s2), last_name=last_name,
                     words_full=len((s1 + " " + s2).split()), words_passages=len((p1 + " " + p2).split()),
                     head1=h1, pass1=p1, head2=h2, pass2=p2,
                     prefilter=bool(INJ.search(p1) or INJ.search(p2))))
ts = pd.concat([ts.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
ts.to_parquet(os.path.join(CACHE, "nfl_testset.parquet"))

print(f"recap coverage: this game {ts.has_recap.mean():.0%}, next game {ts.has_next_recap.mean():.0%} (of {ts.next_espn.notna().sum()} with a next game)")
print(f"words/game: full recaps {ts.words_full.mean():.0f} -> passages {ts.words_passages.mean():.0f}")
print("pass keyword prefilter, by stratum:", ts.groupby("stratum").prefilter.mean().round(2).to_dict())
print("recap coverage by season:", ts.groupby("season").has_recap.mean().round(2).to_dict())
